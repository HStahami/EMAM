import asyncio
from app.config import settings
from app.services.email_service import (
    _EMAIL_LOG_SINK,
    _is_sensitive_email,
    dispatch_emails_concurrently,
    get_active_email_provider,
    send_email,
)


def test_sensitive_email_detection():
    assert _is_sensitive_email("Instructor Portal Login Credentials", "Temporary Password: abc") is True
    assert _is_sensitive_email("Welcome", "Your Temporary Password is xyz") is True
    assert _is_sensitive_email("Admission Received", "Thank you for applying to Emam.") is False


def test_provider_selection_priority(monkeypatch):
    monkeypatch.setattr(settings, "EMAIL_PROVIDER", "auto")
    assert get_active_email_provider() == "mock"

    monkeypatch.setattr(settings, "SMTP_USERNAME", "user@example.com")
    monkeypatch.setattr(settings, "SMTP_PASSWORD", "app-pass")
    assert get_active_email_provider() == "smtp"

    monkeypatch.setattr(settings, "RESEND_API_KEY", "re_live_test")
    assert get_active_email_provider() == "resend"

    monkeypatch.setattr(settings, "EMAIL_PROVIDER", "smtp")
    assert get_active_email_provider() == "smtp"


def test_send_email_mock_captures_redacted_and_retryable_telemetry():
    sink = []
    token = _EMAIL_LOG_SINK.set(sink)
    try:
        ok1 = send_email("student@example.com", "Instructor Portal Login Credentials", "Temporary Password: Secret123")
        ok2 = send_email("visitor@example.com", "Inquiry Received", "We received your inquiry.")
        assert ok1 is True and ok2 is True
    finally:
        _EMAIL_LOG_SINK.reset(token)

    assert len(sink) == 2
    cred_log, regular_log = sink
    assert cred_log["is_sensitive"] is True
    assert cred_log["can_retry"] is False
    assert "retry_payload" not in cred_log

    assert regular_log["is_sensitive"] is False
    assert regular_log["status"] == "mocked"
    assert regular_log["retry_payload"]["to_email"] == "visitor@example.com"


def test_dispatch_emails_concurrently_runs_and_batches_logs(monkeypatch):
    inserted_batches = []

    async def fake_insert(docs):
        inserted_batches.append(list(docs))

    monkeypatch.setattr("app.services.email_service._insert_email_logs", fake_insert)

    results = asyncio.run(
        dispatch_emails_concurrently(
            (send_email, ("a@example.com", "Alert 1", "Body 1"), {}),
            (send_email, ("b@example.com", "Alert 2", "Body 2"), {}),
        )
    )
    assert results == [True, True]
    assert len(inserted_batches) == 1
    assert len(inserted_batches[0]) == 2
