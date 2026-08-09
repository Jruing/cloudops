"""角色级 SSH 账号授权测试：绑定 API、授权判定、账号列表过滤、级联清理。"""
import pytest
from fastapi import WebSocketDisconnect


def _create_server(client, auth_headers, name, ip, ssh_username="root"):
    resp = client.post(
        "/api/servers",
        json={"name": name, "ip": ip, "ssh_username": ssh_username, "ssh_password": "s3cret"},
        headers=auth_headers,
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]["id"]


def _create_cred(client, auth_headers, server_id, username, is_default=False):
    resp = client.post(
        f"/api/servers/{server_id}/credentials",
        json={"username": username, "password": "pw123", "is_default": is_default},
        headers=auth_headers,
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]["id"]


def _bind_creds(client, auth_headers, role_id, bindings):
    resp = client.put(
        f"/api/roles/{role_id}/credentials",
        json={"bindings": bindings},
        headers=auth_headers,
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]


def test_admin_has_bind_credential_permission(client, auth_headers):
    me = client.get("/api/auth/me", headers=auth_headers).json()["data"]
    assert "role:bind-credential" in me["permissions"]


def test_bind_credentials_create_rebuild_and_clear(client, auth_headers):
    server_id = _create_server(client, auth_headers, "rbac-server", "10.1.0.10")
    cred_a = _create_cred(client, auth_headers, server_id, "deploy")
    cred_b = _create_cred(client, auth_headers, server_id, "app")

    # 创建绑定
    role = _bind_creds(client, auth_headers, 2, [{"server_id": server_id, "credential_ids": [cred_a, cred_b]}])
    assert {"server_id": server_id, "credential_id": cred_a} in role["credential_bindings"]
    assert {"server_id": server_id, "credential_id": cred_b} in role["credential_bindings"]

    # 重建式：只保留 cred_a（cred_b 应被移除）
    role = _bind_creds(client, auth_headers, 2, [{"server_id": server_id, "credential_ids": [cred_a]}])
    assert role["credential_bindings"] == [{"server_id": server_id, "credential_id": cred_a}]

    # 清空
    role = _bind_creds(client, auth_headers, 2, [])
    assert role["credential_bindings"] == []


def test_bind_credentials_invalid_input(client, auth_headers):
    server_id = _create_server(client, auth_headers, "rbac-invalid", "10.1.0.11")
    cred = _create_cred(client, auth_headers, server_id, "deploy")
    other_server = _create_server(client, auth_headers, "rbac-invalid-other", "10.1.0.12")
    other_cred = _create_cred(client, auth_headers, other_server, "root")

    # 服务器不存在
    resp = client.put(
        "/api/roles/2/credentials",
        json={"bindings": [{"server_id": 99999, "credential_ids": [cred]}]},
        headers=auth_headers,
    )
    assert resp.status_code == 400

    # 凭据不存在
    resp = client.put(
        "/api/roles/2/credentials",
        json={"bindings": [{"server_id": server_id, "credential_ids": [99999]}]},
        headers=auth_headers,
    )
    assert resp.status_code == 400

    # 凭据不属于该服务器
    resp = client.put(
        "/api/roles/2/credentials",
        json={"bindings": [{"server_id": server_id, "credential_ids": [other_cred]}]},
        headers=auth_headers,
    )
    assert resp.status_code == 400

    # 角色不存在
    resp = client.put(
        "/api/roles/99999/credentials",
        json={"bindings": [{"server_id": server_id, "credential_ids": [cred]}]},
        headers=auth_headers,
    )
    assert resp.status_code == 404


def test_bind_credentials_requires_permission(client, ops_user):
    resp = client.put("/api/roles/2/credentials", json={"bindings": []}, headers=ops_user)
    assert resp.status_code == 403


def test_credentials_list_filtered_for_non_admin(client, auth_headers, ops_user):
    """普通用户只看到角色绑定的账号；管理员看到全部。"""
    server_id = _create_server(client, auth_headers, "rbac-filter", "10.1.0.20")
    cred_a = _create_cred(client, auth_headers, server_id, "deploy")
    cred_b = _create_cred(client, auth_headers, server_id, "app", is_default=True)

    # 服务器绑定给 ops 角色（role id=2）
    resp = client.put(
        "/api/roles/2/resources",
        json={"resource_type": "server", "resource_ids": [server_id]},
        headers=auth_headers,
    )
    assert resp.status_code == 200

    # 未配置账号绑定前：ops 只见主账号 → 凭据列表为空
    creds = client.get(f"/api/servers/{server_id}/credentials", headers=ops_user)
    assert creds.status_code == 200
    assert creds.json()["data"] == []

    # 绑定 cred_a 后：ops 只见 cred_a
    _bind_creds(client, auth_headers, 2, [{"server_id": server_id, "credential_ids": [cred_a]}])
    creds = client.get(f"/api/servers/{server_id}/credentials", headers=ops_user)
    assert [c["id"] for c in creds.json()["data"]] == [cred_a]

    # 服务器列表中的 credentials 数组同样过滤
    servers = client.get("/api/servers", headers=ops_user).json()["data"]
    srv = next(s for s in servers if s["id"] == server_id)
    assert [c["id"] for c in srv["credentials"]] == [cred_a]

    # 管理员返回全部
    creds = client.get(f"/api/servers/{server_id}/credentials", headers=auth_headers)
    assert sorted(c["id"] for c in creds.json()["data"]) == sorted([cred_a, cred_b])

    # 无资源权限的用户访问凭据列表被拒
    other = client.post(
        "/api/servers",
        json={"name": "rbac-unbound", "ip": "10.1.0.21"},
        headers=auth_headers,
    ).json()["data"]
    resp = client.get(f"/api/servers/{other['id']}/credentials", headers=ops_user)
    assert resp.status_code == 403


def test_multi_role_union(client, auth_headers):
    """多角色用户取各角色账号权限的并集。"""
    server_id = _create_server(client, auth_headers, "rbac-union", "10.1.0.30")
    cred_a = _create_cred(client, auth_headers, server_id, "deploy")
    cred_b = _create_cred(client, auth_headers, server_id, "app")

    # 绑定服务器到 ops 角色
    client.put(
        "/api/roles/2/resources",
        json={"resource_type": "server", "resource_ids": [server_id]},
        headers=auth_headers,
    )
    # ops 角色绑定 cred_a
    _bind_creds(client, auth_headers, 2, [{"server_id": server_id, "credential_ids": [cred_a]}])

    # 新建第二个角色并绑定 cred_b
    resp = client.post(
        "/api/roles", json={"name": "ops-union", "code": "ops-union"}, headers=auth_headers
    )
    role2_id = resp.json()["data"]["id"]
    _bind_creds(client, auth_headers, role2_id, [{"server_id": server_id, "credential_ids": [cred_b]}])

    # 创建同时拥有两个角色的用户
    resp = client.post(
        "/api/users",
        json={"username": "unionuser", "password": "pass123", "role_ids": [2, role2_id]},
        headers=auth_headers,
    )
    assert resp.status_code == 200, resp.text
    login = client.post("/api/auth/login", json={"username": "unionuser", "password": "pass123"})
    union_headers = {"Authorization": f"Bearer {login.json()['data']['access_token']}"}

    creds = client.get(f"/api/servers/{server_id}/credentials", headers=union_headers)
    assert sorted(c["id"] for c in creds.json()["data"]) == sorted([cred_a, cred_b])


async def _fake_connect(server, credential_id=None, db=None):
    raise RuntimeError(f"REACHED credential_id={credential_id}")


def test_webshell_credential_authorization(client, auth_headers, ops_user, monkeypatch):
    """WebShell 连接账号校验：未绑定凭据被拒（close 4403）；主账号/绑定账号/admin 放行。"""
    import app.api.webshell as webshell_api

    monkeypatch.setattr(webshell_api, "connect_server", _fake_connect)

    server_id = _create_server(client, auth_headers, "rbac-ws", "10.1.0.40")
    cred_a = _create_cred(client, auth_headers, server_id, "deploy")
    cred_b = _create_cred(client, auth_headers, server_id, "app")
    client.put(
        "/api/roles/2/resources",
        json={"resource_type": "server", "resource_ids": [server_id]},
        headers=auth_headers,
    )
    _bind_creds(client, auth_headers, 2, [{"server_id": server_id, "credential_ids": [cred_a]}])

    admin_token = auth_headers["Authorization"].split()[-1]
    ops_token = ops_user["Authorization"].split()[-1]

    def ws_url(token, credential_id=0):
        return (
            f"/api/webshell/connect?server_id={server_id}"
            f"&credential_id={credential_id}&token={token}"
        )

    # 普通用户 + 未绑定凭据 → 拒绝（close 4403，未建立连接）
    with pytest.raises(WebSocketDisconnect) as excinfo:
        with client.websocket_connect(ws_url(ops_token, cred_b)):
            pass  # pragma: no cover
    assert excinfo.value.code == 4403

    # 普通用户 + 主账号（credential_id=0）→ 通过校验，到达 connect_server
    with client.websocket_connect(ws_url(ops_token)) as ws:
        msg = ws.receive_json()
        assert "REACHED credential_id=None" in msg["message"]

    # 普通用户 + 已绑定凭据 → 通过校验
    with client.websocket_connect(ws_url(ops_token, cred_a)) as ws:
        msg = ws.receive_json()
        assert f"REACHED credential_id={cred_a}" in msg["message"]

    # 管理员 + 未绑定凭据 → 全放行，通过校验
    with client.websocket_connect(ws_url(admin_token, cred_b)) as ws:
        msg = ws.receive_json()
        assert f"REACHED credential_id={cred_b}" in msg["message"]


def test_cascade_cleanup(client, auth_headers):
    """删除凭据/服务器/角色后，绑定记录级联清理，无孤儿数据。"""
    server_id = _create_server(client, auth_headers, "rbac-cascade", "10.1.0.50")
    cred_a = _create_cred(client, auth_headers, server_id, "deploy")
    cred_b = _create_cred(client, auth_headers, server_id, "app")
    role = _bind_creds(client, auth_headers, 2, [{"server_id": server_id, "credential_ids": [cred_a, cred_b]}])
    assert len(role["credential_bindings"]) == 2

    # 删除凭据 cred_a → 对应绑定消失
    resp = client.delete(f"/api/servers/{server_id}/credentials/{cred_a}", headers=auth_headers)
    assert resp.status_code == 200
    role = client.get("/api/roles", headers=auth_headers).json()["data"]
    r2 = next(r for r in role if r["id"] == 2)
    assert r2["credential_bindings"] == [{"server_id": server_id, "credential_id": cred_b}]

    # 删除服务器 → 该服务器全部绑定消失
    resp = client.delete(f"/api/servers/{server_id}", headers=auth_headers)
    assert resp.status_code == 200
    role = client.get("/api/roles", headers=auth_headers).json()["data"]
    r2 = next(r for r in role if r["id"] == 2)
    assert all(b["server_id"] != server_id for b in r2["credential_bindings"])

    # 删除角色 → 绑定记录随角色级联删除
    resp = client.post("/api/roles", json={"name": "cascade-role", "code": "cascade-role"}, headers=auth_headers)
    role_id = resp.json()["data"]["id"]
    srv2 = _create_server(client, auth_headers, "rbac-cascade-2", "10.1.0.51")
    cred = _create_cred(client, auth_headers, srv2, "deploy")
    _bind_creds(client, auth_headers, role_id, [{"server_id": srv2, "credential_ids": [cred]}])
    resp = client.delete(f"/api/roles/{role_id}", headers=auth_headers)
    assert resp.status_code == 200

    from app.db.session import SessionLocal
    from app.models.user import RoleCredentialBinding

    db = SessionLocal()
    try:
        remaining = db.query(RoleCredentialBinding).filter(RoleCredentialBinding.role_id == role_id).count()
        assert remaining == 0
    finally:
        db.close()
