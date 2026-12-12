from typing import Any, Dict, List, Optional, Tuple
from bson import ObjectId

DEFAULT_TOTAL_CLASSES = 24
CONDUCTED_SESSION_STATUSES = ("Conducted", "On-Time", "Late")


def resolve_total_classes(
    module_doc: Optional[Dict[str, Any]] = None,
    slot_doc: Optional[Dict[str, Any]] = None,
    fallback: int = DEFAULT_TOTAL_CLASSES,
) -> int:
    """Resolves planned class count from a slot or module, defaulting to 24."""
    for source in (slot_doc, module_doc):
        if not source:
            continue
        raw = source.get("total_classes") or source.get("planned_classes")
        if raw is not None:
            try:
                val = int(raw)
                if val >= 1:
                    return val
            except (TypeError, ValueError):
                pass
    return max(1, int(fallback or DEFAULT_TOTAL_CLASSES))


def is_session_conducted(sess: Dict[str, Any]) -> bool:
    """Returns True when a class session counts toward completed course lectures."""
    return sess.get("status") in CONDUCTED_SESSION_STATUSES


def compute_class_progress(completed: int, total_planned: int = DEFAULT_TOTAL_CLASSES) -> Dict[str, Any]:
    """Computes unified completed, remaining, total, and percentage class progress."""
    total = max(1, int(total_planned or DEFAULT_TOTAL_CLASSES))
    done = max(0, int(completed or 0))
    remaining = max(0, total - done)
    progress_percent = round(min(100.0, (done / total) * 100.0), 1)
    return {
        "total_classes": total,
        "completed_classes": done,
        "remaining_classes": remaining,
        "progress_percent": progress_percent,
    }


def session_matches_slot(sess: Dict[str, Any], slot_id: str, slot_title: str = "") -> bool:
    """Matches a session document against a slot ID or formatted slot title."""
    sess_slot_id = str(sess.get("slot_id") or "")
    if slot_id and sess_slot_id == str(slot_id):
        return True
    if slot_title and sess.get("slot_title") == slot_title:
        return True
    return False


def session_matches_instructor(
    sess: Dict[str, Any],
    inst_ids: List[str],
    inst_name: str = "",
) -> bool:
    """Matches a session to an instructor across record ID, user ID, or display name."""
    candidate_ids = {str(x) for x in inst_ids if x}
    if str(sess.get("instructor_id") or "") in candidate_ids:
        return True
    if str(sess.get("started_by_user_id") or "") in candidate_ids:
        return True
    if inst_name and sess.get("instructor_name") == inst_name:
        return True
    return False


def build_module_lookup(modules: List[Dict[str, Any]]) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]]]:
    """Indexes module documents by string ID and lowercased name/title."""
    by_id: Dict[str, Dict[str, Any]] = {}
    by_name: Dict[str, Dict[str, Any]] = {}
    for mod in modules:
        mod_id = str(mod.get("_id") or mod.get("id") or "")
        if mod_id:
            by_id[mod_id] = mod
        for key in (mod.get("name"), mod.get("title")):
            if key:
                by_name[str(key).strip().lower()] = mod
    return by_id, by_name


def resolve_slot_course_info(
    slot_doc: Optional[Dict[str, Any]],
    enrollments: List[Dict[str, Any]],
    modules_by_id: Dict[str, Dict[str, Any]],
    modules_by_name: Dict[str, Dict[str, Any]],
) -> Tuple[str, int]:
    """Resolves display course name and total_classes for a slot via module/enrollments."""
    matched_module: Optional[Dict[str, Any]] = None
    slot_id_str = str(slot_doc["_id"]) if slot_doc and slot_doc.get("_id") else ""

    if slot_doc:
        if slot_doc.get("module_id") and str(slot_doc["module_id"]) in modules_by_id:
            matched_module = modules_by_id[str(slot_doc["module_id"])]
        else:
            raw_name = (slot_doc.get("course_name") or slot_doc.get("module_name") or "").strip().lower()
            if raw_name and raw_name in modules_by_name:
                matched_module = modules_by_name[raw_name]

    if not matched_module and slot_id_str:
        for enr in enrollments:
            if str(enr.get("slot_id") or "") == slot_id_str and enr.get("module_id"):
                mid = str(enr["module_id"])
                if mid in modules_by_id:
                    matched_module = modules_by_id[mid]
                    break

    if not matched_module and len(modules_by_id) == 1:
        matched_module = next(iter(modules_by_id.values()))

    course_name = (
        (slot_doc.get("course_name") or slot_doc.get("module_name") if slot_doc else None)
        or (matched_module.get("name") or matched_module.get("title") if matched_module else None)
        or "Arabic Program"
    )
    total_classes = resolve_total_classes(matched_module, slot_doc)
    return course_name, total_classes


async def count_student_distinct_attendance_dates(db, student_oid: ObjectId) -> int:
    """Fallback counter of unique session dates recorded in attendance for a student."""
    if db is None:
        return 0
    distinct_dates = await db.attendance.distinct("date", {"student_id": student_oid})
    return len([d for d in distinct_dates if d])


async def get_slot_conducted_sessions_count(db, slot_id: Optional[str], slot_title: str = "") -> int:
    """Counts conducted class sessions recorded for a specific slot or slot title."""
    if db is None or (not slot_id and not slot_title):
        return 0
    slot_clauses = []
    if slot_id:
        slot_clauses.append({"slot_id": str(slot_id)})
        if ObjectId.is_valid(str(slot_id)):
            slot_clauses.append({"slot_id": ObjectId(str(slot_id))})
    if slot_title:
        slot_clauses.append({"slot_title": slot_title})

    return await db.class_sessions.count_documents({
        "$or": slot_clauses,
        "status": {"$in": list(CONDUCTED_SESSION_STATUSES)},
    })


async def compute_enrollment_class_progress(
    db,
    student_oid: ObjectId,
    module_doc: Optional[Dict[str, Any]] = None,
    slot_id: Optional[str] = None,
    slot_title: str = "",
) -> Dict[str, Any]:
    """Computes class completion progress for one course enrollment with attendance fallback."""
    total_classes = resolve_total_classes(module_doc=module_doc)
    conducted = await get_slot_conducted_sessions_count(db, slot_id, slot_title)
    if conducted == 0:
        conducted = await count_student_distinct_attendance_dates(db, student_oid)
    return compute_class_progress(conducted, total_classes)

