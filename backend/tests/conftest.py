import sys
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.auth import ensure_demo_admin_user
from backend.app.config import get_settings
from backend.app.database import ensure_indexes, get_sync_db, set_db_name_override
from backend.app.main import app


@pytest.fixture(scope="session", autouse=True)
def use_test_database():
    set_db_name_override("college_timetable_test")
    db = get_sync_db()
    ensure_indexes(db)
    yield
    get_sync_db().client.drop_database("college_timetable_test")
    set_db_name_override(None)


@pytest.fixture()
def clean_db():
    db = get_sync_db()
    for name in db.list_collection_names():
        db[name].delete_many({})
    ensure_indexes(db)
    ensure_demo_admin_user()
    return db


@pytest.fixture()
def client(clean_db):
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def auth_headers(client):
    settings = get_settings()
    res = client.post(
        "/api/auth/login",
        json={"email": settings.DEMO_ADMIN_EMAIL, "password": settings.DEMO_ADMIN_PASSWORD},
    )
    assert res.status_code == 200
    token = res.data["access_token"] if hasattr(res, "data") else res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
