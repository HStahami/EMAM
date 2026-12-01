from types import SimpleNamespace
from unittest.mock import patch
from bson import ObjectId
import pytest
from fastapi import HTTPException
from app.core.security import create_access_token
from app.core.tenant import (
    DEFAULT_TENANT_ID,
    assert_doc_in_tenant,
    is_valid_tenant_slug,
    resolve_public_tenant_id,
    resolve_user_tenant_id,
    sanitize_tenant_slug,
    tenant_scope_query,
)


def test_tenant_slug_validation_and_sanitization():
    assert is_valid_tenant_slug("al-noor") is True
    assert is_valid_tenant_slug("darul_ulum_01") is True
    assert is_valid_tenant_slug("x") is False
    assert is_valid_tenant_slug("bad slug!") is False
    assert sanitize_tenant_slug("AL-NOOR") == "al-noor"
    assert sanitize_tenant_slug("invalid slug!") == DEFAULT_TENANT_ID
    assert sanitize_tenant_slug(None) == DEFAULT_TENANT_ID


def test_public_tenant_resolution_header_and_query():
    req_header = SimpleNamespace(headers={"x-tenant-id": "al-noor"}, query_params={"tenant": "other"})
    assert resolve_public_tenant_id(req_header) == "al-noor"

    req_query = SimpleNamespace(headers={}, query_params={"tenant": "madinah-academy"})
    assert resolve_public_tenant_id(req_query) == "madinah-academy"

    req_empty = SimpleNamespace(headers={}, query_params={})
    assert resolve_public_tenant_id(req_empty) == DEFAULT_TENANT_ID


def test_non_root_admin_cannot_spoof_x_tenant_id():
    spoof_req = SimpleNamespace(headers={"x-tenant-id": "emam"}, query_params={})
    tenant_admin = {
        "role": "admin",
        "tenant_id": "al-noor",
        "is_system_admin": False,
        "username": "admin_alnoor",
    }
    assert resolve_user_tenant_id(tenant_admin, spoof_req) == "al-noor"

    student_user = {"role": "student", "tenant_id": "al-noor"}
    assert resolve_user_tenant_id(student_user, spoof_req) == "al-noor"


def test_root_system_admin_can_switch_workspace_via_header():
    switch_req = SimpleNamespace(headers={"x-tenant-id": "al-noor"}, query_params={})
    root_admin = {
        "role": "admin",
        "tenant_id": "emam",
        "is_system_admin": True,
        "username": "admin",
    }
    assert resolve_user_tenant_id(root_admin, switch_req) == "al-noor"


def test_tenant_scope_query_preserves_existing_or_clauses():
    root_q = tenant_scope_query("emam", {"$or": [{"instructor": "Ali"}, {"instructor_id": "1"}]})
    assert "$and" in root_q
    assert "$or" in root_q

    isolated_q = tenant_scope_query("al-noor", {"status": "Active"})
    assert isolated_q == {"status": "Active", "tenant_id": "al-noor"}


def test_assert_doc_in_tenant_blocks_cross_tenant_idor():
    doc = {"_id": ObjectId(), "tenant_id": "al-noor"}
    assert_doc_in_tenant(doc, "al-noor", "Student")

    with pytest.raises(HTTPException) as exc_info:
        assert_doc_in_tenant(doc, "darul-ulum", "Student")
    assert exc_info.value.status_code == 404


def test_tenants_current_fallback_and_non_root_forbidden(client):
    with patch("app.routers.tenants.get_db", return_value=None):
        resp = client.get("/api/tenants/current")
        assert resp.status_code == 200
        assert resp.json()["slug"] == "emam"

    fake_uid = ObjectId()

    class FakeUsersCol:
        async def find_one(self, _query):
            return {
                "_id": fake_uid,
                "username": "admin_alnoor",
                "email": "admin@alnoor.edu",
                "role": "admin",
                "tenant_id": "al-noor",
                "is_system_admin": False,
                "status": "active",
                "is_active": True,
            }

    class FakeTenantsCol:
        async def find_one(self, _query):
            return {"slug": "al-noor", "status": "active"}

    fake_db = SimpleNamespace(users=FakeUsersCol(), tenants=FakeTenantsCol())
    token = create_access_token({"sub": str(fake_uid), "role": "admin", "tenant_id": "al-noor"})

    with patch("app.core.dependencies.get_db", return_value=fake_db):
        forbidden = client.get("/api/tenants/", headers={"Authorization": f"Bearer {token}"})
        assert forbidden.status_code == 403
