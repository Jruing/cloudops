"""认证与 RBAC 测试。"""


def test_login_success(client):
    resp = client.post("/api/auth/login", json={"username": "admin", "password": "admin123"})
    assert resp.status_code == 200
    assert resp.json()["data"]["access_token"]


def test_login_wrong_password(client):
    resp = client.post("/api/auth/login", json={"username": "admin", "password": "wrong"})
    assert resp.status_code == 401


def test_me_returns_permissions(client, auth_headers):
    resp = client.get("/api/auth/me", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["user"]["username"] == "admin"
    assert "server:create" in data["permissions"]
    assert "webshell:connect" in data["permissions"]


def test_me_requires_token(client):
    resp = client.get("/api/auth/me")
    assert resp.status_code == 401

def test_ops_role_has_limited_permissions(client, ops_user):
    me = client.get("/api/auth/me", headers=ops_user).json()["data"]
    assert "webshell:connect" in me["permissions"]
    # ops 无用户管理权限
    resp = client.get("/api/users", headers=ops_user)
    assert resp.status_code == 403
