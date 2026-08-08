"""API 测试基类：内存 SQLite + TestClient。"""
import os

os.environ["DATABASE_URL"] = "sqlite:///./test.db"
os.environ["SECRET_KEY"] = "test-secret-key"

import pytest
from fastapi.testclient import TestClient

from app.db.session import Base, engine
from app.db.init_db import init_db, seed_data
from app.db.session import SessionLocal

from app.main import app


@pytest.fixture(scope="session", autouse=True)
def setup_db():
    import app.models  # noqa: F401

    Base.metadata.drop_all(bind=engine)
    init_db()
    db = SessionLocal()
    try:
        seed_data(db)
    finally:
        db.close()
    yield


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def admin_token(client):
    resp = client.post("/api/auth/login", json={"username": "admin", "password": "admin123"})
    assert resp.status_code == 200
    return resp.json()["data"]["access_token"]


@pytest.fixture()
def auth_headers(admin_token):
    return {"Authorization": f"Bearer {admin_token}"}


@pytest.fixture()
def ops_user(client, admin_token):
    """确保存在一个 ops 角色的普通用户，返回其登录 headers。"""
    headers = {"Authorization": f"Bearer {admin_token}"}
    # 已存在则跳过创建（测试间复用，避免用户名冲突）
    existing = client.get("/api/users", headers=headers).json()["data"]
    if not any(u["username"] == "opsuser" for u in existing):
        resp = client.post(
            "/api/users",
            json={"username": "opsuser", "password": "pass123", "role_ids": [2]},
            headers=headers,
        )
        assert resp.status_code == 200, resp.text
    login = client.post("/api/auth/login", json={"username": "opsuser", "password": "pass123"})
    assert login.status_code == 200, login.text
    return {"Authorization": f"Bearer {login.json()['data']['access_token']}"}
