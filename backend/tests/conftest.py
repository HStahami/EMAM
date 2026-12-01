import os
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient

# Configure deterministic test environment before importing app modules
os.environ.setdefault("ENVIRONMENT", "testing")
os.environ.setdefault("JWT_SECRET_KEY", "test_enterprise_secret_key_min_32_chars_long")
os.environ["UPSTASH_REDIS_REST_URL"] = ""
os.environ["UPSTASH_REDIS_REST_TOKEN"] = ""

from app.config import settings
from app.core.rate_limiter import _rate_limits
from app.main import app


@pytest.fixture(autouse=True)
def reset_runtime_state(monkeypatch):
    """Isolates rate-limit buckets and ensures no accidental external emails/Redis calls in tests."""
    _rate_limits.clear()
    monkeypatch.setattr(settings, "UPSTASH_REDIS_REST_URL", "")
    monkeypatch.setattr(settings, "UPSTASH_REDIS_REST_TOKEN", "")
    monkeypatch.setattr(settings, "RESEND_API_KEY", "")
    monkeypatch.setattr(settings, "SMTP_USERNAME", "")
    monkeypatch.setattr(settings, "SMTP_PASSWORD", "")
    yield
    _rate_limits.clear()


@pytest.fixture
def client():
    """Returns a TestClient without requiring live MongoDB network access."""
    with patch("app.main.connect_to_mongo", return_value=None), patch(
        "app.main.close_mongo_connection", return_value=None
    ):
        with TestClient(app, raise_server_exceptions=False) as tc:
            yield tc
