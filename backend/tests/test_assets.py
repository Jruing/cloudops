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


def test_sync_preview_and_filtered_sync(client, auth_headers, monkeypatch):
    """sync-preview 只返回列表不入库；sync 带 instance_ids 只入库选中项。"""
    # 创建云账号
    from app.core.security import encrypt_credential
    resp = client.post(
        "/api/clouds",
        json={
            "provider": "aws",
            "name": "preview-test",
            "access_key": "AK",
            "secret_key": "SK",
            "regions": "us-east-1",
        },
        headers=auth_headers,
    )
    assert resp.status_code == 200
    cloud_id = resp.json()["data"]["id"]

    # mock fetch_instances 返回 2 个实例
    fake_instances = [
        {"instance_id": "i-1", "name": "one", "ip": "10.0.0.1", "region": "us-east-1", "status": "running", "os": "linux"},
        {"instance_id": "i-2", "name": "two", "ip": "10.0.0.2", "region": "us-east-1", "status": "stopped", "os": "linux"},
    ]
    import app.services.sync.base as sync_base

    def fake_fetch(self):
        return fake_instances

    def fake_get_provider(account):
        return type("P", (), {"fetch_instances": fake_fetch})()

    monkeypatch.setattr(sync_base, "get_provider", fake_get_provider)

    # 预览：不入库
    resp = client.post(f"/api/clouds/{cloud_id}/sync-preview", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert len(data) == 2
    assert all("instance_id" in i for i in data)
    # 预览后 sync 来源的服务器数量不应变化
    servers = client.get("/api/servers", headers=auth_headers).json()["data"]
    sync_before = len([s for s in servers if s["source"] == "sync"])

    # 只同步 i-1
    resp = client.post(
        f"/api/clouds/{cloud_id}/sync",
        json={"instance_ids": ["i-1"]},
        headers=auth_headers,
    )
    assert resp.status_code == 200
    assert resp.json()["data"]["created"] == 1
    servers = client.get("/api/servers", headers=auth_headers).json()["data"]
    sync_ones = [s for s in servers if s["source"] == "sync"]
    assert len(sync_ones) == sync_before + 1
    assert any(s["instance_id"] == "i-1" for s in sync_ones)
    assert not any(s["instance_id"] == "i-2" for s in sync_ones)
