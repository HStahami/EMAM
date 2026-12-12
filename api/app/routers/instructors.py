import re
from urllib.parse import quote_plus
from bson import ObjectId
from datetime import timezone, datetime
from fastapi import APIRouter, HTTPException, File, UploadFile, Form, Depends, Query, status, Request
from typing import Optional, List
from app.database import get_db
from app.core.dependencies import get_current_user, require_admin, require_roles
from app.core.security import hash_password
from app.core.tenant import (
    resolve_public_tenant_id,
    resolve_user_tenant_id,
    resolve_optional_tenant_id,
    tenant_scope_query,
    assert_doc_in_tenant,
)
from app.models import FacultyApplicationCreate, FacultyApplicationCancelRequest, InstructorDeactivateRequest
from app.services.storage_service import upload_media_file
from app.services.class_progress_service import (
    DEFAULT_TOTAL_CLASSES,
    build_module_lookup,
    compute_class_progress,
    is_session_conducted,
    resolve_slot_course_info,
    session_matches_instructor,
    session_matches_slot,
)
from app.services.credential_service import generate_secure_temporary_password, send_instructor_credentials
from app.services.email_service import (
    send_instructor_application_alert,
    send_instructor_application_ack,
    send_instructor_cancellation_email,
    send_instructor_deactivation_email,
    send_instructor_reactivation_email,
    dispatch_emails_concurrently,
    contains_emoji,
    sanitize_text
)
from app.services.notification_service import create_notification
from app.services.audit_service import log_audit_event

router = APIRouter(prefix="/api/instructors", tags=["Instructors"])


def _format_instructor(doc: dict) -> dict:
    doc["id"] = str(doc["_id"])
    doc["_id"] = str(doc["_id"])
    if doc.get("user_id"):
        doc["user_id"] = str(doc["user_id"])
    doc["email"] = doc.get("email", "")
    doc["username"] = doc.get("username", "")
    if "about" not in doc:
        doc["about"] = doc.get("bio", doc.get("specialty", ""))
    if "bio" not in doc:
        doc["bio"] = doc.get("about", "")
    if "specialty" not in doc:
        doc["specialty"] = doc.get("specialization", doc.get("about", ""))
    if "specialization" not in doc:
        doc["specialization"] = doc.get("specialty", "")
    if "is_active" not in doc:
        doc["is_active"] = True
    if "avatar" not in doc or not doc["avatar"]:
        if doc.get("avatar_url"):
            doc["avatar"] = doc["avatar_url"]
        else:
            name_quoted = quote_plus(doc.get("name", "Instructor"))
            doc["avatar"] = f"https://ui-avatars.com/api/?name={name_quoted}&background=690e1f&color=f1a32a&size=150&font-size=0.33&bold=true"
    doc["avatar_url"] = doc.get("avatar")
    return doc


@router.get("/", summary="Get all instructors with slot and student info (Public)")
async def get_all_instructors(request: Request):
    db = get_db()
    if db is None:
        return []
    try:
        tenant_id = resolve_optional_tenant_id(request)
        instructors = []
        async for doc in db.instructors.find(tenant_scope_query(tenant_id)):
            inst = _format_instructor(doc)
            # Fetch students assigned to this instructor
            students = []
            query = tenant_scope_query(tenant_id, {
                "$or": [
                    {"instructor": inst["name"]},
                    {"instructor_id": ObjectId(inst["id"])}
                ]
            })
            async for s in db.students.find(query):
                students.append({
                    "student_id": str(s["_id"]),
                    "student_code": s.get("student_code", ""),
                    "name": f"{s.get('first_name', '')} {s.get('last_name', '')}",
                    "slot": s.get("slot")
                })
            inst["students"] = students
            inst["total_students"] = len(students)
            instructors.append(inst)
        return instructors
    except Exception as e:
        print(f"ERROR fetching instructors: {e}")
        return []


@router.get("/me", summary="Get current logged-in instructor profile")
async def get_my_profile(current_user: dict = Depends(get_current_user)):
    """Allows authenticated instructor to retrieve their own full profile."""
    if current_user.get("role") not in ["instructor", "admin"]:
        raise HTTPException(status_code=403, detail="Access denied: Instructor account required.")

    db = get_db()
    instructor = await db.instructors.find_one({"user_id": current_user["_id"]})
    if not instructor:
        instructor = await db.instructors.find_one({"email": current_user.get("email")})
    if not instructor:
        raise HTTPException(status_code=404, detail="Instructor profile not linked.")

    formatted = _format_instructor(instructor)
    if not formatted.get("email") and current_user.get("email"):
        formatted["email"] = current_user.get("email")
    return formatted


@router.patch("/profile", summary="Update current logged-in instructor profile")
async def update_my_profile(
    request: Request,
    current_user: dict = Depends(get_current_user)
):
    """
    Allows authenticated instructor to update their own profile details.
    Accepts both application/json and multipart/form-data.
    Security: Role, account status, and user_id cannot be modified here.
    """
    if current_user.get("role") not in ["instructor", "admin"]:
        raise HTTPException(status_code=403, detail="Access denied: Instructor account required.")

    db = get_db()
    instructor = await db.instructors.find_one({"user_id": current_user["_id"]})
    if not instructor:
        instructor = await db.instructors.find_one({"email": current_user.get("email")})
    if not instructor:
        raise HTTPException(status_code=404, detail="Instructor profile not found.")

    content_type = request.headers.get("content-type", "")
    update_dict = {"updated_at": datetime.now(timezone.utc)}

    if "application/json" in content_type:
        body = await request.json()
        if "name" in body and body["name"]:
            update_dict["name"] = body["name"].strip()
        bio_val = body.get("bio") or body.get("about")
        if bio_val is not None:
            update_dict["bio"] = bio_val.strip()
            update_dict["about"] = bio_val.strip()
        spec_val = body.get("specialization") or body.get("specialty")
        if spec_val is not None:
            update_dict["specialization"] = spec_val.strip()
            update_dict["specialty"] = spec_val.strip()
        if "avatar_url" in body and body["avatar_url"]:
            update_dict["avatar"] = body["avatar_url"]
            update_dict["avatar_url"] = body["avatar_url"]
    else:
        form = await request.form()
        if "name" in form and form["name"]:
            update_dict["name"] = str(form["name"]).strip()
        bio_val = form.get("bio") or form.get("about")
        if bio_val is not None:
            update_dict["bio"] = str(bio_val).strip()
            update_dict["about"] = str(bio_val).strip()
        spec_val = form.get("specialization") or form.get("specialty")
        if spec_val is not None:
            update_dict["specialization"] = str(spec_val).strip()
            update_dict["specialty"] = str(spec_val).strip()
        if "avatar_url" in form and form["avatar_url"]:
            update_dict["avatar"] = str(form["avatar_url"])
            update_dict["avatar_url"] = str(form["avatar_url"])
        avatar_file = form.get("avatar")
        if avatar_file and hasattr(avatar_file, "filename") and avatar_file.filename:
            avatar_url = await upload_media_file(avatar_file, folder="instructors", prefix="instructor")
            update_dict["avatar"] = avatar_url
            update_dict["avatar_url"] = avatar_url

    await db.instructors.update_one({"_id": instructor["_id"]}, {"$set": update_dict})
    updated = await db.instructors.find_one({"_id": instructor["_id"]})
    formatted = _format_instructor(updated)
    return {
        "message": "Profile updated successfully.",
        "instructor": formatted,
        **formatted
    }


@router.get("/dashboard-stats", summary="Get instructor operational dashboard metrics")
async def get_instructor_dashboard_stats(current_user: dict = Depends(get_current_user)):
    """
    Computes real-time stats for the authenticated instructor's dashboard:
    - Total assigned students
    - Active classes / slots
    - Pending submissions to review
    - Total tasks assigned
    - Attendance marked today
    - Unread notifications
    """
    if current_user.get("role") not in ["instructor", "admin"]:
        raise HTTPException(status_code=403, detail="Access denied: Instructor account required.")

    db = get_db()
    instructor = await db.instructors.find_one({"user_id": current_user["_id"]})
    if not instructor:
        instructor = await db.instructors.find_one({"email": current_user.get("email")})

    inst_oid = instructor["_id"] if instructor else current_user["_id"]
    inst_name = instructor.get("name") if instructor else None

    # 1. Total Assigned Students
    student_query = {
        "$or": [
            {"instructor_id": inst_oid},
            {"instructor": inst_name}
        ]
    } if inst_name else {"instructor_id": inst_oid}
    total_students = await db.students.count_documents(student_query)

    # 2. Active Classes / Slots & Course Progress
    distinct_slots = await db.enrollments.distinct("slot_id", {"instructor_id": inst_oid, "status": "active"})
    active_classes = len(distinct_slots) if distinct_slots else 1

    all_modules = await db.modules.find({}).to_list(100)
    all_enrollments = await db.enrollments.find({"instructor_id": inst_oid, "status": {"$in": ["active", "Active"]}}).to_list(500)
    modules_by_id, modules_by_name = build_module_lookup(all_modules)
    inst_slot_docs = []
    for s_oid in distinct_slots:
        s_doc = await db.slots.find_one({"_id": s_oid})
        if s_doc:
            inst_slot_docs.append(s_doc)

    total_planned_classes = 0
    for s_doc in inst_slot_docs:
        _, s_total = resolve_slot_course_info(s_doc, all_enrollments, modules_by_id, modules_by_name)
        total_planned_classes += s_total
    if total_planned_classes == 0:
        _, fallback_total = resolve_slot_course_info(None, all_enrollments, modules_by_id, modules_by_name)
        total_planned_classes = fallback_total * active_classes

    inst_id_candidates = [str(inst_oid), str(current_user["_id"])]
    all_sessions = await db.class_sessions.find({}).to_list(1000)
    conducted_classes = sum(
        1 for sess in all_sessions
        if is_session_conducted(sess) and session_matches_instructor(sess, inst_id_candidates, inst_name or "")
    )
    overall_class_progress = compute_class_progress(conducted_classes, total_planned_classes)

    # 3. Tasks Assigned & Pending Submissions
    task_ids = [t["_id"] async for t in db.tasks.find({"instructor_id": inst_oid})]
    tasks_assigned = len(task_ids)

    pending_submissions = await db.submissions.count_documents({
        "task_id": {"$in": task_ids},
        "status": "submitted"
    }) if task_ids else 0

    # 4. Attendance Today
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    attendance_today = await db.attendance.count_documents({
        "instructor_id": inst_oid,
        "date": today_str
    })

    # 5. Unread Notifications
    unread_notifications = await db.notifications.count_documents({
        "recipient_user_id": current_user["_id"],
        "is_read": False
    })

    return {
        "total_students": total_students,
        "active_students": total_students,
        "active_classes": active_classes,
        "assigned_classes": active_classes,
        "total_classes": overall_class_progress["total_classes"],
        "completed_classes": overall_class_progress["completed_classes"],
        "remaining_classes": overall_class_progress["remaining_classes"],
        "course_progress_percent": overall_class_progress["progress_percent"],
        "pending_submissions": pending_submissions,
        "tasks_assigned": tasks_assigned,
        "attendance_today": attendance_today,
        "unread_notifications": unread_notifications,
        "avg_attendance_rate": 95.0
    }


@router.get("/my-students", summary="Get students assigned to current instructor")
async def get_my_students(current_user: dict = Depends(get_current_user)):
    """
    Returns the student roster assigned to the authenticated instructor.
    Enriched with attendance rate and module info.
    """
    if current_user.get("role") not in ["instructor", "admin"]:
        raise HTTPException(status_code=403, detail="Access denied: Instructor account required.")

    db = get_db()
    instructor = await db.instructors.find_one({"user_id": current_user["_id"]})
    if not instructor:
        instructor = await db.instructors.find_one({"email": current_user.get("email")})

    inst_oid = instructor["_id"] if instructor else current_user["_id"]
    inst_name = instructor.get("name") if instructor else None

    # Find students assigned
    query = {
        "$or": [
            {"instructor_id": inst_oid},
            {"instructor": inst_name}
        ]
    } if inst_name else {"instructor_id": inst_oid}

    students = []
    async for s in db.students.find(query).sort("approved_at", -1):
        s_id = s["_id"]
        # Attendance calculation
        total_att = await db.attendance.count_documents({"student_id": s_id})
        present_att = await db.attendance.count_documents({"student_id": s_id, "status": "present"})
        attendance_rate = round((present_att / total_att * 100), 1) if total_att > 0 else 100.0

        # Pending tasks count
        submissions_count = await db.submissions.count_documents({"student_id": s_id})

        students.append({
            "id": str(s_id),
            "_id": str(s_id),
            "student_code": s.get("student_code", f"EMAM-{str(s_id)[-4:].upper()}"),
            "first_name": s.get("first_name", ""),
            "last_name": s.get("last_name", ""),
            "name": f"{s.get('first_name', '')} {s.get('last_name', '')}".strip() or s.get("name", "Student"),
            "course": s.get("course") or s.get("preferred_course") or "Modern Standard Arabic",
            "selected_module": s.get("selected_module") or s.get("module") or "Standard",
            "slot": s.get("slot", "Unassigned"),
            "slot_id": str(s["slot_id"]) if s.get("slot_id") else None,
            "status": s.get("status", "Active"),
            "attendance_rate": attendance_rate,
            "total_submissions": submissions_count,
            "profile_image": s.get("profile_image")
        })

    return students


@router.get("/my-classes", summary="Get classes/slots assigned to current instructor")
async def get_my_classes(current_user: dict = Depends(get_current_user)):
    """
    Returns active classes/slots taught by this instructor with student counts.
    """
    if current_user.get("role") not in ["instructor", "admin"]:
        raise HTTPException(status_code=403, detail="Access denied: Instructor account required.")

    db = get_db()
    instructor = await db.instructors.find_one({"user_id": current_user["_id"]})
    if not instructor:
        instructor = await db.instructors.find_one({"email": current_user.get("email")})

    inst_oid = instructor["_id"] if instructor else current_user["_id"]

    # Gather enrollments
    classes_map = {}
    async for enr in db.enrollments.find({"instructor_id": inst_oid, "status": {"$in": ["active", "Active"]}}):
        slot_id = enr.get("slot_id")
        slot_key = str(slot_id) if slot_id else "general"
        if slot_key not in classes_map:
            slot_doc = await db.slots.find_one({"_id": slot_id}) if slot_id else None
            classes_map[slot_key] = {
                "slot_id": slot_key,
                "days": slot_doc.get("days", "Flexible Schedule") if slot_doc else "Flexible Schedule",
                "time": slot_doc.get("time", "TBD") if slot_doc else "TBD",
                "is_live": bool(slot_doc.get("is_live", False)) if slot_doc else False,
                "live_started_at": slot_doc["live_started_at"].isoformat() if (slot_doc and slot_doc.get("live_started_at")) else None,
                "students_count": 0,
                "student_ids": []
            }
        classes_map[slot_key]["students_count"] += 1
        classes_map[slot_key]["student_ids"].append(str(enr["student_id"]))

    # Also check legacy slots from student records if enrollments are sparse
    async for s in db.students.find({"instructor_id": inst_oid}):
        slot_name = s.get("slot")
        if slot_name and not classes_map:
            slot_key = slot_name
            if slot_key not in classes_map:
                parts = slot_name.split("—")
                slot_doc = await db.slots.find_one({"$or": [{"days": parts[0].strip()}, {"days": slot_name}]})
                classes_map[slot_key] = {
                    "slot_id": str(slot_doc["_id"]) if slot_doc else slot_key,
                    "days": parts[0].strip() if len(parts) > 0 else slot_name,
                    "time": parts[1].strip() if len(parts) > 1 else (slot_doc.get("time", "TBD") if slot_doc else "TBD"),
                    "is_live": bool(slot_doc.get("is_live", False)) if slot_doc else False,
                    "live_started_at": slot_doc["live_started_at"].isoformat() if (slot_doc and slot_doc.get("live_started_at")) else None,
                    "students_count": 0,
                    "student_ids": []
                }
            classes_map[slot_key]["students_count"] += 1
            classes_map[slot_key]["student_ids"].append(str(s["_id"]))

    # If no specific slot assigned yet, provide active slots from catalog
    if not classes_map:
        async for s_doc in db.slots.find({"status": "Active"}).sort("created_at", 1).limit(5):
            s_id = str(s_doc["_id"])
            classes_map[s_id] = {
                "slot_id": s_id,
                "days": s_doc.get("days", "Class Session"),
                "time": s_doc.get("time", "TBD"),
                "is_live": bool(s_doc.get("is_live", False)),
                "live_started_at": s_doc["live_started_at"].isoformat() if s_doc.get("live_started_at") else None,
                "students_count": 0,
                "student_ids": []
            }

    if not classes_map:
        classes_map["general"] = {
            "slot_id": "general",
            "days": "General Classroom",
            "time": "Open Live Session",
            "is_live": False,
            "live_started_at": None,
            "students_count": 0,
            "student_ids": []
        }

    # Enrich each class with course name & conducted/remaining class progress
    all_modules = await db.modules.find({}).to_list(100)
    all_enrollments = await db.enrollments.find({"instructor_id": inst_oid, "status": {"$in": ["active", "Active"]}}).to_list(500)
    all_sessions = await db.class_sessions.find({}).to_list(1000)
    modules_by_id, modules_by_name = build_module_lookup(all_modules)
    inst_name = instructor.get("name") if instructor else (current_user.get("full_name") or current_user.get("username") or "")
    inst_id_candidates = [str(inst_oid), str(current_user["_id"])]

    slot_docs_by_id = {}
    for s_key in classes_map:
        if ObjectId.is_valid(s_key):
            slot_docs_by_id[s_key] = await db.slots.find_one({"_id": ObjectId(s_key)})

    enriched = []
    for s_key, item in classes_map.items():
        slot_doc = slot_docs_by_id.get(s_key)
        slot_title = f"{item.get('days', '')} {item.get('time', '')}".strip()
        course_name, total_planned = resolve_slot_course_info(
            slot_doc, all_enrollments, modules_by_id, modules_by_name
        )
        conducted = sum(
            1 for sess in all_sessions
            if is_session_conducted(sess)
            and session_matches_slot(sess, item.get("slot_id", s_key), slot_title)
            and (
                session_matches_instructor(sess, inst_id_candidates, inst_name)
                or not sess.get("instructor_id")
            )
        )
        item["course_name"] = course_name
        item["class_progress"] = compute_class_progress(conducted, total_planned or DEFAULT_TOTAL_CLASSES)
        enriched.append(item)

    return enriched


@router.post("/", summary="Add a new instructor (Admin Only)")
async def add_instructor(
    request: Request,
    name: str = Form(...),
    email: str = Form(...),
    about: Optional[str] = Form(""),
    specialty: Optional[str] = Form(""),
    avatar: Optional[UploadFile] = File(None),
    admin_user: dict = Depends(require_admin)
):
    db = get_db()
    tenant_id = resolve_user_tenant_id(admin_user, request)
    email_clean = email.strip().lower()

    if not email_clean or "@" not in email_clean:
        raise HTTPException(status_code=400, detail="A valid instructor email address is required.")

    # 1. Prevent duplicate email in users and instructors
    existing_user = await db.users.find_one({"email": email_clean})
    if existing_user:
        raise HTTPException(status_code=400, detail=f"An account with email '{email_clean}' already exists.")

    existing_instructor = await db.instructors.find_one({"email": email_clean})
    if existing_instructor:
        raise HTTPException(status_code=400, detail=f"An instructor with email '{email_clean}' already exists.")

    # 2. Upload avatar or generate fallback avatar
    avatar_url = None
    if avatar and avatar.filename:
        avatar_url = await upload_media_file(avatar, folder="instructors", prefix="instructor")
    else:
        name_quoted = quote_plus(name.strip())
        avatar_url = f"https://ui-avatars.com/api/?name={name_quoted}&background=C5E5E8&color=072224&size=150&font-size=0.33&bold=true"

    # 3. Generate unique username
    base_user = re.sub(r'[^a-zA-Z0-9]', '', name.strip().lower())
    if len(base_user) < 3:
        base_user = email_clean.split("@")[0]
        base_user = re.sub(r'[^a-zA-Z0-9]', '', base_user)
    if not base_user:
        base_user = "instructor"

    candidate_username = base_user
    counter = 1
    while await db.users.find_one({"username": candidate_username}):
        candidate_username = f"{base_user}{counter}"
        counter += 1

    username = candidate_username

    # 4. Generate cryptographically strong temporary password & hash with Argon2id
    temp_password = generate_secure_temporary_password(10)
    pwd_hash = hash_password(temp_password)

    try:
        # 5. Provision user record in db.users
        user_doc = {
            "username": username,
            "email": email_clean,
            "password_hash": pwd_hash,
            "role": "instructor",
            "tenant_id": tenant_id,
            "status": "active",
            "first_login": True,
            "profile_completed": True,
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc)
        }
        res_user = await db.users.insert_one(user_doc)
        user_id = res_user.inserted_id

        # 6. Save instructor profile linked to user_id
        doc = {
            "tenant_id": tenant_id,
            "user_id": user_id,
            "name": name.strip(),
            "email": email_clean,
            "username": username,
            "about": about or specialty or "",
            "specialty": specialty or about or "",
            "avatar": avatar_url,
            "is_active": True,
            "created_at": datetime.now(timezone.utc)
        }
        result = await db.instructors.insert_one(doc)
        inst_id = result.inserted_id

        # 7. Dispatch official credentials email
        email_sent = False
        try:
            email_sent = send_instructor_credentials(
                instructor_name=name.strip(),
                instructor_email=email_clean,
                username=username,
                temp_password=temp_password
            )
        except Exception as mail_err:
            print(f"[INSTRUCTOR ADD] Note: Email delivery notice: {mail_err}")

        return {
            "message": "Instructor added and login credentials dispatched to email.",
            "id": str(inst_id),
            "user_id": str(user_id),
            "username": username,
            "email": email_clean,
            "avatar": avatar_url,
            "email_sent": email_sent
        }
    except HTTPException:
        raise
    except Exception as e:
        print(f"ERROR adding instructor: {e}")
        raise HTTPException(status_code=500, detail="Could not add instructor.")


@router.put("/{instructor_id}", summary="Update an instructor (Admin Only)")
async def update_instructor(
    instructor_id: str,
    request: Request,
    name: str = Form(...),
    email: Optional[str] = Form(None),
    about: Optional[str] = Form(""),
    specialty: Optional[str] = Form(""),
    is_active: Optional[bool] = Form(True),
    avatar: Optional[UploadFile] = File(None),
    admin_user: dict = Depends(require_admin)
):
    db = get_db()
    try:
        tenant_id = resolve_user_tenant_id(admin_user, request)
        existing = await db.instructors.find_one({"_id": ObjectId(instructor_id)})
        assert_doc_in_tenant(existing, tenant_id, "Instructor")

        email_clean = email.strip().lower() if email else existing.get("email")

        # If email is modified, ensure no collision
        if email_clean and email_clean != existing.get("email"):
            if await db.users.find_one({"email": email_clean, "_id": {"$ne": existing.get("user_id")}}):
                raise HTTPException(status_code=400, detail="Another account is already using this email.")
            if await db.instructors.find_one({"email": email_clean, "_id": {"$ne": ObjectId(instructor_id)}}):
                raise HTTPException(status_code=400, detail="Another instructor is already using this email.")

        update_data = {
            "name": name.strip(),
            "about": about or specialty or "",
            "specialty": specialty or about or "",
            "is_active": is_active if is_active is not None else existing.get("is_active", True),
            "updated_at": datetime.now(timezone.utc)
        }
        if email_clean:
            update_data["email"] = email_clean

        if avatar and avatar.filename:
            update_data["avatar"] = await upload_media_file(avatar, folder="instructors", prefix="instructor")

        await db.instructors.update_one({"_id": ObjectId(instructor_id)}, {"$set": update_data})

        # Synchronize linked account in db.users
        user_id = existing.get("user_id")
        user_updates = {
            "updated_at": datetime.now(timezone.utc),
            "status": "active" if update_data["is_active"] else "inactive"
        }
        if email_clean:
            user_updates["email"] = email_clean

        if user_id:
            await db.users.update_one({"_id": user_id}, {"$set": user_updates})
        elif existing.get("email"):
            await db.users.update_one({"email": existing.get("email"), "role": "instructor"}, {"$set": user_updates})

        return {"message": "Instructor updated successfully."}
    except HTTPException:
        raise
    except Exception as e:
        print(f"ERROR updating instructor: {e}")
        raise HTTPException(status_code=500, detail="Could not update instructor.")


@router.post("/{instructor_id}/deactivate", summary="Deactivate an instructor account with reason (Admin Only)")
async def deactivate_instructor(
    instructor_id: str,
    request: Request,
    data: Optional[InstructorDeactivateRequest] = None,
    admin_user: dict = Depends(require_admin)
):
    db = get_db()
    try:
        tenant_id = resolve_user_tenant_id(admin_user, request)
        existing = await db.instructors.find_one({"_id": ObjectId(instructor_id)})
        assert_doc_in_tenant(existing, tenant_id, "Instructor")

        reason = (data.reason.strip() if data and data.reason and data.reason.strip() else "Administrative restructuring or schedule adjustment")
        now = datetime.now(timezone.utc)

        # Update instructor record
        await db.instructors.update_one(
            {"_id": ObjectId(instructor_id)},
            {"$set": {
                "is_active": False,
                "deactivated_at": now,
                "deactivation_reason": reason,
                "deactivated_by": admin_user.get("email") or admin_user.get("username", "admin"),
                "updated_at": now
            }}
        )

        # Update linked user account
        user_id = existing.get("user_id")
        if user_id:
            await db.users.update_one({"_id": user_id}, {"$set": {"status": "inactive", "is_active": False, "updated_at": now}})
        elif existing.get("email"):
            await db.users.update_one({"email": existing.get("email"), "role": "instructor"}, {"$set": {"status": "inactive", "is_active": False, "updated_at": now}})

        # Send official deactivation notification email
        inst_email = existing.get("email")
        inst_name = existing.get("name", "Instructor")
        if inst_email:
            try:
                send_instructor_deactivation_email(inst_name, inst_email, reason)
            except Exception as mail_err:
                print(f"[INSTRUCTOR DEACTIVATE EMAIL ERROR]: {mail_err}")

        # In-app notification if user_id exists
        if user_id:
            try:
                await create_notification(
                    db=db,
                    recipient_user_id=user_id,
                    title="Instructor Account Deactivated",
                    message=f"Your instructor account has been transitioned to inactive. Reason: {reason}",
                    notification_type="system",
                    related_entity_type="instructor",
                    related_entity_id=instructor_id,
                )
            except Exception as notif_err:
                print(f"[INSTRUCTOR DEACTIVATE NOTIF ERROR]: {notif_err}")

        await log_audit_event(
            db, action="instructor.deactivated", resource_type="instructor",
            resource_id=instructor_id, actor=admin_user,
            details={"name": inst_name, "email": inst_email, "reason": reason},
            request=request,
        )

        return {"message": "Instructor account deactivated successfully.", "instructor_id": instructor_id}
    except HTTPException:
        raise
    except Exception as e:
        print(f"ERROR deactivating instructor: {e}")
        raise HTTPException(status_code=500, detail="Could not deactivate instructor.")


@router.post("/{instructor_id}/reactivate", summary="Reactivate an instructor account (Admin Only)")
async def reactivate_instructor(
    instructor_id: str,
    request: Request,
    admin_user: dict = Depends(require_admin)
):
    db = get_db()
    try:
        tenant_id = resolve_user_tenant_id(admin_user, request)
        existing = await db.instructors.find_one({"_id": ObjectId(instructor_id)})
        assert_doc_in_tenant(existing, tenant_id, "Instructor")

        now = datetime.now(timezone.utc)

        # Update instructor record
        await db.instructors.update_one(
            {"_id": ObjectId(instructor_id)},
            {"$set": {
                "is_active": True,
                "reactivated_at": now,
                "reactivated_by": admin_user.get("email") or admin_user.get("username", "admin"),
                "previous_deactivation_reason": existing.get("deactivation_reason"),
                "deactivation_reason": None,
                "updated_at": now
            }}
        )

        # Update linked user account
        user_id = existing.get("user_id")
        if user_id:
            await db.users.update_one({"_id": user_id}, {"$set": {"status": "active", "is_active": True, "updated_at": now}})
        elif existing.get("email"):
            await db.users.update_one({"email": existing.get("email"), "role": "instructor"}, {"$set": {"status": "active", "is_active": True, "updated_at": now}})

        # Send official reactivation notification email
        inst_email = existing.get("email")
        inst_name = existing.get("name", "Instructor")
        if inst_email:
            try:
                send_instructor_reactivation_email(inst_name, inst_email)
            except Exception as mail_err:
                print(f"[INSTRUCTOR REACTIVATE EMAIL ERROR]: {mail_err}")

        # In-app notification if user_id exists
        if user_id:
            try:
                await create_notification(
                    db=db,
                    recipient_user_id=user_id,
                    title="Instructor Account Reactivated",
                    message="Your instructor account has been successfully reactivated. Welcome back!",
                    notification_type="system",
                    related_entity_type="instructor",
                    related_entity_id=instructor_id,
                )
            except Exception as notif_err:
                print(f"[INSTRUCTOR REACTIVATE NOTIF ERROR]: {notif_err}")

        await log_audit_event(
            db, action="instructor.reactivated", resource_type="instructor",
            resource_id=instructor_id, actor=admin_user,
            details={"name": inst_name, "email": inst_email},
            request=request,
        )

        return {"message": "Instructor account reactivated successfully.", "instructor_id": instructor_id}
    except HTTPException:
        raise
    except Exception as e:
        print(f"ERROR reactivating instructor: {e}")
        raise HTTPException(status_code=500, detail="Could not reactivate instructor.")


@router.delete("/{instructor_id}", summary="Delete an instructor (Admin Only)")
async def delete_instructor(
    instructor_id: str,
    request: Request,
    admin_user: dict = Depends(require_admin)
):
    db = get_db()
    try:
        tenant_id = resolve_user_tenant_id(admin_user, request)
        existing = await db.instructors.find_one({"_id": ObjectId(instructor_id)})
        assert_doc_in_tenant(existing, tenant_id, "Instructor")

        # Remove linked user account
        user_id = existing.get("user_id")
        if user_id:
            await db.users.delete_one({"_id": user_id})
        elif existing.get("email"):
            await db.users.delete_one({"email": existing.get("email"), "role": "instructor"})

        result = await db.instructors.delete_one({"_id": ObjectId(instructor_id)})
        if result.deleted_count == 0:
            raise HTTPException(status_code=404, detail="Instructor not found")
        await log_audit_event(
            db, action="instructor.deleted", resource_type="instructor",
            resource_id=instructor_id, actor=admin_user,
            details={"name": existing.get("name"), "email": existing.get("email")},
            request=request,
        )
        return {"message": "Instructor deleted."}
    except HTTPException:
        raise
    except Exception as e:
        print(f"ERROR deleting instructor: {e}")
        raise HTTPException(status_code=500, detail="Could not delete instructor.")


@router.post("/{instructor_id}/resend-credentials", summary="Resend login credentials to instructor (Admin Only)")
async def resend_instructor_credentials_api(
    instructor_id: str,
    request: Request,
    admin_user: dict = Depends(require_admin)
):
    db = get_db()
    try:
        tenant_id = resolve_user_tenant_id(admin_user, request)
        existing = await db.instructors.find_one({"_id": ObjectId(instructor_id)})
        assert_doc_in_tenant(existing, tenant_id, "Instructor")

        email = existing.get("email")
        if not email:
            raise HTTPException(status_code=400, detail="Instructor does not have a configured email address.")

        email_clean = email.strip().lower()
        temp_password = generate_secure_temporary_password(10)
        pwd_hash = hash_password(temp_password)

        user_id = existing.get("user_id")
        user = None
        if user_id:
            user = await db.users.find_one({"_id": user_id})
        if not user:
            user = await db.users.find_one({"email": email_clean})

        username = existing.get("username")
        if user:
            username = user.get("username", username or email_clean.split("@")[0])
            await db.users.update_one(
                {"_id": user["_id"]},
                {"$set": {
                    "password_hash": pwd_hash,
                    "first_login": True,
                    "status": "active",
                    "updated_at": datetime.now(timezone.utc)
                }}
            )
        else:
            # Provision user account if missing
            base_user = re.sub(r'[^a-zA-Z0-9]', '', existing.get("name", "instructor").lower()) or email_clean.split("@")[0]
            candidate_username = base_user
            counter = 1
            while await db.users.find_one({"username": candidate_username}):
                candidate_username = f"{base_user}{counter}"
                counter += 1
            username = candidate_username

            res_user = await db.users.insert_one({
                "username": username,
                "email": email_clean,
                "password_hash": pwd_hash,
                "role": "instructor",
                "tenant_id": doc_tenant_id,
                "status": "active",
                "first_login": True,
                "profile_completed": True,
                "created_at": datetime.now(timezone.utc),
                "updated_at": datetime.now(timezone.utc)
            })
            await db.instructors.update_one(
                {"_id": existing["_id"]},
                {"$set": {"user_id": res_user.inserted_id, "username": username}}
            )

        sent = send_instructor_credentials(
            instructor_name=existing.get("name", "Instructor"),
            instructor_email=email_clean,
            username=username or email_clean,
            temp_password=temp_password
        )

        return {
            "message": f"Login credentials successfully sent to {email_clean}.",
            "email_sent": bool(sent),
            "email": email_clean
        }
    except HTTPException:
        raise
    except Exception as e:
        print(f"ERROR resending instructor credentials: {e}")
        raise HTTPException(status_code=500, detail="Could not resend credentials.")



# ========================================================
# FACULTY APPLICATION & ONBOARDING PIPELINE
# ========================================================

@router.post("/apply", summary="Submit a new faculty teaching application (Public)")
async def submit_faculty_application(request: Request):
    db = get_db()
    if db is None:
        raise HTTPException(status_code=503, detail="Database service temporarily unavailable.")

    content_type = request.headers.get("content-type", "")
    cv_url = None

    if "multipart/form-data" in content_type:
        form = await request.form()
        bot_val = form.get("bot_field", "")
        if bot_val and str(bot_val).strip():
            return {"message": "Application submitted successfully!", "application_id": "verified"}

        first_name = str(form.get("first_name", "")).strip()
        last_name = str(form.get("last_name", "")).strip()
        email = str(form.get("email", "")).strip()
        phone = str(form.get("phone", "")).strip()
        specialization = str(form.get("specialization", "Classical Arabic & Syntax")).strip()
        qualification = str(form.get("qualification", "Alimiyyah / Ijazah in Arabic")).strip()
        experience_years = str(form.get("experience_years", "3+ Years")).strip()
        about = str(form.get("about", "")).strip()
        preferred_schedule = str(form.get("preferred_schedule", "Flexible")).strip()

        cv_file = form.get("cv_file")
        if not cv_file or not getattr(cv_file, "filename", None):
            raise HTTPException(
                status_code=400,
                detail="Please upload your CV / Resume or qualification document (PDF or Word)."
            )

        try:
            cv_url = await upload_media_file(cv_file, folder="faculty_resumes", prefix="faculty_cv")
        except ValueError as val_err:
            raise HTTPException(status_code=400, detail=str(val_err))
        except Exception as up_err:
            print(f"[FACULTY CV UPLOAD ERROR]: {up_err}")
            raise HTTPException(status_code=500, detail="Failed to upload CV document. Please try again.")

    else:
        body = await request.json()
        data = FacultyApplicationCreate(**body)
        if data.bot_field and data.bot_field.strip():
            return {"message": "Application submitted successfully!", "application_id": "verified"}

        first_name = data.first_name
        last_name = data.last_name
        email = data.email
        phone = data.phone
        specialization = data.specialization or "Classical Arabic & Syntax"
        qualification = data.qualification or "Alimiyyah / Ijazah in Arabic"
        experience_years = str(data.experience_years) or "3+ Years"
        about = data.about or ""
        preferred_schedule = data.preferred_schedule or "Flexible"
        cv_url = data.cv_url
        if not cv_url:
            raise HTTPException(
                status_code=400,
                detail="Please upload your CV / Resume or qualification document."
            )

    # Character & Content Sanitization
    if contains_emoji(first_name) or contains_emoji(last_name) or contains_emoji(phone):
        raise HTTPException(
            status_code=400,
            detail="Emojis and unsupported symbols are not allowed in name or contact fields."
        )

    clean_first_name = sanitize_text(first_name)
    clean_last_name = sanitize_text(last_name)
    clean_phone = sanitize_text(phone)
    clean_email = str(email).strip().lower()
    clean_specialization = sanitize_text(specialization or "Classical Arabic & Syntax")
    clean_qualification = sanitize_text(qualification or "Alimiyyah / Ijazah in Arabic")
    clean_experience = sanitize_text(experience_years or "3+ Years")
    clean_about = sanitize_text(about or "")
    clean_schedule = sanitize_text(preferred_schedule or "Flexible")

    if len(clean_first_name) < 2 or len(clean_last_name) < 2:
        raise HTTPException(status_code=400, detail="First name and Last name must each be at least 2 characters.")
    if clean_phone and len(clean_phone) < 7:
        raise HTTPException(status_code=400, detail="Please enter a valid contact phone number (at least 7 digits).")
    if not clean_phone:
        clean_phone = "Not provided"

    full_name = f"{clean_first_name} {clean_last_name}".strip()
    tenant_id = resolve_public_tenant_id(request)

    # 3. If an active pending application exists, update it with newly submitted details & CV
    existing_pending = await db.faculty_applications.find_one(
        tenant_scope_query(tenant_id, {"email": clean_email, "status": "Pending"})
    )
    if existing_pending:
        update_data = {
            "first_name": clean_first_name,
            "last_name": clean_last_name,
            "name": full_name,
            "phone": clean_phone,
            "specialization": clean_specialization,
            "qualification": clean_qualification,
            "experience_years": clean_experience,
            "about": clean_about,
            "preferred_schedule": clean_schedule,
            "updated_at": datetime.now(timezone.utc)
        }
        if cv_url:
            update_data["cv_url"] = cv_url
        await db.faculty_applications.update_one(
            {"_id": existing_pending["_id"]},
            {"$set": update_data}
        )
        app_id = str(existing_pending["_id"])
        is_update = True
    else:
        doc = {
            "tenant_id": tenant_id,
            "first_name": clean_first_name,
            "last_name": clean_last_name,
            "name": full_name,
            "email": clean_email,
            "phone": clean_phone,
            "specialization": clean_specialization,
            "qualification": clean_qualification,
            "experience_years": clean_experience,
            "about": clean_about,
            "preferred_schedule": clean_schedule,
            "cv_url": cv_url,
            "status": "Pending",
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc)
        }
        try:
            res = await db.faculty_applications.insert_one(doc)
            app_id = str(res.inserted_id)
            is_update = False
        except Exception as e:
            print(f"[FACULTY APPLICATION ERROR] DB Insert failed: {e}")
            raise HTTPException(status_code=503, detail="Could not submit application at this time.")

    # 4 & 5. Concurrent Applicant Acknowledgment + Super Admin Alert
    try:
        await dispatch_emails_concurrently(
            (send_instructor_application_ack, (full_name, clean_email, app_id, clean_specialization), {}),
            (send_instructor_application_alert, (full_name, clean_email, clean_phone, app_id, clean_specialization), {}),
        )
    except Exception as mail_err:
        print(f"[FACULTY APPLICATION EMAIL ERROR]: {mail_err}")

    # 6. In-App Notification for Super Admin of this tenant
    try:
        admin_cursor = db.users.find(tenant_scope_query(tenant_id, {"role": "admin"}))
        async for admin in admin_cursor:
            await create_notification(
                db=db,
                recipient_user_id=admin["_id"],
                title="New Faculty Application",
                message=f"{full_name} ({clean_email}) applied for {clean_specialization} faculty position.",
                notification_type="system",
                related_entity_type="faculty_application",
                related_entity_id=app_id
            )
    except Exception as notif_err:
        print(f"[FACULTY NOTIFICATION ERROR]: {notif_err}")

    return {
        "message": "Thank you for your registration. You will be contacted shortly.",
        "application_id": app_id
    }


@router.get("/applications", summary="Get all faculty applications (Admin Only)")
async def get_all_faculty_applications(
    request: Request,
    limit: int = Query(default=300, ge=1, le=2000),
    skip: int = Query(default=0, ge=0),
    admin_user: dict = Depends(require_admin),
):
    db = get_db()
    if db is None:
        return []
    try:
        tenant_id = resolve_user_tenant_id(admin_user, request)
        apps = []
        async for doc in db.faculty_applications.find(tenant_scope_query(tenant_id)).sort("created_at", -1).skip(skip).limit(limit):
            doc["id"] = str(doc["_id"])
            doc["_id"] = str(doc["_id"])
            apps.append(doc)
        return apps
    except Exception as e:
        print(f"[FACULTY APPLICATIONS FETCH ERROR]: {e}")
        return []


@router.patch("/applications/{app_id}/approve", summary="Approve faculty application and create instructor profile (Admin Only)")
async def approve_faculty_application(app_id: str, request: Request, admin_user: dict = Depends(require_admin)):
    db = get_db()
    if db is None:
        raise HTTPException(status_code=503, detail="Database unavailable.")

    try:
        tenant_id = resolve_user_tenant_id(admin_user, request)
        app_doc = await db.faculty_applications.find_one({"_id": ObjectId(app_id)})
        assert_doc_in_tenant(app_doc, tenant_id, "Faculty application")
        doc_tenant_id = app_doc.get("tenant_id") or tenant_id

        if app_doc.get("status") == "Approved":
            return {"message": "Application is already approved.", "already_approved": True}

        applicant_name = app_doc.get("name") or f"{app_doc.get('first_name', '')} {app_doc.get('last_name', '')}".strip() or "Instructor"
        clean_first_name = app_doc.get("first_name", "Instructor")
        clean_last_name = app_doc.get("last_name", "")
        applicant_email = str(app_doc.get("email", "")).strip().lower()
        specialization = app_doc.get("specialization") or "Classical Arabic & Syntax"
        qualification = app_doc.get("qualification") or "Alimiyyah / Ijazah in Arabic"
        experience_years = app_doc.get("experience_years") or "3+ Years"
        about_text = app_doc.get("about") or f"Certified Instructor in {specialization} with {experience_years} experience."

        # 1. Generate secure credentials
        temp_password = generate_secure_temporary_password(10)
        password_hash = hash_password(temp_password)

        # 2. Determine unique username
        email_prefix = applicant_email.split("@")[0] if "@" in applicant_email else clean_first_name.lower()
        base_username = re.sub(r'[^a-zA-Z0-9_]', '', f"inst_{email_prefix.lower()}")[:20]
        username = base_username

        counter = 1
        while await db.users.find_one({"username": username}):
            username = f"{base_username}_{counter}"
            counter += 1

        # 3. Create or Update user in `users`
        existing_user = await db.users.find_one({"email": applicant_email})
        if existing_user:
            user_id = existing_user["_id"]
            await db.users.update_one(
                {"_id": user_id},
                {"$set": {
                    "role": "instructor",
                    "status": "active",
                    "username": username,
                    "password_hash": password_hash,
                    "updated_at": datetime.now(timezone.utc)
                }}
            )
        else:
            res_user = await db.users.insert_one({
                "username": username,
                "email": applicant_email,
                "password_hash": password_hash,
                "role": "instructor",
                "tenant_id": doc_tenant_id,
                "status": "active",
                "first_login": True,
                "profile_completed": True,
                "created_at": datetime.now(timezone.utc),
                "updated_at": datetime.now(timezone.utc)
            })
            user_id = res_user.inserted_id

        # 4. Create or Update instructor in `instructors`
        name_quoted = quote_plus(applicant_name)
        avatar_url = f"https://ui-avatars.com/api/?name={name_quoted}&background=690e1f&color=f1a32a&size=150&font-size=0.33&bold=true"

        existing_instructor = await db.instructors.find_one({
            "$or": [
                {"email": applicant_email},
                {"user_id": user_id}
            ]
        })

        if existing_instructor:
            inst_id = existing_instructor["_id"]
            await db.instructors.update_one(
                {"_id": inst_id},
                {"$set": {
                    "name": applicant_name,
                    "first_name": clean_first_name,
                    "last_name": clean_last_name,
                    "specialty": specialization,
                    "specialization": specialization,
                    "qualification": qualification,
                    "experience_years": experience_years,
                    "about": about_text,
                    "bio": about_text,
                    "is_active": True,
                    "user_id": user_id,
                    "username": username,
                    "updated_at": datetime.now(timezone.utc)
                }}
            )
        else:
            res_inst = await db.instructors.insert_one({
                "tenant_id": doc_tenant_id,
                "name": applicant_name,
                "first_name": clean_first_name,
                "last_name": clean_last_name,
                "email": applicant_email,
                "phone": app_doc.get("phone", ""),
                "specialty": specialization,
                "specialization": specialization,
                "qualification": qualification,
                "experience_years": experience_years,
                "about": about_text,
                "bio": about_text,
                "preferred_schedule": app_doc.get("preferred_schedule", "Flexible"),
                "avatar": avatar_url,
                "avatar_url": avatar_url,
                "user_id": user_id,
                "username": username,
                "is_active": True,
                "application_id": app_id,
                "approved_by": admin_user.get("username", "admin"),
                "approved_at": datetime.now(timezone.utc),
                "created_at": datetime.now(timezone.utc),
                "updated_at": datetime.now(timezone.utc)
            })
            inst_id = res_inst.inserted_id

        # 5. Update Application Status
        await db.faculty_applications.update_one(
            {"_id": ObjectId(app_id)},
            {"$set": {
                "status": "Approved",
                "approved_by": admin_user.get("username", "admin"),
                "approved_at": datetime.now(timezone.utc),
                "instructor_id": str(inst_id),
                "user_id": str(user_id),
                "username": username
            }}
        )

        # 6. Deliver Instructor Credentials via Email
        credentials_sent = False
        try:
            credentials_sent = send_instructor_credentials(
                instructor_name=applicant_name,
                instructor_email=applicant_email,
                username=username,
                temp_password=temp_password
            )
        except Exception as mail_err:
            print(f"[FACULTY APPROVAL EMAIL ERROR]: {mail_err}")

        # 7. In-App Notification for newly approved instructor
        try:
            await create_notification(
                db=db,
                recipient_user_id=user_id,
                title="Welcome to Emam Certified Faculty!",
                message=f"Your faculty appointment has been approved. You are now officially listed on the Emam public faculty directory.",
                notification_type="system",
                related_entity_type="instructor",
                related_entity_id=str(inst_id)
            )
        except Exception as notif_err:
            print(f"[FACULTY APPROVAL NOTIF ERROR]: {notif_err}")

        await log_audit_event(
            db, action="faculty_application.approved", resource_type="faculty_application",
            resource_id=app_id, actor=admin_user,
            details={"applicant_name": applicant_name, "applicant_email": applicant_email, "instructor_id": str(inst_id)},
            request=request,
        )

        return {
            "message": f"Faculty application approved. Instructor profile created for {applicant_name} and login credentials sent.",
            "instructor_id": str(inst_id),
            "username": username,
            "credentials_sent": bool(credentials_sent)
        }

    except HTTPException:
        raise
    except Exception as e:
        print(f"[FACULTY APPROVAL ERROR]: {e}")
        raise HTTPException(status_code=500, detail="Could not approve faculty application.")


@router.patch("/applications/{app_id}/cancel", summary="Cancel/reject faculty application (Admin Only)")
async def cancel_faculty_application(
    app_id: str,
    request: Request,
    data: Optional[FacultyApplicationCancelRequest] = None,
    admin_user: dict = Depends(require_admin)
):
    db = get_db()
    if db is None:
        raise HTTPException(status_code=503, detail="Database unavailable.")

    try:
        tenant_id = resolve_user_tenant_id(admin_user, request)
        app_doc = await db.faculty_applications.find_one({"_id": ObjectId(app_id)})
        assert_doc_in_tenant(app_doc, tenant_id, "Faculty application")
        doc_tenant_id = app_doc.get("tenant_id") or tenant_id

        reason = (data.reason.strip() if data and data.reason and data.reason.strip() else "Academic prerequisites or current faculty intake quota fulfilled")
        admin_name = admin_user.get("username", "admin")

        await db.faculty_applications.update_one(
            {"_id": ObjectId(app_id)},
            {"$set": {
                "status": "Canceled",
                "cancellation_reason": reason,
                "canceled_by": admin_name,
                "canceled_at": datetime.now(timezone.utc)
            }}
        )

        applicant_name = app_doc.get("name") or f"{app_doc.get('first_name', '')} {app_doc.get('last_name', '')}".strip() or "Applicant"
        applicant_email = app_doc.get("email")

        if applicant_email:
            try:
                send_instructor_cancellation_email(
                    instructor_name=applicant_name,
                    instructor_email=applicant_email,
                    form_id=app_id,
                    reason=reason
                )
            except Exception as mail_err:
                print(f"[FACULTY CANCEL EMAIL ERROR]: {mail_err}")

        await log_audit_event(
            db, action="faculty_application.canceled", resource_type="faculty_application",
            resource_id=app_id, actor=admin_user,
            details={"applicant_name": applicant_name, "applicant_email": applicant_email, "reason": reason},
            request=request,
        )

        return {
            "message": f"Faculty application for {applicant_name} has been canceled and notification email sent.",
            "status": "Canceled"
        }

    except HTTPException:
        raise
    except Exception as e:
        print(f"[FACULTY CANCEL ERROR]: {e}")
        raise HTTPException(status_code=500, detail="Could not cancel faculty application.")
