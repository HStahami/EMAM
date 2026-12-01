from types import SimpleNamespace
import pytest
from app.config import Settings, validate_production_config
from app.core.rate_limiter import extract_client_ip


def test_production_config_rejects_missing_or_weak_jwt_secret():
    with pytest.raises(RuntimeError, match="missing or empty"):
        validate_production_config(Settings(ENVIRONMENT="production", JWT_SECRET_KEY=""))

    with pytest.raises(RuntimeError, match="trivial/insecure"):
        validate_production_config(Settings(ENVIRONMENT="production", JWT_SECRET_KEY="secret"))

    with pytest.raises(RuntimeError, match="at least 32 characters"):
        validate_production_config(Settings(ENVIRONMENT="production", JWT_SECRET_KEY="short_key_123"))


def test_production_config_accepts_strong_jwt_secret():
    cfg = Settings(
        ENVIRONMENT="production",
        JWT_SECRET_KEY="a_very_strong_enterprise_jwt_secret_key_for_testing_12345",
        ALLOWED_ORIGINS="https://emam.uk",
        CLOUDINARY_CLOUD_NAME="demo",
        RESEND_API_KEY="re_test_123",
    )
    validate_production_config(cfg)


def test_extract_client_ip_prefers_proxy_headers():
    req = SimpleNamespace(
        headers={"x-forwarded-for": "203.0.113.42, 10.0.0.1", "x-real-ip": "198.51.100.5"},
        client=SimpleNamespace(host="127.0.0.1"),
    )
    assert extract_client_ip(req) == "203.0.113.42"

    req_real = SimpleNamespace(headers={"x-real-ip": "198.51.100.5"}, client=SimpleNamespace(host="127.0.0.1"))
    assert extract_client_ip(req_real) == "198.51.100.5"


def test_security_headers_and_request_id_propagation(client):
    resp = client.get("/api/health", headers={"X-Request-ID": "trace-abc-123"})
    assert resp.status_code == 200
    assert resp.headers.get("X-Request-ID") == "trace-abc-123"
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert resp.headers.get("X-Frame-Options") == "SAMEORIGIN"
    assert resp.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    assert "max-age=" in (resp.headers.get("Strict-Transport-Security") or "")

    auto_resp = client.get("/api/health")
    assert auto_resp.status_code == 200
    assert auto_resp.headers.get("X-Request-ID")


def test_rate_limiter_enforces_429_with_retry_after(client):
    for _ in range(15):
        r = client.post("/api/contact/", json={})
        assert r.status_code != 429

    blocked = client.post("/api/contact/", json={})
    assert blocked.status_code == 429
    assert int(blocked.headers.get("Retry-After", "0")) >= 1


@pytest.mark.parametrize(
    "protected_path",
    [
        "/api/audit-logs/",
        "/api/audit-logs/summary",
        "/api/emails/logs",
        "/api/emails/summary",
        "/api/tenants/",
        "/api/dashboard/stats",
        "/api/admins/",
    ],
)
def test_admin_endpoints_reject_unauthenticated_requests(client, protected_path):
    resp = client.get(protected_path)
    assert resp.status_code == 401
