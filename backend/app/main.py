from contextlib import asynccontextmanager
import json
import logging
import os
import time
import traceback
import uuid
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from app.database import connect_to_mongo, close_mongo_connection
from app.core.rate_limiter import RATE_LIMIT_RULES, check_rate_limit, extract_client_ip
from app.routers import (
    admissions, students, instructors, modules, slots, contact, auth, dashboard,
    enrollments, tasks, submissions, assessments, attendance, notifications, resources, reports, storage, admins, messages, notes, reschedules, class_sessions, typing, audit, emails, tenants
)

logger = logging.getLogger("emam.api")
if not logger.handlers:
    handler = logging.StreamHandler()
    logger.addHandler(handler)
logger.setLevel(logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        os.makedirs("uploads", exist_ok=True)
    except Exception:
        pass
    await connect_to_mongo()
    # Idempotent DB initialization (admin account bootstrap, indexes, status flags)
    try:
        from app.database import get_db
        from app.core.init_db import init_database
        await init_database(get_db())
    except Exception as e:
        print(f"[INIT DB WARNING] Startup init encountered note: {e}")
    try:
        yield
    finally:
        await close_mongo_connection()

app = FastAPI(
    title="Emam LMS API",
    description="Backend API for managing admissions, students, instructors, modules, slots, and the admin dashboard.",
    version="1.0.0",
    lifespan=lifespan
)

try:
    os.makedirs("uploads", exist_ok=True)
    if os.path.exists("uploads"):
        app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")
except Exception:
    pass

from app.config import settings

# Configure CORS with support for local dev, Vercel preview/production, and custom domains
allowed_origins = [
    "http://localhost:5173",
    "http://localhost:3000",
    "http://127.0.0.1:5173",
    "http://127.0.0.1:3000",
]
if settings.ALLOWED_ORIGINS:
    for orig in settings.ALLOWED_ORIGINS.split(","):
        if orig.strip() and orig.strip() not in allowed_origins:
            allowed_origins.append(orig.strip())


@app.middleware("http")
async def rate_limiting_middleware(request: Request, call_next):
    """
    Protects public mutation endpoints against brute-force attacks, DDoS, and bot spamming.
    Uses Upstash Redis when configured, with bounded sliding-window fallback.
    """
    path = request.scope.get("path", "")

    for route_prefix, (max_reqs, window_seconds) in RATE_LIMIT_RULES.items():
        if (path.startswith(route_prefix) or path.startswith(route_prefix.replace("/api", ""))) and request.method in ["POST", "PATCH"]:
            allowed, retry_after = await check_rate_limit(request, route_prefix, max_reqs, window_seconds)
            if not allowed:
                return JSONResponse(
                    status_code=429,
                    headers={"Retry-After": str(retry_after)},
                    content={"detail": "Request limit exceeded. Please wait a moment before trying again."}
                )
            break

    return await call_next(request)


@app.middleware("http")
async def normalize_api_path(request: Request, call_next):
    """
    Ensures that if Vercel serverless rewrites strip '/api', internal FastAPI
    routing routes the request seamlessly to the registered router endpoints.
    """
    path = request.scope.get("path", "")
    prefixes = [
        "/auth", "/dashboard", "/admissions", "/students", "/instructors",
        "/modules", "/slots", "/contact", "/enrollments", "/tasks",
        "/submissions", "/assessments", "/attendance", "/notifications",
        "/resources", "/reports", "/storage", "/admins", "/messages", "/notes",
        "/reschedules", "/class-sessions", "/typing", "/audit-logs", "/emails", "/tenants"
    ]
    if not path.startswith("/api") and any(path.startswith(p) for p in prefixes):
        request.scope["path"] = f"/api{path}"
    return await call_next(request)


@app.middleware("http")
async def request_tracing_and_error_middleware(request: Request, call_next):
    """
    Attaches a unique X-Request-ID per request, logs structured telemetry for API calls,
    and ensures unhandled exceptions return safe JSON without leaking tracebacks.
    """
    request_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
    request.state.request_id = request_id
    start_time = time.perf_counter()
    path = request.scope.get("path", "")

    try:
        response = await call_next(request)
    except Exception as exc:
        duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
        logger.error(json.dumps({
            "event": "unhandled_exception",
            "request_id": request_id,
            "method": request.method,
            "path": path,
            "ip": extract_client_ip(request),
            "duration_ms": duration_ms,
            "error": str(exc),
            "traceback": traceback.format_exc(),
        }))
        return JSONResponse(
            status_code=500,
            headers={"X-Request-ID": request_id},
            content={
                "detail": "An unexpected internal error occurred. Please reference your Request ID if contacting support.",
                "request_id": request_id,
            },
        )

    duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
    response.headers["X-Request-ID"] = request_id
    if path.startswith("/api") or path.startswith("/health"):
        logger.info(json.dumps({
            "event": "http_request",
            "request_id": request_id,
            "method": request.method,
            "path": path,
            "status_code": response.status_code,
            "duration_ms": duration_ms,
            "ip": extract_client_ip(request),
        }))
    return response


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    """
    Injects high-grade cyber security headers (HSTS, NoSniff, SameOrigin, Referrer-Policy, Permissions-Policy).
    """
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    response.headers["Permissions-Policy"] = "camera=*, microphone=*, geolocation=()"
    return response


# Register CORSMiddleware outermost so even 429/500 responses preserve CORS headers
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins if settings.ALLOWED_ORIGINS else ["*"],
    allow_origin_regex=r"^https?:\/\/.*$" if not settings.ALLOWED_ORIGINS else None,
    allow_credentials=False if not settings.ALLOWED_ORIGINS else True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Include all routers
app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(admissions.router)
app.include_router(students.router)
app.include_router(instructors.router)
app.include_router(modules.router)
app.include_router(slots.router)
app.include_router(contact.router)
app.include_router(enrollments.router)
app.include_router(tasks.router)
app.include_router(submissions.router)
app.include_router(assessments.router)
app.include_router(attendance.router)
app.include_router(notifications.router)
app.include_router(resources.router)
app.include_router(reports.router)
app.include_router(storage.router)
app.include_router(admins.router)
app.include_router(messages.router)
app.include_router(notes.router)
app.include_router(reschedules.router)
app.include_router(class_sessions.router)
app.include_router(typing.router)
app.include_router(audit.router)
app.include_router(emails.router)
app.include_router(tenants.router)

from fastapi.responses import FileResponse

frontend_dist = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "dist"))

@app.get("/api/health", tags=["Health"])
@app.get("/health", tags=["Health"])
async def health_check():
    db_status = "unknown"
    db_error = None
    try:
        from app.database import get_db
        db = get_db()
        if db is not None:
            await db.command("ping")
            db_status = "connected"
        else:
            db_status = "db_is_none"
    except Exception as e:
        db_status = "error"
        db_error = str(e)

    from app.services.email_service import get_active_email_provider
    return {
        "status": "ok",
        "database": db_status,
        "database_error": db_error,
        "environment": settings.ENVIRONMENT,
        "mongodb_configured": bool(settings.MONGODB_URI and "localhost" not in settings.MONGODB_URI),
        "rate_limiter": "upstash_redis" if (settings.UPSTASH_REDIS_REST_URL and settings.UPSTASH_REDIS_REST_TOKEN) else "memory",
        "email_provider": get_active_email_provider(),
        "storage": "cloudinary" if settings.CLOUDINARY_CLOUD_NAME else "local",
    }


if os.path.exists(frontend_dist):
    assets_dir = os.path.join(frontend_dist, "assets")
    if os.path.exists(assets_dir):
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/{full_path:path}", tags=["Frontend"])
    async def serve_spa(full_path: str = ""):
        if full_path.startswith("api") or full_path.startswith("uploads") or full_path in ["docs", "redoc", "openapi.json", "health"]:
            return {"detail": "Not Found"}
        base_path = Path(frontend_dist).resolve()
        try:
            target_path = (base_path / full_path.lstrip("/\\")).resolve()
            if (base_path in target_path.parents or target_path == base_path) and full_path and target_path.is_file():
                return FileResponse(str(target_path))
        except (ValueError, RuntimeError):
            pass
        return FileResponse(str(base_path / "index.html"))
else:
    @app.get("/", tags=["Health"])
    async def root():
        return {"status": "ok", "message": "Emam API is running!"}
