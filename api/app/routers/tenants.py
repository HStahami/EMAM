import re
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Request, status
from app.config import resolve_portal_url, settings
from app.core.dependencies import require_system_admin
from app.core.security import hash_password
from app.core.tenant import DEFAULT_TENANT_ID, is_valid_tenant_slug, resolve_public_tenant_id, tenant_scope_query
from app.database import get_db
from app.models import TenantCreate, TenantStatusUpdate, TenantUpdate
from app.services.audit_service import log_audit_event
from app.services.credential_service import generate_secure_temporary_password
from app.services.email_service import build_base_email_html, create_table_box, send_email

router = APIRouter(prefix="/api/tenants", tags=["Multi-Tenant Management"])


def _clean_tenant(doc: dict) -> dict:
    return {
        "id": str(doc["_id"]),
        "name": doc.get("name", ""),
        "slug": doc.get("slug", ""),
        "contact_email": doc.get("contact_email", ""),
        "plan": doc.get("plan", "standard"),
        "max_students": doc.get("max_students", 250),
        "max_instructors": doc.get("max_instructors", 25),
        "status": doc.get("status", "active"),
        "is_root": bool(doc.get("is_root", False) or doc.get("slug") == DEFAULT_TENANT_ID),
        "created_at": doc["created_at"].isoformat() if doc.get("created_at") else None,
        "updated_at": doc["updated_at"].isoformat() if doc.get("updated_at") else None,
    }


@router.get("/current", summary="Get public metadata for the active academy tenant")
async def get_current_tenant(request: Request):
    db = get_db()
    slug = resolve_public_tenant_id(request)
    if db is None:
        return {"slug": DEFAULT_TENANT_ID, "name": "Emam Academy", "status": "active", "plan": "enterprise"}

    doc = await db.tenants.find_one({"slug": slug})
    if not doc:
        doc = await db.tenants.find_one({"slug": DEFAULT_TENANT_ID})
    if not doc:
        return {"slug": DEFAULT_TENANT_ID, "name": "Emam Academy", "status": "active", "plan": "enterprise"}

    return {
        "slug": doc.get("slug", DEFAULT_TENANT_ID),
        "name": doc.get("name", "Emam Academy"),
        "status": doc.get("status", "active"),
        "plan": doc.get("plan", "standard"),
    }


@router.get("", summary="List all provisioned academy tenants (System Admin Only)")
@router.get("/", summary="List all provisioned academy tenants (System Admin Only)")
async def list_tenants(current_admin: dict = Depends(require_system_admin)):
    db = get_db()
    if db is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database service unavailable.")

    tenants = []
    async for doc in db.tenants.find().sort("created_at", 1):
        cleaned = _clean_tenant(doc)
        slug = cleaned["slug"]
        cleaned["students_count"] = await db.students.count_documents(tenant_scope_query(slug))
        cleaned["instructors_count"] = await db.instructors.count_documents(tenant_scope_query(slug))
        cleaned["admissions_count"] = await db.admissions.count_documents(tenant_scope_query(slug))
        cleaned["admins_count"] = await db.users.count_documents(tenant_scope_query(slug, {"role": "admin"}))
        tenants.append(cleaned)

    return tenants


@router.post("", summary="Provision a new isolated academy tenant and tenant admin (System Admin Only)")
@router.post("/", summary="Provision a new isolated academy tenant and tenant admin (System Admin Only)")
async def create_tenant(
    req: TenantCreate,
    request: Request,
    current_admin: dict = Depends(require_system_admin),
):
    db = get_db()
    if db is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database service unavailable.")

    slug = req.slug.strip().lower()
    if not is_valid_tenant_slug(slug):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Tenant slug must be 3-50 chars using lowercase letters, numbers, hyphens, or underscores.",
        )

    existing_tenant = await db.tenants.find_one({"slug": slug})
    if existing_tenant:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Tenant slug '{slug}' already exists.")

    contact_email = req.contact_email.strip().lower()
    admin_username = (req.admin_username or f"admin_{slug}").strip().lower()
    admin_username = re.sub(r"[^a-z0-9_-]", "_", admin_username)

    existing_user = await db.users.find_one({
        "$or": [
            {"username": {"$regex": f"^{re.escape(admin_username)}$", "$options": "i"}},
            {"email": {"$regex": f"^{re.escape(contact_email)}$", "$options": "i"}},
        ]
    })
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Admin username or contact email is already registered to another user account.",
        )

    temp_password = req.admin_password.strip() if req.admin_password and len(req.admin_password.strip()) >= 6 else generate_secure_temporary_password(12)
    now = datetime.now(timezone.utc)

    tenant_doc = {
        "name": req.name.strip(),
        "slug": slug,
        "contact_email": contact_email,
        "plan": req.plan.strip().lower() if req.plan else "standard",
        "max_students": max(1, req.max_students),
        "max_instructors": max(1, req.max_instructors),
        "status": "active",
        "is_root": False,
        "created_by": current_admin.get("username", "admin"),
        "created_at": now,
        "updated_at": now,
    }
    res = await db.tenants.insert_one(tenant_doc)
    tenant_doc["_id"] = res.inserted_id

    admin_doc = {
        "username": admin_username,
        "email": contact_email,
        "full_name": f"{req.name.strip()} Administrator",
        "password_hash": hash_password(temp_password),
        "role": "admin",
        "tenant_id": slug,
        "is_system_admin": False,
        "status": "active",
        "is_active": True,
        "first_login": True,
        "profile_completed": True,
        "created_by": current_admin.get("username", "admin"),
        "created_at": now,
        "updated_at": now,
    }
    await db.users.insert_one(admin_doc)

    # Dispatch welcome credentials email
    try:
        table = create_table_box([
            ("Academy Name", req.name.strip(), False),
            ("Tenant Slug", slug, True),
            ("Admin Username", admin_username, True),
            ("Temporary Password", temp_password, True),
            ("Plan", tenant_doc["plan"].upper(), False),
        ], border_color="#690e1f", bg_color="#f8fafc")
        html_body = build_base_email_html(
            title="New Academy Tenant Provisioned",
            recipient_name=f"{req.name.strip()} Team",
            badge_label="Enterprise Tenant",
            body_html=f"<p>Assalamu Alaikum wa Rahmatullah,</p><p>Your isolated academy workspace <strong>{req.name.strip()}</strong> has been provisioned on the Emam Multi-Tenant Platform.</p>",
            highlight_box_html=table,
            button_label="Open Admin Portal",
            button_url=resolve_portal_url("/admin", settings),
            sub_note_html="Please log in with your Tenant Admin credentials and change your password promptly.",
        )
        send_email(
            contact_email,
            f"Emam Enterprise Workspace Provisioned — {req.name.strip()}",
            f"Academy: {req.name.strip()}\nTenant ID: {slug}\nAdmin Username: {admin_username}\nTemporary Password: {temp_password}",
            html_body,
        )
    except Exception as mail_err:
        print(f"[TENANT PROVISION EMAIL WARNING]: {mail_err}")

    await log_audit_event(
        db,
        action="tenant.created",
        resource_type="tenant",
        resource_id=slug,
        actor=current_admin,
        details={"name": req.name.strip(), "plan": tenant_doc["plan"], "admin_username": admin_username},
        request=request,
        tenant_id=DEFAULT_TENANT_ID,
    )

    return {
        "message": f"Academy tenant '{req.name.strip()}' provisioned with isolated admin '{admin_username}'.",
        "tenant": _clean_tenant(tenant_doc),
        "provisioned_admin": {
            "username": admin_username,
            "email": contact_email,
            "temporary_password": temp_password,
            "tenant_id": slug,
        },
    }


@router.patch("/{slug}", summary="Update tenant plan or quotas (System Admin Only)")
async def update_tenant(
    slug: str,
    req: TenantUpdate,
    request: Request,
    current_admin: dict = Depends(require_system_admin),
):
    db = get_db()
    if db is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database service unavailable.")

    clean_slug = slug.strip().lower()
    existing = await db.tenants.find_one({"slug": clean_slug})
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant not found.")

    updates = {"updated_at": datetime.now(timezone.utc)}
    if req.name is not None:
        updates["name"] = req.name.strip()
    if req.contact_email is not None:
        updates["contact_email"] = req.contact_email.strip().lower()
    if req.plan is not None:
        updates["plan"] = req.plan.strip().lower()
    if req.max_students is not None:
        updates["max_students"] = max(1, req.max_students)
    if req.max_instructors is not None:
        updates["max_instructors"] = max(1, req.max_instructors)

    await db.tenants.update_one({"slug": clean_slug}, {"$set": updates})
    updated = await db.tenants.find_one({"slug": clean_slug})

    await log_audit_event(
        db,
        action="tenant.updated",
        resource_type="tenant",
        resource_id=clean_slug,
        actor=current_admin,
        details={k: v for k, v in updates.items() if k != "updated_at"},
        request=request,
        tenant_id=DEFAULT_TENANT_ID,
    )

    return {"message": "Tenant updated successfully.", "tenant": _clean_tenant(updated)}


@router.patch("/{slug}/status", summary="Activate or suspend a tenant workspace (System Admin Only)")
async def update_tenant_status(
    slug: str,
    req: TenantStatusUpdate,
    request: Request,
    current_admin: dict = Depends(require_system_admin),
):
    db = get_db()
    if db is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database service unavailable.")

    clean_slug = slug.strip().lower()
    new_status = req.status.strip().lower()
    if new_status not in ["active", "suspended"]:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Status must be 'active' or 'suspended'.")

    if clean_slug == DEFAULT_TENANT_ID and new_status == "suspended":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="The root Emam tenant cannot be suspended.")

    existing = await db.tenants.find_one({"slug": clean_slug})
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant not found.")

    await db.tenants.update_one(
        {"slug": clean_slug},
        {"$set": {"status": new_status, "updated_at": datetime.now(timezone.utc)}},
    )

    await log_audit_event(
        db,
        action="tenant.status_updated",
        resource_type="tenant",
        resource_id=clean_slug,
        actor=current_admin,
        details={"status": new_status},
        request=request,
        tenant_id=DEFAULT_TENANT_ID,
    )

    return {"message": f"Tenant '{clean_slug}' marked as {new_status}.", "slug": clean_slug, "status": new_status}
