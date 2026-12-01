import re
from datetime import datetime, timezone
from typing import Optional
from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from app.config import settings
from app.core.dependencies import require_admin
from app.database import get_db
from app.services.audit_service import log_audit_event
from app.services.email_service import get_active_email_provider, send_email

router = APIRouter(prefix="/api/emails", tags=["Email Delivery Logs"])


@router.get("/logs", summary="List email delivery logs (Admin Only)")
async def list_email_logs(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    provider: Optional[str] = Query(default=None),
    recipient: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    skip: int = Query(default=0, ge=0),
    admin_user: dict = Depends(require_admin),
):
    db = get_db()
    if db is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service unavailable.",
        )

    query: dict = {}
    if status_filter and status_filter.strip():
        query["status"] = status_filter.strip().lower()
    if provider and provider.strip():
        query["provider"] = provider.strip().lower()
    if recipient and recipient.strip():
        query["to_email"] = {"$regex": re.escape(recipient.strip()), "$options": "i"}

    total = await db.email_logs.count_documents(query)
    items = []
    cursor = (
        db.email_logs.find(query, {"retry_payload": 0})
        .sort("created_at", -1)
        .skip(skip)
        .limit(limit)
    )
    async for doc in cursor:
        doc["id"] = str(doc.pop("_id"))
        if doc.get("created_at"):
            doc["created_at"] = doc["created_at"].isoformat()
        if doc.get("retried_at"):
            doc["retried_at"] = doc["retried_at"].isoformat()
        items.append(doc)

    return {
        "items": items,
        "total": total,
        "limit": limit,
        "skip": skip,
    }


@router.get("/summary", summary="Get email transport configuration & delivery summary (Admin Only)")
async def get_email_summary(admin_user: dict = Depends(require_admin)):
    db = get_db()
    if db is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service unavailable.",
        )

    total = await db.email_logs.count_documents({})
    sent = await db.email_logs.count_documents({"status": "sent"})
    failed = await db.email_logs.count_documents({"status": "failed"})
    mocked = await db.email_logs.count_documents({"status": "mocked"})

    return {
        "total": total,
        "sent": sent,
        "failed": failed,
        "mocked": mocked,
        "active_provider": get_active_email_provider(),
        "resend_configured": bool(getattr(settings, "RESEND_API_KEY", "").strip()),
        "smtp_configured": bool(settings.SMTP_USERNAME and settings.SMTP_PASSWORD),
    }


@router.post("/logs/{log_id}/retry", summary="Retry a failed non-sensitive email (Admin Only)")
async def retry_failed_email(
    log_id: str,
    request: Request,
    admin_user: dict = Depends(require_admin),
):
    db = get_db()
    if db is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service unavailable.",
        )

    try:
        oid = ObjectId(log_id)
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid email log ID.")

    log_doc = await db.email_logs.find_one({"_id": oid})
    if not log_doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Email log entry not found.")

    if log_doc.get("is_sensitive") or not log_doc.get("can_retry"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This email cannot be automatically retried (either already delivered or contains redacted credentials).",
        )

    payload = log_doc.get("retry_payload")
    if not payload or not payload.get("to_email"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Retry payload is unavailable for this entry.",
        )

    ok = send_email(
        to_email=payload["to_email"],
        subject=payload["subject"],
        body=payload["body"],
        html_body=payload.get("html_body"),
    )

    now = datetime.now(timezone.utc)
    if ok:
        await db.email_logs.update_one(
            {"_id": oid},
            {"$set": {"can_retry": False, "retried_at": now, "retried_success": True}},
        )

    await log_audit_event(
        db,
        action="email.retried",
        resource_type="email_log",
        resource_id=log_id,
        actor=admin_user,
        details={"to_email": payload["to_email"], "success": bool(ok)},
        request=request,
        status="success" if ok else "failure",
    )

    if not ok:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Retry attempt failed. Check Email Logs for the latest transport error.",
        )

    return {"message": f"Email successfully re-dispatched to {payload['to_email']}.", "success": True}
