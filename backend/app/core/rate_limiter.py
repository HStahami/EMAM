import time
from collections import defaultdict
from typing import Optional, Tuple
import httpx
from fastapi import Request
from app.config import settings

# Bounded sliding-window memory store used when Redis is not configured or unreachable
_rate_limits: dict = defaultdict(list)

RATE_LIMIT_RULES = {
    "/api/auth/login": (15, 60),         # 15 login attempts per minute per IP
    "/api/admissions": (20, 60),         # 20 admissions per minute per IP
    "/api/instructors/apply": (10, 60),  # 10 faculty applications per minute per IP
    "/api/contact": (15, 60),            # 15 contact messages per minute per IP
}


def extract_client_ip(request: Optional[Request]) -> str:
    """Extracts the originating client IP safely behind reverse proxies (e.g., Vercel)."""
    if request is None:
        return "unknown"
    forwarded_for = request.headers.get("x-forwarded-for")
    if forwarded_for:
        first_ip = forwarded_for.split(",")[0].strip()
        if first_ip:
            return first_ip
    real_ip = request.headers.get("x-real-ip")
    if real_ip and real_ip.strip():
        return real_ip.strip()
    return request.client.host if request.client else "unknown"


def _prune_memory_buckets(now: float, max_window: int = 120) -> None:
    """Prevents unbounded growth of in-memory rate limit buckets."""
    max_buckets = max(100, getattr(settings, "RATE_LIMIT_MAX_BUCKETS", 10000))
    if len(_rate_limits) <= max_buckets:
        return
    stale_keys = [
        k for k, timestamps in list(_rate_limits.items())
        if not timestamps or (now - timestamps[-1]) > max_window
    ]
    for k in stale_keys:
        _rate_limits.pop(k, None)
    # Hard cap if still above threshold during burst traffic
    if len(_rate_limits) > max_buckets:
        overflow = len(_rate_limits) - max_buckets
        for k in list(_rate_limits.keys())[:overflow]:
            _rate_limits.pop(k, None)


def _check_memory_limit(client_ip: str, route_prefix: str, max_reqs: int, window_seconds: int) -> Tuple[bool, int]:
    now = time.time()
    _prune_memory_buckets(now, window_seconds)
    bucket_key = (client_ip, route_prefix)
    valid = [t for t in _rate_limits[bucket_key] if now - t < window_seconds]
    _rate_limits[bucket_key] = valid

    if len(valid) >= max_reqs:
        retry_after = max(1, int(window_seconds - (now - valid[0])))
        return False, retry_after

    valid.append(now)
    return True, 0


async def _check_upstash_limit(client_ip: str, route_prefix: str, max_reqs: int, window_seconds: int) -> Optional[Tuple[bool, int]]:
    """Checks sliding/fixed counter against Upstash Redis REST API. Returns None if Redis fails."""
    base_url = settings.UPSTASH_REDIS_REST_URL.strip().rstrip("/")
    token = settings.UPSTASH_REDIS_REST_TOKEN.strip()
    if not base_url or not token:
        return None

    redis_key = f"rl:{route_prefix}:{client_ip}"
    pipeline = [
        ["INCR", redis_key],
        ["TTL", redis_key],
    ]
    try:
        async with httpx.AsyncClient(timeout=1.5) as client:
            resp = await client.post(
                f"{base_url}/pipeline",
                headers={"Authorization": f"Bearer {token}"},
                json=pipeline,
            )
            if resp.status_code != 200:
                return None
            results = resp.json()
            count = int(results[0].get("result", 1))
            ttl = int(results[1].get("result", -1))
            if count == 1 or ttl < 0:
                await client.post(
                    f"{base_url}/EXPIRE/{redis_key}/{window_seconds}",
                    headers={"Authorization": f"Bearer {token}"},
                )
                ttl = window_seconds
            if count > max_reqs:
                return False, max(1, ttl)
            return True, 0
    except Exception:
        return None


async def check_rate_limit(request: Request, route_prefix: str, max_reqs: int, window_seconds: int) -> Tuple[bool, int]:
    """
    Checks distributed Upstash Redis rate limits first (if configured),
    falling back seamlessly to bounded in-memory sliding-window tracking.
    """
    client_ip = extract_client_ip(request)
    redis_decision = await _check_upstash_limit(client_ip, route_prefix, max_reqs, window_seconds)
    if redis_decision is not None:
        return redis_decision
    return _check_memory_limit(client_ip, route_prefix, max_reqs, window_seconds)
