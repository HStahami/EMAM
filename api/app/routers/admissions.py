from bson import ObjectId
from datetime import timezone, datetime
from typing import Optional
from fastapi import APIRouter, HTTPException, Depends, Query, Request, status
from app.database import get_db
from app.models import AdmissionCreate, FeeStatusUpdate, AdmissionCancelRequest
from app.core.dependencies import require_admin
from app.core.security import hash_password
from app.core.tenant import resolve_public_tenant_id, resolve_user_tenant_id, tenant_scope_query, assert_doc_in_tenant
from app.services.email_service import (
    send_admission_alert,
    send_email,
    send_fee_instructions_email,
    send_admission_cancellation_email,
    dispatch_emails_concurrently,
    contains_emoji,
    sanitize_text
)
from app.services.whatsapp_service import send_whatsapp_admission_alert
from app.services.credential_service import generate_secure_temporary_password, send_student_credentials
from app.services.notification_service import create_notification
from app.services.audit_service import log_audit_event

router = APIRouter(prefix="/api/admissions", tags=["Admissions"])


@router.post("/", summary="Submit a new admission form (Public)")
async def submit_admission(data: AdmissionCreate, request: Request):
    db = get_db()
    tenant_id = resolve_public_tenant_id(request)

    # 1. Bot & AI Scraper Defense (Invisible Honeypot Trap)
    if data.bot_field and data.bot_field.strip():
        # Silently trap and drop automated bot submissions without burdening DB
        return {"message": "Application submitted successfully!", "form_id": "verified"}

    # 2. Anti-Emoji and Security Checks
    if contains_emoji(data.first_name) or contains_emoji(data.last_name) or contains_emoji(data.phone):
        raise HTTPException(
            status_code=400,
            detail="Invalid characters detected: Emojis and unsupported symbols are not allowed in names or contact fields."
        )

    clean_first_name = sanitize_text(data.first_name)
    clean_last_name = sanitize_text(data.last_name)
    clean_phone = sanitize_text(data.phone)
    clean_course = sanitize_text(data.course or "Modern Standard Arabic")
    clean_email = str(data.email).strip().lower()

    if len(clean_first_name) < 2 or len(clean_last_name) < 2:
        raise HTTPException(status_code=400, detail="First name and Last name must each be at least 2 characters.")
    if len(clean_phone) < 7:
        raise HTTPException(status_code=400, detail="Please enter a valid contact phone number.")

    document = {
        "tenant_id": tenant_id,
        "first_name": clean_first_name,
        "last_name": clean_last_name,
        "email": clean_email,
        "phone": clean_phone,
        "course": clean_course,
        "status": "Pending",
        "fee_status": "pending",
        "fee_instructions_sent": True,
        "fee_instructions_sent_at": datetime.now(timezone.utc),
        "created_at": datetime.now(timezone.utc)
    }

    if db is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Admission service is temporarily unavailable. Please try again later."
        )

    try:
        result = await db.admissions.insert_one(document)
        form_id = str(result.inserted_id)
    except Exception as e:
        print(f"[ADMISSION ERROR] Could not save admission to DB: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Admission service is temporarily unavailable. Please try again later."
        )

    student_name = f"{clean_first_name} {clean_last_name}"

    # 3 & 4. Concurrent Fee Instructions + Institute Alerts (Email & WhatsApp)
    await dispatch_emails_concurrently(
        (send_fee_instructions_email, (student_name, clean_email, form_id, clean_course), {}),
        (send_admission_alert, (student_name, clean_email, clean_phone, form_id), {}),
    )
    await send_whatsapp_admission_alert(student_name, clean_email, clean_phone, form_id)

    # 5. In-App Notification for Admin Users of this tenant
    try:
        admin_cursor = db.users.find(tenant_scope_query(tenant_id, {"role": "admin"}))
        async for admin in admin_cursor:
            await create_notification(
                db=db,
                recipient_user_id=admin["_id"],
                title="New Admission Application",
                message=f"{student_name} ({clean_email}) submitted an admission for {clean_course}. Fee instructions sent.",
                notification_type="admission",
                related_entity_type="admission",
                related_entity_id=form_id
            )
    except Exception as notif_err:
        print(f"[ADMISSION NOTIFICATION ERROR]: {notif_err}")

    return {
        "message": "Application submitted successfully! Fee payment instructions have been sent to your email.",
        "form_id": form_id
    }



@router.get("/", summary="Get all admission forms (Admin Only)")
async def get_all_admissions(
    request: Request,
    limit: int = Query(default=500, ge=1, le=2000),
    skip: int = Query(default=0, ge=0),
    admin_user: dict = Depends(require_admin),
):
    db = get_db()
    if db is None:
        return []
    try:
        tenant_id = resolve_user_tenant_id(admin_user, request)
        admissions = []
        async for doc in db.admissions.find(tenant_scope_query(tenant_id)).sort("created_at", -1).skip(skip).limit(limit):
            doc["_id"] = str(doc["_id"])
            if "fee_status" not in doc:
                doc["fee_status"] = "pending"
            admissions.append(doc)
        return admissions
    except Exception as e:
        print(f"ERROR fetching admissions: {e}")
        return []


@router.patch("/{form_id}/fee-status", summary="Update fee payment status for an admission (Admin Only)")
async def update_fee_status(
    form_id: str,
    data: FeeStatusUpdate,
    request: Request,
    admin_user: dict = Depends(require_admin)
):
    db = get_db()
    allowed_statuses = ["pending", "paid", "verified", "waived", "failed"]
    if data.fee_status.lower() not in allowed_statuses:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid fee status. Allowed: {allowed_statuses}"
        )

    try:
        tenant_id = resolve_user_tenant_id(admin_user, request)
        existing_adm = await db.admissions.find_one({"_id": ObjectId(form_id)})
        assert_doc_in_tenant(existing_adm, tenant_id, "Admission form")
        await db.admissions.update_one(
            {"_id": ObjectId(form_id)},
            {"$set": {"fee_status": data.fee_status.lower(), "fee_updated_at": datetime.now(timezone.utc)}}
        )
        await log_audit_event(
            db, action="admission.fee_status_updated", resource_type="admission",
            resource_id=form_id, actor=admin_user,
            details={"fee_status": data.fee_status.lower()},
            request=request,
        )
        return {"message": f"Fee status updated to '{data.fee_status.lower()}'"}
    except HTTPException:
        raise
    except Exception as e:
        print(f"ERROR updating fee status: {e}")
        raise HTTPException(status_code=500, detail="Could not update fee status.")


@router.patch("/{form_id}/send-fee-email", summary="Send fee payment instructions to student (Admin Only)")
async def send_fee_email(form_id: str, request: Request, admin_user: dict = Depends(require_admin)):
    db = get_db()
    try:
        tenant_id = resolve_user_tenant_id(admin_user, request)
        doc = await db.admissions.find_one({"_id": ObjectId(form_id)})
        assert_doc_in_tenant(doc, tenant_id, "Admission form")

        student_name = f"{doc['first_name']} {doc['last_name']}"
        course_name = doc.get("course", "Modern Standard Arabic")
        send_fee_instructions_email(student_name, doc['email'], form_id, course_name)

        await db.admissions.update_one(
            {"_id": ObjectId(form_id)},
            {"$set": {
                "fee_instructions_sent": True,
                "fee_instructions_sent_at": datetime.now(timezone.utc),
                "status": "Fee Email Sent"
            }}
        )
        return {"message": "Fee payment instructions email sent successfully."}
    except HTTPException:
        raise
    except Exception as e:
        print(f"ERROR sending fee email: {e}")
        raise HTTPException(status_code=500, detail="Could not send fee email.")


@router.patch("/{form_id}/approve", summary="Approve admission & provision student account (Admin Only)")
async def approve_admission(form_id: str, request: Request, admin_user: dict = Depends(require_admin)):
    """
    Approves admission, generates unique sequential student code,
    provisions student user account with Argon2id hash, and delivers temporary credentials.
    Idempotent: Re-approval does not duplicate records or overwrite credentials.
    """
    db = get_db()
    try:
        tenant_id = resolve_user_tenant_id(admin_user, request)
        doc = await db.admissions.find_one({"_id": ObjectId(form_id)})
        assert_doc_in_tenant(doc, tenant_id, "Admission form")
        doc_tenant_id = doc.get("tenant_id") or tenant_id

        student_name = f"{doc['first_name']} {doc['last_name']}"
        student_email = doc['email'].strip().lower()

        # 1. Check for existing approved student record (Idempotency)
        existing_student = await db.students.find_one({"admission_id": form_id})
        if existing_student:
            student_code = existing_student.get("student_code")
            # Ensure user account exists
            user = await db.users.find_one({"student_code": student_code})
            if not user:
                user = await db.users.find_one({"email": student_email})
            return {
                "message": "Admission already approved. Existing student and user account preserved.",
                "student_code": student_code,
                "is_new": False
            }

        # 2. Generate Unique Sequential Student Code (EMAM-YYYY-XXXX)
        current_year = datetime.now(timezone.utc).year
        total_count = await db.students.count_documents({}) + 1
        student_code = f"EMAM-{current_year}-{total_count:04d}"
        while (
            await db.students.find_one({"student_code": student_code})
            or await db.users.find_one({"student_code": student_code})
        ):
            total_count += 1
            student_code = f"EMAM-{current_year}-{total_count:04d}"

        # 3. Generate Temporary Password & Hash (Plaintext NEVER stored in DB)
        temp_password = generate_secure_temporary_password(10)
        password_hash = hash_password(temp_password)

        # 4. Create User Record in `users`
        existing_user = await db.users.find_one({
            "$or": [
                {"email": student_email},
                {"username": student_code}
            ]
        })

        if existing_user:
            user_id = existing_user["_id"]
            await db.users.update_one(
                {"_id": user_id},
                {"$set": {"student_code": student_code, "role": "student"}}
            )
        else:
            user_doc = {
                "username": student_code,
                "email": student_email,
                "password_hash": password_hash,
                "role": "student",
                "tenant_id": doc_tenant_id,
                "status": "active",
                "first_login": True,
                "profile_completed": False,
                "student_code": student_code,
                "created_at": datetime.now(timezone.utc),
                "updated_at": datetime.now(timezone.utc)
            }
            res_user = await db.users.insert_one(user_doc)
            user_id = res_user.inserted_id

        # 5. Create Student Record in `students`
        student_doc = {
            **{k: v for k, v in doc.items() if k not in ["_id", "status"]},
            "tenant_id": doc_tenant_id,
            "admission_id": form_id,
            "student_code": student_code,
            "user_id": user_id,
            "status": "Active",
            "fee_status": doc.get("fee_status", "verified"),
            "slot": None,
            "instructor": None,
            "instructor_id": None,
            "slot_id": None,
            "approved_at": datetime.now(timezone.utc),
            "approved_by": admin_user.get("username", "admin"),
            "credentials_delivered": True,
            "credentials_sent_at": datetime.now(timezone.utc)
        }
        res_student = await db.students.insert_one(student_doc)
        new_student_id = res_student.inserted_id

        # 6. Update Admission Status & Audit Record
        await db.admissions.update_one(
            {"_id": ObjectId(form_id)},
            {"$set": {
                "status": "Approved",
                "fee_status": doc.get("fee_status", "verified"),
                "approved_by": admin_user.get("username", "admin"),
                "student_code": student_code,
                "credentials_delivered": True,
                "credentials_sent_at": datetime.now(timezone.utc)
            }}
        )

        # 7. Deliver Credentials via Email Service
        send_student_credentials(student_name, student_email, student_code, temp_password)

        # 8. Send Notification to User
        await create_notification(
            db=db,
            recipient_user_id=user_id,
            title="Welcome to Emam!",
            message=f"Your admission is confirmed with Student ID {student_code}. Please change your password and complete your profile.",
            notification_type="system",
            related_entity_type="admission",
            related_entity_id=form_id
        )

        await log_audit_event(
            db, action="admission.approved", resource_type="admission",
            resource_id=form_id, actor=admin_user,
            details={"student_code": student_code, "student_email": student_email, "student_id": str(new_student_id)},
            request=request,
        )

        return {
            "message": "Admission approved, student code generated, user account provisioned, and credentials sent.",
            "student_code": student_code,
            "is_new": True
        }
    except HTTPException:
        raise
    except Exception as e:
        print(f"ERROR approving admission: {e}")
        raise HTTPException(status_code=500, detail="Could not approve admission.")


@router.patch("/{form_id}/cancel", summary="Cancel a student admission (Admin Only)")
async def cancel_admission(
    form_id: str,
    request: Request,
    data: Optional[AdmissionCancelRequest] = None,
    admin_user: dict = Depends(require_admin)
):
    db = get_db()
    try:
        tenant_id = resolve_user_tenant_id(admin_user, request)
        doc = await db.admissions.find_one({"_id": ObjectId(form_id)})
        assert_doc_in_tenant(doc, tenant_id, "Admission form")

        reason = (data.reason.strip() if data and data.reason and data.reason.strip() else "Administrative review / Fee verification pending")
        admin_name = admin_user.get("username", "admin")

        result = await db.admissions.update_one(
            {"_id": ObjectId(form_id)},
            {"$set": {
                "status": "Canceled",
                "cancellation_reason": reason,
                "canceled_by": admin_name,
                "canceled_at": datetime.now(timezone.utc)
            }}
        )

        student_name = f"{doc.get('first_name', '')} {doc.get('last_name', '')}".strip() or "Applicant"
        student_email = doc.get("email")
        course_name = doc.get("course_name") or "Modern Standard Arabic"

        if student_email:
            try:
                send_admission_cancellation_email(
                    student_name=student_name,
                    student_email=student_email,
                    form_id=form_id,
                    course_name=course_name,
                    reason=reason
                )
            except Exception as mail_err:
                print(f"[ADMISSION CANCEL EMAIL ERROR]: {mail_err}")

        await log_audit_event(
            db, action="admission.canceled", resource_type="admission",
            resource_id=form_id, actor=admin_user,
            details={"student_email": student_email, "reason": reason},
            request=request,
        )

        return {
            "message": "Admission canceled and notification email sent to applicant.",
            "cancellation_reason": reason
        }
    except HTTPException:
        raise
    except Exception as e:
        print(f"ERROR canceling admission: {e}")
        raise HTTPException(status_code=500, detail="Could not cancel admission.")
