import asyncio
from bson import ObjectId
from app.services.class_progress_service import (
    DEFAULT_TOTAL_CLASSES,
    build_module_lookup,
    compute_class_progress,
    compute_enrollment_class_progress,
    resolve_slot_course_info,
    resolve_total_classes,
    session_matches_instructor,
    session_matches_slot,
)


def test_resolve_total_classes_and_progress_math():
    assert resolve_total_classes() == DEFAULT_TOTAL_CLASSES
    assert resolve_total_classes(module_doc={"total_classes": 36}) == 36
    assert resolve_total_classes(module_doc={"total_classes": 36}, slot_doc={"total_classes": 16}) == 16
    assert resolve_total_classes(module_doc={"total_classes": 0}) == DEFAULT_TOTAL_CLASSES

    prog = compute_class_progress(completed=6, total_planned=24)
    assert prog == {
        "total_classes": 24,
        "completed_classes": 6,
        "remaining_classes": 18,
        "progress_percent": 25.0,
    }

    over_prog = compute_class_progress(completed=30, total_planned=24)
    assert over_prog["remaining_classes"] == 0
    assert over_prog["progress_percent"] == 100.0


def test_slot_course_and_session_matchers():
    mod_id = ObjectId()
    slot_id = ObjectId()
    modules = [{"_id": mod_id, "name": "A1 Arabic", "total_classes": 32}]
    by_id, by_name = build_module_lookup(modules)

    slot_doc = {"_id": slot_id, "days": "Mon & Wed", "time": "08:00 PM"}
    enrollments = [{"slot_id": slot_id, "module_id": mod_id}]
    course_name, total_classes = resolve_slot_course_info(slot_doc, enrollments, by_id, by_name)
    assert course_name == "A1 Arabic"
    assert total_classes == 32

    sess = {
        "slot_id": str(slot_id),
        "slot_title": "Mon & Wed 08:00 PM",
        "instructor_id": "inst_1",
        "started_by_user_id": "user_9",
        "instructor_name": "Ustadha Amina",
        "status": "Conducted",
    }
    assert session_matches_slot(sess, str(slot_id)) is True
    assert session_matches_instructor(sess, ["user_9"], "") is True
    assert session_matches_instructor(sess, [], "Ustadha Amina") is True


def test_compute_enrollment_class_progress_uses_sessions_then_attendance_fallback():
    student_oid = ObjectId()
    slot_id = str(ObjectId())

    class FakeCollection:
        def __init__(self, count_val=0, distinct_dates=None):
            self.count_val = count_val
            self.distinct_dates = distinct_dates or []

        async def count_documents(self, _query):
            return self.count_val

        async def distinct(self, _field, _query):
            return self.distinct_dates

    class FakeDB:
        def __init__(self, sessions_count, attendance_dates):
            self.class_sessions = FakeCollection(count_val=sessions_count)
            self.attendance = FakeCollection(distinct_dates=attendance_dates)

    # 1. Uses conducted class sessions when recorded
    res_sessions = asyncio.run(
        compute_enrollment_class_progress(
            FakeDB(sessions_count=5, attendance_dates=["2026-10-01", "2026-10-03"]),
            student_oid,
            module_doc={"total_classes": 20},
            slot_id=slot_id,
        )
    )
    assert res_sessions == {
        "total_classes": 20,
        "completed_classes": 5,
        "remaining_classes": 15,
        "progress_percent": 25.0,
    }

    # 2. Falls back to distinct attendance dates if class_sessions is empty
    res_fallback = asyncio.run(
        compute_enrollment_class_progress(
            FakeDB(sessions_count=0, attendance_dates=["2026-10-01", "2026-10-03", "2026-10-05"]),
            student_oid,
            module_doc={"total_classes": 12},
            slot_id=slot_id,
        )
    )
    assert res_fallback == {
        "total_classes": 12,
        "completed_classes": 3,
        "remaining_classes": 9,
        "progress_percent": 25.0,
    }
