from datetime import timezone, datetime
from typing import Any, Dict, Optional
from fastapi import Request
from app.core.rate_limiter import extract_client_ip
from app.core.tenant import resolve_user_tenant_id


async def log_audit_event(
    db,
    action: str,
    resource_type: str,
    resource_id: Optional[str] = None,
    actor: Optional[Dict[str, Any]] = None,
    details: Optional[Dict[str, Any]] = None,
    request: Optional[Request] = None,
    status: str = "success",
    tenant_id: Optional[str] = None,
) -> None:
    """
    Appends an immutable audit trail entry to `audit_logs`.
    Designed to fail safely so primary workflows never crash if audit persistence errors.
    """
    if db is None:
        return

    try:
        actor_doc = actor or {}
        effective_tenant = tenant_id or resolve_user_tenant_id(actor_doc or None, request)
        doc = {
            "tenant_id": effective_tenant,
            "action": action,
            "resource_type": resource_type,
            "resource_id": str(resource_id) if resource_id else None,
            "actor_id": str(actor_doc.get("_id") or actor_doc.get("id") or ""),
            "actor_username": actor_doc.get("username") or actor_doc.get("email") or "system",
            "actor_role": actor_doc.get("role") or "system",
            "status": status,
            "details": details or {},
            "ip_address": extract_client_ip(request) if request else None,
            "created_at": datetime.now(timezone.utc),
        }
        await db.audit_logs.insert_one(doc)
    except Exception as exc:
        print(f"[AUDIT LOG WARNING] Failed to persist audit entry ({action}): {exc}")
