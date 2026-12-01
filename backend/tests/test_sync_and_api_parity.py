import os
import sys
from pathlib import Path


def test_api_app_is_synced_with_backend_app():
    """Ensures Vercel serverless `api/app` never drifts out of sync with `backend/app`."""
    repo_root = Path(__file__).resolve().parents[2]
    backend_app = repo_root / "backend" / "app"
    api_app = repo_root / "api" / "app"

    assert backend_app.is_dir()
    assert api_app.is_dir()

    backend_py = {
        p.relative_to(backend_app).as_posix(): p.read_bytes()
        for p in backend_app.rglob("*.py")
        if "__pycache__" not in p.parts
    }
    api_py = {
        p.relative_to(api_app).as_posix(): p.read_bytes()
        for p in api_app.rglob("*.py")
        if "__pycache__" not in p.parts
    }

    assert set(backend_py.keys()) == set(api_py.keys()), "File mismatch between backend/app and api/app. Run scripts/sync_backend.py."
    drifted = [rel for rel, data in backend_py.items() if api_py[rel] != data]
    assert not drifted, f"Out-of-sync Python files between backend/app and api/app: {drifted}"


def test_vercel_api_entrypoint_and_routes():
    repo_root = Path(__file__).resolve().parents[2]
    api_dir = str(repo_root / "api")
    if api_dir not in sys.path:
        sys.path.insert(0, api_dir)
    import index  # noqa: E402

    route_paths = set(index.app.openapi()["paths"].keys())
    expected_paths = {
        "/api/health",
        "/api/auth/login",
        "/api/admissions/",
        "/api/instructors/",
        "/api/students/",
        "/api/tenants/current",
        "/api/audit-logs/",
        "/api/emails/logs",
    }
    missing = expected_paths - route_paths
    assert not missing, f"Missing expected API routes: {missing}"
    assert os.path.exists(repo_root / "vercel.json")
