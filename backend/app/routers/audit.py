import re
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from app.core.dependencies import require_admin
from app.core.tenant import resolve_user_tenant_id, tenant_scope_query
from app.database import get_db

router = APIRouter(prefix="/api/audit-logs", tags=["Audit Logs"])


@router.get("", summary="List immutable audit log records (Admin Only)")
@router.get("/", summary="List immutable audit log records (Admin Only)")
async def list_audit_logs(
    request: Request,
    action: Optional[str] = Query(default=None),
    resource_type: Optional[str] = Query(default=None),
    actor: Optional[str] = Query(default=None),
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

    tenant_id = resolve_user_tenant_id(admin_user, request)
    extra: dict = {}
    if action and action.strip():
        extra["action"] = action.strip()
    if resource_type and resource_type.strip():
        extra["resource_type"] = resource_type.strip()
    if actor and actor.strip():
        extra["actor_username"] = {"$regex": re.escape(actor.strip()), "$options": "i"}
    query = tenant_scope_query(tenant_id, extra)

    total = await db.audit_logs.count_documents(query)
    items = []
    cursor = db.audit_logs.find(query).sort("created_at", -1).skip(skip).limit(limit)
    async for doc in cursor:
        doc["id"] = str(doc.pop("_id"))
        if doc.get("created_at"):
            doc["created_at"] = doc["created_at"].isoformat()
        items.append(doc)

    return {
        "items": items,
        "total": total,
        "limit": limit,
        "skip": skip,
    }


@router.get("/summary", summary="Get audit trail filter metadata and counts (Admin Only)")
async def get_audit_summary(request: Request, admin_user: dict = Depends(require_admin)):
    db = get_db()
    if db is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service unavailable.",
        )

    tenant_id = resolve_user_tenant_id(admin_user, request)
    t_query = tenant_scope_query(tenant_id)
    total = await db.audit_logs.count_documents(t_query)
    actions = sorted([a for a in await db.audit_logs.distinct("action", t_query) if a])
    resources = sorted([r for r in await db.audit_logs.distinct("resource_type", t_query) if r])

    return {
        "total": total,
        "actions": actions,
        "resource_types": resources,
    }
