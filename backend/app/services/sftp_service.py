"""SFTP 文件管理服务：目录浏览、流式上传/下载。

复用 ssh_proxy.connect_server() 的 SSH 连接逻辑（主账号或 credential_id 角色绑定账号），
传输占用同一并发名额（acquire_slot/release_slot），每个远端操作受 SFTP_OP_TIMEOUT 保护。

注意：
- 上传/下载必须流式分块（SFTP_CHUNK_SIZE），禁止全量读入内存。
- 不修改 ssh_proxy.py；所有连接在 finally 中关闭并释放名额。
- 路径不做 jail（Q2 决策）：允许 .. 自由导航整个文件系统，展示路径经 realpath 解析。
"""
import asyncio
import logging
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import stat as stat_mod

import asyncssh
from asyncssh.constants import FILEXFER_TYPE_DIRECTORY

from app.core.config import settings
from app.models.asset import Server, ServerCredential
from app.models.sftp import FileTransferLog
from app.models.user import User
from app.services.ssh_proxy import acquire_slot, connect_server, release_slot

logger = logging.getLogger(__name__)

# 控制字符（含 NUL）
_CTRL_RE = re.compile(r"[\x00-\x1f\x7f]+")
# 连续斜杠
_MULTI_SLASH_RE = re.compile(r"/{2,}")

_TZ_UTC8 = timezone(timedelta(hours=8))
_FMT = "%Y-%m-%d %H:%M:%S"


class SftpError(Exception):
    """SFTP 操作通用失败（映射 502）。"""


class SftpSizeLimitError(SftpError):
    """上传超过 SFTP_MAX_UPLOAD_SIZE 限制（映射 413）。"""


class SftpFileNotFoundError(SftpError):
    """远端文件不存在或无权限（映射 404）。"""


class SftpIsDirectoryError(SftpError):
    """目标为目录（下载/stat 场景，映射 400）。"""


# ── 路径工具 ──────────────────────────────────────────────────────────


def normalize_path(path: str) -> str:
    """规范化远端路径：去 NUL/控制字符、折叠连续斜杠、确保 / 开头；空串 → /。

    不做路径 jail（Q2 决策）：允许 .. 自由导航整个文件系统。
    """
    p = _CTRL_RE.sub("", path or "").replace("\\", "/")
    p = _MULTI_SLASH_RE.sub("/", p).strip()
    if not p:
        return "/"
    if not p.startswith("/"):
        p = "/" + p
    # 折叠尾部斜杠（根目录除外）
    if len(p) > 1:
        p = p.rstrip("/")
    return p


def sanitize_filename(name: str) -> str:
    """清洗上传文件名：去控制字符/斜杠、只取末段，防路径穿越。"""
    name = _CTRL_RE.sub("", name or "file").replace("\\", "/")
    name = name.rsplit("/", 1)[-1].strip()
    if not name or name in (".", ".."):
        return "file"
    return name[:255]


def join_path(dir_path: str, filename: str) -> str:
    """拼接目录与文件名，保证单斜杠分隔。"""
    d = normalize_path(dir_path)
    if d == "/":
        return "/" + filename
    return d.rstrip("/") + "/" + filename


def _fmt_mtime(mtime: int | None) -> str | None:
    """epoch 秒 → yyyy-mm-dd hh:mm:ss（UTC+8，与业务时间一致）。"""
    if mtime is None:
        return None
    try:
        return datetime.fromtimestamp(mtime, _TZ_UTC8).strftime(_FMT)
    except (OverflowError, OSError, ValueError):
        return None


def _is_dir(st) -> bool:
    """判断远端条目是否为目录：SFTPv4+ 用 type 字段，v3 回退 POSIX 权限位。"""
    if getattr(st, "type", None) is not None:
        return st.type == FILEXFER_TYPE_DIRECTORY
    if st.permissions is not None:
        return stat_mod.S_ISDIR(st.permissions)
    return False


# ── 连接生命周期 ──────────────────────────────────────────────────────


async def _acquire(
    server: Server, credential_id: int | None, db
) -> tuple[asyncssh.SSHClientConnection, asyncssh.SFTPClient]:
    """获取并发名额并建立 SSH + SFTP 连接。

    成功：名额已占用，返回 (conn, sftp)，由调用方 finally 负责关闭并释放。
    失败：已释放名额后抛出 SftpError，调用方不得再释放。
    """
    if not await acquire_slot():
        raise SftpError("并发会话数已达上限")
    conn = sftp = None
    try:
        conn = await connect_server(server, credential_id=credential_id, db=db)
        sftp = await conn.start_sftp_client()
        return conn, sftp
    except SftpError:
        await release_slot()
        if conn is not None:  # start_sftp_client 失败时防止 SSH 连接泄漏
            conn.close()
        raise
    except Exception as exc:  # noqa: BLE001 - 连接失败统一转为 SftpError
        await release_slot()
        if conn is not None:
            conn.close()
        raise SftpError(f"SSH 连接失败: {exc}") from exc


async def _close(
    conn: asyncssh.SSHClientConnection | None,
    sftp: asyncssh.SFTPClient | None,
    release: bool,
) -> None:
    """关闭 SFTP 会话与 SSH 连接；release=True 时释放并发名额。"""
    if sftp is not None:
        try:
            sftp.exit()
        except Exception:  # noqa: BLE001
            pass
    if conn is not None:
        try:
            conn.close()
        except Exception:  # noqa: BLE001
            pass
    if release:
        await release_slot()


async def _op(coro):
    """给单个远端操作加超时保护。"""
    return await asyncio.wait_for(coro, timeout=settings.SFTP_OP_TIMEOUT)


# ── 审计 ──────────────────────────────────────────────────────────────


def resolve_ssh_username(db, server: Server, credential_id: int) -> str:
    """确定实际 SSH 登录用户：指定凭据 → 该账号用户名；缺省 → 主账号。"""
    if credential_id:
        cred = db.get(ServerCredential, credential_id)
        if cred and cred.server_id == server.id:
            return cred.username
    return server.ssh_username


def log_transfer(
    db,
    user: User,
    server: Server,
    ssh_username: str,
    credential_id: int,
    direction: str,
    path: str,
    filename: str,
    size: int,
    status: str,
    error: str | None = None,
) -> None:
    """记录文件传输审计（成功与失败均写入）；写失败仅告警不阻断传输。

    与 CommandAuditor 容错风格一致：审计失败绝不能影响文件操作本身。
    """
    try:
        db.add(
            FileTransferLog(
                user_id=user.id,
                server_id=server.id,
                credential_id=credential_id or None,
                ssh_username=ssh_username or server.ssh_username,
                direction=direction,
                path=(path or "")[:2048],
                filename=(filename or "")[:512],
                size=size or 0,
                status=status,
                error=(error or "")[:500] or None,
            )
        )
        db.commit()
    except Exception:  # noqa: BLE001 - 审计写失败不阻断传输
        db.rollback()
        logger.warning(
            "file transfer audit write failed user_id=%s server_id=%s direction=%s",
            user.id,
            server.id,
            direction,
        )


# ── 目录浏览 ──────────────────────────────────────────────────────────


async def list_dir(
    server: Server, credential_id: int | None, db, path: str
) -> dict:
    """浏览远端目录：realpath 解析 + listdir + 逐项 stat，目录排序在前。"""
    conn = sftp = None
    acquired = False
    try:
        conn, sftp = await _acquire(server, credential_id, db)
        acquired = True
        real_path = await _op(sftp.realpath(normalize_path(path)))
        names = await _op(sftp.listdir(real_path))
        items = []
        for name in names:
            if name in (".", ".."):
                continue
            try:
                st = await _op(sftp.stat(join_path(real_path, name)))
            except Exception:  # noqa: BLE001 - 单条目 stat 失败跳过（权限/符号链接断链）
                continue
            items.append(
                {
                    "name": name,
                    "is_dir": _is_dir(st),
                    "size": st.size or 0,
                    "mtime": _fmt_mtime(st.mtime),
                }
            )
        items.sort(key=lambda i: (not i["is_dir"], i["name"].lower()))
        return {"path": real_path, "items": items}
    except SftpError:
        raise
    except asyncio.TimeoutError:
        raise SftpError("SFTP 操作超时") from None
    except Exception as exc:  # noqa: BLE001
        raise SftpError(f"SFTP 操作失败: {exc}") from exc
    finally:
        await _close(conn, sftp, release=acquired)


# ── 上传 ──────────────────────────────────────────────────────────────


async def upload_file(
    server: Server,
    credential_id: int | None,
    db,
    dir_path: str,
    filename: str,
    upload_file,
) -> dict:
    """流式分块上传本地文件到远端目录（内存恒定，禁止全量读入）。

    upload_file 需提供 async read(size) 与 size 属性（FastAPI UploadFile）。
    超限时删除已写远端文件并抛 SftpSizeLimitError（413）。
    """
    conn = sftp = None
    remote = None
    acquired = False
    success = False
    try:
        conn, sftp = await _acquire(server, credential_id, db)
        acquired = True
        filename = sanitize_filename(filename)
        remote_path = join_path(dir_path, filename)

        remote = await _op(sftp.open(remote_path, "wb"))
        total = 0
        try:
            while True:
                chunk = await upload_file.read(settings.SFTP_CHUNK_SIZE)
                if not chunk:
                    break
                total += len(chunk)
                if total > settings.SFTP_MAX_UPLOAD_SIZE:
                    raise SftpSizeLimitError(
                        f"文件大小超过限制（上限 {settings.SFTP_MAX_UPLOAD_SIZE // (1024 * 1024)}MB）"
                    )
                await _op(remote.write(chunk))
            # 等待远端确认写盘；失败视为上传失败（清理不完整文件）
            await _op(remote.close())
            success = True
        finally:
            if not success:
                try:
                    await _op(remote.close())
                except Exception:  # noqa: BLE001
                    pass

        return {"filename": filename, "size": total, "path": remote_path}
    except (SftpError, asyncio.TimeoutError):
        raise
    except Exception as exc:  # noqa: BLE001
        raise SftpError(f"SFTP 操作失败: {exc}") from exc
    finally:
        # 失败时清理不完整/超限的远端文件（尽力而为）；成功则保留
        if not success and remote is not None and sftp is not None:
            try:
                await _op(sftp.remove(join_path(dir_path, filename)))
            except Exception:  # noqa: BLE001
                pass
        await _close(conn, sftp, release=acquired)


# ── 下载 ──────────────────────────────────────────────────────────────


@dataclass
class DownloadHandle:
    """下载句柄：持有连接与远端文件，供流式生成器逐块读取。"""

    conn: asyncssh.SSHClientConnection
    sftp: asyncssh.SFTPClient
    remote: "asyncssh.SFTPClientFile"
    path: str
    filename: str
    size: int


async def open_download(
    server: Server, credential_id: int | None, db, path: str
) -> DownloadHandle:
    """打开远端文件用于下载：stat 取大小（供 Content-Length），失败抛 404/400。

    调用方必须消费返回句柄的生成器（iter_download）或手动关闭。
    """
    conn = sftp = None
    acquired = False
    try:
        conn, sftp = await _acquire(server, credential_id, db)
        acquired = True
        full_path = normalize_path(path)
        try:
            st = await _op(sftp.stat(full_path))
        except Exception:  # noqa: BLE001
            raise SftpFileNotFoundError("文件不存在或无权限") from None
        if _is_dir(st):
            raise SftpIsDirectoryError("目标为目录，请指定文件")
        remote = await _op(sftp.open(full_path, "rb"))
        return DownloadHandle(
            conn=conn,
            sftp=sftp,
            remote=remote,
            path=full_path,
            filename=full_path.rsplit("/", 1)[-1] or "file",
            size=st.size or 0,
        )
    except SftpError:
        await _close(conn, sftp, release=acquired)
        raise
    except asyncio.TimeoutError:
        await _close(conn, sftp, release=acquired)
        raise SftpError("SFTP 操作超时") from None
    except Exception as exc:  # noqa: BLE001
        await _close(conn, sftp, release=acquired)
        raise SftpError(f"SFTP 操作失败: {exc}") from exc


async def iter_download(handle: DownloadHandle):
    """流式读取远端文件并 yield 分块；结束时关闭连接并释放名额。"""
    try:
        while True:
            chunk = await _op(handle.remote.read(settings.SFTP_CHUNK_SIZE))
            if not chunk:
                break
            yield chunk
    finally:
        try:
            await handle.remote.close()
        except Exception:  # noqa: BLE001
            pass
        await _close(handle.conn, handle.sftp, release=True)
