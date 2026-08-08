"""资产（服务器/业务服务）与权限过滤测试。"""


def test_create_server_with_credential(client, auth_headers):
    resp = client.post(
        "/api/servers",
        json={
            "name": "test-server",
            "ip": "10.0.0.1",
            "ssh_username": "root",
            "ssh_password": "s3cret",
        },
        headers=auth_headers,
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["source"] == "manual"
    assert data["has_credential"] is True
    assert "s3cret" not in str(data)  # 凭据不回显


def test_create_server_requires_permission(client, ops_user):
    resp = client.post(
        "/api/servers",
        json={"name": "x", "ip": "10.0.0.9"},
        headers=ops_user,
    )
    assert resp.status_code == 403

def test_list_servers_filtered_by_resource(client, auth_headers, ops_user):
    # 管理员创建服务器
    resp = client.post(
        "/api/servers",
        json={"name": "srv-a", "ip": "10.0.0.2"},
        headers=auth_headers,
    )
    server_id = resp.json()["data"]["id"]
    # 绑定到 ops 角色（role id=2）
    resp = client.put(
        "/api/roles/2/resources",
        json={"resource_type": "server", "resource_ids": [server_id]},
        headers=auth_headers,
    )
    assert resp.status_code == 200
    # ops 用户只能看到被绑定的服务器
    servers = client.get("/api/servers", headers=ops_user).json()["data"]
    assert len(servers) == 1
    assert servers[0]["id"] == server_id

def test_service_crud(client, auth_headers):
    resp = client.post(
        "/api/services",
        json={"name": "svc", "code": "svc-1", "port": 80},
        headers=auth_headers,
    )
    assert resp.status_code == 200
    svc_id = resp.json()["data"]["id"]
    # 绑定服务器
    resp = client.put(f"/api/services/{svc_id}/servers", json=[1], headers=auth_headers)
    assert resp.status_code == 200
    assert len(resp.json()["data"]["servers"]) == 1
