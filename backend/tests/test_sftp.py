"""SFTP 文件管理测试：服务层（asyncssh 进程内 SSH+SFTP 服务器往返）+ API 层（权限/限制/审计）。"""
import os

import asyncssh
import pytest
import pytest_asyncio
from asyncssh import SFTPServer

from app.core.security import encrypt_credential
from app.models.asset import Server
from app.services import sftp_service


# ── 进程内 SSH + SFTP 测试服务器 ──────────────────────────────────────


class _TestSFTPServer(SFTPServer):
    """SFTPServer 子类：chroot 指向 tmp_path，实现本地文件系统映射。"""

    def __init__(self, chan, chroot=None):
        super().__init__(chan, chroot)


class _TestSSHServer(asyncssh.SSHServer):
    """免认证 SSH 服务器（测试专用）。"""

    def begin_auth(self, username):
        return False


@pytest_asyncio.fixture
async def sftp_env(tmp_path):
    """启动进程内 SFTP 服务器，返回 (port, tmp_path)。"""
    host_key = asyncssh.generate_private_key("ssh-ed25519")
    server = await asyncssh.create_server(
        host="127.0.0.1",
        port=0,
        server_host_keys=[host_key],
        sftp_factory=lambda chan: _TestSFTPServer(chan, chroot=str(tmp_path)),
        server_factory=lambda: _TestSSHServer(),
    )
    port = server.get_port()
    yield port, tmp_path
    server.close()
    await server.wait_closed()


def _make_server(port: int, tmp_path) -> Server:
    """构造内存中的 Server 对象（主账号密码加密，指向测试 SFTP 服务器）。"""
    return Server(
        id=1,
        name="sftp-test",
        ip="127.0.0.1",
        ssh_port=port,
        ssh_username="tester",
        ssh_credential_encrypted=encrypt_credential("pw"),
        credential_type="password",
    )


class _FakeUpload:
    """模拟 FastAPI UploadFile 的流式读取。"""

    def __init__(self, data: bytes):
        self._data = data
        self._pos = 0
        self.size = len(data)

    async def read(self, n: int = -1) -> bytes:
        if n < 0:
            chunk = self._data[self._pos:]
        else:
            chunk = self._data[self._pos : self._pos + n]
        self._pos += len(chunk)
        return chunk


# ── 路径工具单测 ──────────────────────────────────────────────────────


def test_normalize_path():
    assert sftp_service.normalize_path("") == "/"
    assert sftp_service.normalize_path("/") == "/"
    assert sftp_service.normalize_path("etc/nginx") == "/etc/nginx"
    assert sftp_service.normalize_path("//etc///nginx//") == "/etc/nginx"
    assert sftp_service.normalize_path("/etc/nginx\x00.conf\x1b") == "/etc/nginx.conf"
    assert sftp_service.normalize_path("../..") == "/../.."  # 不做 jail，允许导航
    assert sftp_service.normalize_path("C:\\Users\\x") == "/C:/Users/x"


def test_sanitize_filename():
    assert sftp_service.sanitize_filename("a.txt") == "a.txt"
    assert sftp_service.sanitize_filename("../../etc/passwd") == "passwd"
    assert sftp_service.sanitize_filename("..\\..\\evil.sh") == "evil.sh"
    assert sftp_service.sanitize_filename("a\x00b.txt") == "ab.txt"
    assert sftp_service.sanitize_filename("..") == "file"
    assert sftp_service.sanitize_filename("") == "file"


def test_join_path():
    assert sftp_service.join_path("/", "a.txt") == "/a.txt"
    assert sftp_service.join_path("/var/log", "a.txt") == "/var/log/a.txt"
    assert sftp_service.join_path("/var/log/", "a.txt") == "/var/log/a.txt"


# ── 服务层：真实 SFTP 往返 ────────────────────────────────────────────


@pytest.mark.asyncio
async def test_list_dir_roundtrip(sftp_env):
    port, tmp_path = sftp_env
    (tmp_path / "hello.txt").write_text("hello world", encoding="utf-8")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "nested.txt").write_text("nested", encoding="utf-8")

    server = _make_server(port, tmp_path)
    result = await sftp_service.list_dir(server, None, None, "/")

    assert result["path"] == "/"
    by_name = {i["name"]: i for i in result["items"]}
    assert set(by_name) == {"hello.txt", "sub"}
    assert by_name["hello.txt"]["is_dir"] is False
    assert by_name["hello.txt"]["size"] == len("hello world")
    assert by_name["hello.txt"]["mtime"]  # 非空时间
    assert by_name["sub"]["is_dir"] is True
    # 目录排序在前
    assert result["items"][0]["name"] == "sub"

    # 进入子目录
    sub = await sftp_service.list_dir(server, None, None, "/sub")
    assert [i["name"] for i in sub["items"]] == ["nested.txt"]
    assert sub["path"] == "/sub"

    # 上级导航（.. 不做 jail）
    parent = await sftp_service.list_dir(server, None, None, "/sub/..")
    assert parent["path"] == "/"


@pytest.mark.asyncio
async def test_upload_roundtrip(sftp_env):
    port, tmp_path = sftp_env
    (tmp_path / "sub").mkdir()
    server = _make_server(port, tmp_path)

    payload = os.urandom(3 * 1024 * 1024 + 17)  # 跨多个 1MB 分块
    result = await sftp_service.upload_file(
        server, None, None, "/sub", "uploaded.bin", _FakeUpload(payload)
    )
    assert result == {"filename": "uploaded.bin", "size": len(payload), "path": "/sub/uploaded.bin"}
    assert (tmp_path / "sub" / "uploaded.bin").read_bytes() == payload

    # 文件名清洗：防路径穿越
    result2 = await sftp_service.upload_file(
        server, None, None, "/sub", "../../evil.txt", _FakeUpload(b"x")
    )
    assert result2["path"] == "/sub/evil.txt"
    assert (tmp_path / "evil.txt").exists() is False
    assert (tmp_path / "sub" / "evil.txt").read_bytes() == b"x"


@pytest.mark.asyncio
async def test_upload_size_limit_removes_file(sftp_env, monkeypatch):
    port, tmp_path = sftp_env
    server = _make_server(port, tmp_path)
    monkeypatch.setattr(sftp_service.settings, "SFTP_MAX_UPLOAD_SIZE", 5)

    with pytest.raises(sftp_service.SftpSizeLimitError):
        await sftp_service.upload_file(server, None, None, "/", "big.txt", _FakeUpload(b"hello world"))

    # 超限后已写远端文件被清理
    assert not (tmp_path / "big.txt").exists()


@pytest.mark.asyncio
async def test_download_roundtrip(sftp_env):
    port, tmp_path = sftp_env
    payload = os.urandom(2 * 1024 * 1024 + 3)
    (tmp_path / "data.bin").write_bytes(payload)
    server = _make_server(port, tmp_path)

    handle = await sftp_service.open_download(server, None, None, "/data.bin")
    assert handle.filename == "data.bin"
    assert handle.size == len(payload)
    chunks = [c async for c in sftp_service.iter_download(handle)]
    assert b"".join(chunks) == payload


@pytest.mark.asyncio
async def test_download_not_found_and_directory(sftp_env):
    port, tmp_path = sftp_env
    (tmp_path / "adir").mkdir()
    server = _make_server(port, tmp_path)

    with pytest.raises(sftp_service.SftpFileNotFoundError):
        await sftp_service.open_download(server, None, None, "/missing.txt")
    with pytest.raises(sftp_service.SftpIsDirectoryError):
        await sftp_service.open_download(server, None, None, "/adir")


# ── API 层：权限 / 大小限制 / 审计 ────────────────────────────────────


def _create_server(client, auth_headers, name, ip):
    resp = client.post(
        "/api/servers",
        json={"name": name, "ip": ip, "ssh_username": "root", "ssh_password": "s3cret"},
        headers=auth_headers,
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]["id"]


def _create_cred(client, auth_headers, server_id, username):
    resp = client.post(
        f"/api/servers/{server_id}/credentials",
        json={"username": username, "password": "pw123"},
        headers=auth_headers,
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]["id"]


def test_sftp_list_requires_login(client):
    resp = client.get("/api/sftp/list", params={"server_id": 1})
    assert resp.status_code == 401


def test_sftp_list_no_resource(client, auth_headers, ops_user):
    server_id = _create_server(client, auth_headers, "sftp-nors", "10.9.0.1")
    resp = client.get(
        "/api/sftp/list", params={"server_id": server_id}, headers=ops_user
    )
    assert resp.status_code == 403
    assert "无权访问" in resp.json()["detail"]


def test_sftp_list_unauthorized_credential(client, auth_headers, ops_user):
    server_id = _create_server(client, auth_headers, "sftp-nocred", "10.9.0.2")
    cred = _create_cred(client, auth_headers, server_id, "deploy")
    # 绑定服务器资源到 ops 角色，但不绑定任何账号
    client.put(
        "/api/roles/2/resources",
        json={"resource_type": "server", "resource_ids": [server_id]},
        headers=auth_headers,
    )
    resp = client.get(
        "/api/sftp/list",
        params={"server_id": server_id, "credential_id": cred},
        headers=ops_user,
    )
    assert resp.status_code == 403
    assert "无权使用该账号" in resp.json()["detail"]


def test_sftp_list_server_not_found(client, auth_headers):
    resp = client.get("/api/sftp/list", params={"server_id": 99999}, headers=auth_headers)
    assert resp.status_code == 404
    assert "服务器不存在" in resp.json()["detail"]


def test_sftp_list_success(client, auth_headers, monkeypatch):
    server_id = _create_server(client, auth_headers, "sftp-list-ok", "10.9.0.3")
    async def _fake_list(server, credential_id, db, path):
        return {
            "path": "/",
            "items": [
                {"name": "etc", "is_dir": True, "size": 0, "mtime": "2026-01-01 00:00:00"},
                {"name": "a.txt", "is_dir": False, "size": 3, "mtime": "2026-01-01 00:00:00"},
            ],
        }

    monkeypatch.setattr(sftp_service, "list_dir", _fake_list)
    resp = client.get(
        "/api/sftp/list", params={"server_id": server_id, "path": "/"}, headers=auth_headers
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["path"] == "/"
    assert [i["name"] for i in data["items"]] == ["etc", "a.txt"]


def _fetch_transfer_logs():
    from app.db.session import SessionLocal
    from app.models.sftp import FileTransferLog

    db = SessionLocal()
    try:
        return db.query(FileTransferLog).order_by(FileTransferLog.id.desc()).all()
    finally:
        db.close()


def test_sftp_upload_size_limit_413_and_audit(client, auth_headers, monkeypatch):
    server_id = _create_server(client, auth_headers, "sftp-413", "10.9.0.4")

    async def _boom(server, credential_id, db, dir_path, filename, upload_file):
        raise sftp_service.SftpSizeLimitError("文件大小超过限制")

    monkeypatch.setattr(sftp_service, "upload_file", _boom)
    resp = client.post(
        "/api/sftp/upload",
        params={"server_id": server_id, "path": "/"},
        files={"file": ("big.txt", b"x" * 100, "application/octet-stream")},
        headers=auth_headers,
    )
    assert resp.status_code == 413
    assert "超过限制" in resp.json()["detail"]

    logs = _fetch_transfer_logs()
    assert logs and logs[0].direction == "upload"
    assert logs[0].status == "failed"
    assert logs[0].filename == "big.txt"
    assert logs[0].server_id == server_id


def test_sftp_upload_success_and_audit(client, auth_headers, monkeypatch):
    server_id = _create_server(client, auth_headers, "sftp-up-ok", "10.9.0.5")

    async def _fake(server, credential_id, db, dir_path, filename, upload_file):
        return {"filename": filename, "size": 5, "path": f"/{filename}"}

    monkeypatch.setattr(sftp_service, "upload_file", _fake)
    resp = client.post(
        "/api/sftp/upload",
        params={"server_id": server_id, "path": "/"},
        files={"file": ("up.txt", b"hello", "text/plain")},
        headers=auth_headers,
    )
    assert resp.status_code == 200
    assert resp.json()["data"]["size"] == 5

    logs = _fetch_transfer_logs()
    assert logs and logs[0].direction == "upload"
    assert logs[0].status == "success"
    assert logs[0].size == 5
    assert logs[0].ssh_username == "root"  # 主账号


def test_sftp_download_not_found_404_and_audit(client, auth_headers, monkeypatch):
    server_id = _create_server(client, auth_headers, "sftp-dl-404", "10.9.0.6")

    async def _missing(server, credential_id, db, path):
        raise sftp_service.SftpFileNotFoundError("文件不存在或无权限")

    monkeypatch.setattr(sftp_service, "open_download", _missing)
    resp = client.get(
        "/api/sftp/download",
        params={"server_id": server_id, "path": "/nope.txt"},
        headers=auth_headers,
    )
    assert resp.status_code == 404
    assert "不存在" in resp.json()["detail"]

    logs = _fetch_transfer_logs()
    assert logs and logs[0].direction == "download"
    assert logs[0].status == "failed"
    assert logs[0].path == "/nope.txt"


def test_sftp_download_success_stream(client, auth_headers, monkeypatch):
    server_id = _create_server(client, auth_headers, "sftp-dl-ok", "10.9.0.7")
    payload = "file-content-中文".encode("utf-8")

    class _Handle:
        path = "/dir/中文 文件.txt"
        filename = "中文 文件.txt"
        size = len(payload)

    async def _open(server, credential_id, db, path):
        return _Handle()

    async def _iter(handle):
        yield payload

    monkeypatch.setattr(sftp_service, "open_download", _open)
    monkeypatch.setattr(sftp_service, "iter_download", _iter)

    resp = client.get(
        "/api/sftp/download",
        params={"server_id": server_id, "path": "/dir/中文 文件.txt"},
        headers=auth_headers,
    )
    assert resp.status_code == 200
    assert resp.content == payload
    assert resp.headers["content-length"] == str(len(payload))
    assert "filename*=UTF-8''" in resp.headers["content-disposition"]


def test_sftp_logs_requires_permission(client, auth_headers):
    """无 audit:view 的用户访问日志被拒。"""
    # 创建无审计权限的角色与用户
    resp = client.post(
        "/api/roles", json={"name": "no-audit", "code": "no-audit"}, headers=auth_headers
    )
    role_id = resp.json()["data"]["id"]
    resp = client.post(
        "/api/users",
        json={"username": "noaudituser", "password": "pass123", "role_ids": [role_id]},
        headers=auth_headers,
    )
    assert resp.status_code == 200, resp.text
    login = client.post("/api/auth/login", json={"username": "noaudituser", "password": "pass123"})
    headers = {"Authorization": f"Bearer {login.json()['data']['access_token']}"}

    resp = client.get("/api/sftp/logs", headers=headers)
    assert resp.status_code == 403
    assert "缺少权限" in resp.json()["detail"]


def test_sftp_logs_success(client, auth_headers):
    resp = client.get("/api/sftp/logs", params={"page": 1, "page_size": 10}, headers=auth_headers)
    assert resp.status_code == 200
    assert "items" in resp.json()["data"]
    assert "total" in resp.json()["data"]
