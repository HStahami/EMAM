import re
from typing import Any, Dict, Optional
from fastapi import HTTPException, Request, status
from app.config import settings

DEFAULT_TENANT_ID = "emam"
_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,48}[a-z0-9]$")


def sanitize_tenant_slug(raw: Optional[str]) -> str:
    """Normalizes a tenant slug to lowercase alphanumeric/hyphen/underscore, falling back to DEFAULT_TENANT_ID."""
    if not raw or not isinstance(raw, str):
        return DEFAULT_TENANT_ID
    cleaned = raw.strip().lower()
    if _SLUG_RE.match(cleaned):
        return cleaned
    return DEFAULT_TENANT_ID


def is_valid_tenant_slug(raw: Optional[str]) -> bool:
    if not raw or not isinstance(raw, str):
        return False
    return bool(_SLUG_RE.match(raw.strip().lower()))


def resolve_public_tenant_id(request: Optional[Request]) -> str:
    """Resolves the target tenant for unauthenticated public routes via X-Tenant-ID header or ?tenant= param."""
    if request is None:
        return DEFAULT_TENANT_ID
    header_val = request.headers.get("x-tenant-id")
    if header_val and is_valid_tenant_slug(header_val):
        return header_val.strip().lower()
    query_val = request.query_params.get("tenant")
    if query_val and is_valid_tenant_slug(query_val):
        return query_val.strip().lower()
    return DEFAULT_TENANT_ID


def _is_root_system_admin(user: Optional[dict]) -> bool:
    if not user or user.get("role") != "admin":
        return False
    return (
        user.get("is_system_admin") is True
        or user.get("username", "").strip().lower() == settings.ADMIN_USERNAME.strip().lower()
    )


def resolve_user_tenant_id(user: Optional[dict], request: Optional[Request] = None) -> str:
    """
    Returns the effective tenant_id for an authenticated user.
    Regular admins/instructors/students are strictly bound to their user record's `tenant_id`.
    Only the Root System Administrator may inspect another workspace via `X-Tenant-ID`.
    """
    if not user:
        return resolve_public_tenant_id(request)

    user_tenant = sanitize_tenant_slug(user.get("tenant_id"))
    if _is_root_system_admin(user) and request is not None:
        override = request.headers.get("x-tenant-id") or request.query_params.get("tenant")
        if override and is_valid_tenant_slug(override):
            return override.strip().lower()
    return user_tenant


def tenant_scope_query(tenant_id: str, extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Builds a MongoDB filter dict strictly scoped to `tenant_id`.
    Safely combines with existing `$or` / `$and` clauses in `extra`.
    """
    clean_tid = sanitize_tenant_slug(tenant_id)
    if clean_tid == DEFAULT_TENANT_ID:
        tenant_clause: Dict[str, Any] = {
            "$or": [{"tenant_id": DEFAULT_TENANT_ID}, {"tenant_id": {"$exists": False}}, {"tenant_id": None}]
        }
    else:
        tenant_clause = {"tenant_id": clean_tid}

    if not extra:
        return tenant_clause

    if "$or" in extra and "$or" in tenant_clause:
        base_extra = {k: v for k, v in extra.items()}
        existing_and = list(base_extra.pop("$and", []))
        existing_and.append(tenant_clause)
        return {**base_extra, "$and": existing_and}

    return {**extra, **tenant_clause}


def assert_doc_in_tenant(doc: Optional[dict], tenant_id: str, entity_name: str = "Resource") -> None:
    """Prevents cross-tenant IDOR access when fetching by direct ObjectId."""
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{entity_name} not found")
    doc_tid = sanitize_tenant_slug(doc.get("tenant_id"))
    if doc_tid != sanitize_tenant_slug(tenant_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{entity_name} not found")


def resolve_optional_tenant_id(request: Optional[Request]) -> str:
    """
    For mixed public/authenticated endpoints (e.g., GET /api/instructors/):
    - If a valid Bearer JWT is attached, binds non-root users strictly to their token's `tenant_id`
      and allows root admins to inspect `X-Tenant-ID`.
    - Otherwise falls back to public `X-Tenant-ID` / `?tenant=` / DEFAULT_TENANT_ID.
    """
    if request is not None:
        auth_header = request.headers.get("authorization") or ""
        if auth_header.lower().startswith("bearer "):
            token = auth_header[7:].strip()
            if token:
                try:
                    from app.core.security import decode_access_token
                    payload = decode_access_token(token)
                    if payload:
                        token_tid = sanitize_tenant_slug(payload.get("tenant_id"))
                        role = payload.get("role")
                        if role == "admin" and token_tid == DEFAULT_TENANT_ID:
                            override = request.headers.get("x-tenant-id") or request.query_params.get("tenant")
                            if override and is_valid_tenant_slug(override):
                                return override.strip().lower()
                        return token_tid
                except Exception:
                    pass
    return resolve_public_tenant_id(request)
