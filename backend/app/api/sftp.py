"""SFTP 文件管理 API：目录浏览 / 流式上传 / 流式下载 / 传输审计查询。

校验顺序（与 webshell WebSocket 入口一致）：
鉴权 → has_resource(server) → 服务器存在 → allowed_credential_ids（credential_id≠0 必须在集合内；
=0 恒可用主账号）→ 路径规范化 → SFTP 操作。
"""
import re
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import allowed_credential_ids, get_current_user, has_resource, require_permission
from app.db.session import get_db
from app.models.asset import Server
from app.models.sftp import FileTransferLog
from app.models.user import User
from app.schemas.base import ok
from app.services import sftp_service
from app.utils.time_utils import fmt_dt

router = APIRouter(prefix="/api/sftp", tags=["sftp"])

# 非 ASCII 字符（用于 Content-Disposition 降级文件名）
_ASCII_RE = re.compile(r"[^\x20-\x7e]")


def _check_access(
    db: Session, user: User, server_id: int, credential_id: int
) -> tuple[Server, str]:
    """校验服务器资源与账号访问权，返回 (server, 实际 SSH 用户名)。"""
    if not has_resource(user, "server", server_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无权访问该服务器")
    server = db.get(Server, server_id)
    if server is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="服务器不存在")
    if credential_id and credential_id not in allowed_credential_ids(db, user, server_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无权使用该账号")
    return server, sftp_service.resolve_ssh_username(db, server, credential_id)


def _content_disposition(filename: str) -> str:
    """RFC 5987 编码文件名；兼容老客户端（filename= 用 ASCII 降级）。"""
    ascii_name = _ASCII_RE.sub("_", filename) or "file"
    return f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(filename)}"


@router.get("/list")
async def sftp_list(
    server_id: int = Query(...),
    credential_id: int = Query(0),
    path: str = Query("/"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """浏览远端目录（从 / 自由导航整个文件系统，无路径 jail）。"""
    server, _ = _check_access(db, user, server_id, credential_id)
    dir_path = sftp_service.normalize_path(path)
    try:
        result = await sftp_service.list_dir(server, credential_id or None, db, dir_path)
    except sftp_service.SftpError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"SFTP 操作失败: {exc}")
    return ok(result)


@router.post("/upload")
async def sftp_upload(
    server_id: int = Query(...),
    credential_id: int = Query(0),
    path: str = Query("/"),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """流式分块上传到当前目录（multipart，浏览器端 XHR 进度）。"""
    server, ssh_username = _check_access(db, user, server_id, credential_id)
    dir_path = sftp_service.normalize_path(path)
    # 先清洗文件名再参与日志路径：保证成功/失败审计 path 一致，且不含路径穿越片段
    filename = sftp_service.sanitize_filename(file.filename or "file")
    remote_path = sftp_service.join_path(dir_path, filename)
    try:
        result = await sftp_service.upload_file(server, credential_id or None, db, dir_path, filename, file)
    except sftp_service.SftpSizeLimitError:
        sftp_service.log_transfer(
            db, user, server, ssh_username, credential_id, "upload",
            remote_path, filename, 0, "failed", "文件大小超过限制",
        )
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"文件大小超过限制（上限 {settings.SFTP_MAX_UPLOAD_SIZE // (1024 * 1024)}MB）",
        )
    except sftp_service.SftpError as exc:
        sftp_service.log_transfer(
            db, user, server, ssh_username, credential_id, "upload",
            remote_path, filename, 0, "failed", str(exc)[:500],
        )
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"SFTP 上传失败: {exc}")
    sftp_service.log_transfer(
        db, user, server, ssh_username, credential_id, "upload",
        result["path"], result["filename"], result["size"], "success",
    )
    return ok(result)


@router.get("/download")
async def sftp_download(
    server_id: int = Query(...),
    credential_id: int = Query(0),
    path: str = Query(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """流式代理下载远端单文件（浏览器原生进度）。"""
    server, ssh_username = _check_access(db, user, server_id, credential_id)
    full_path = sftp_service.normalize_path(path)
    filename = full_path.rsplit("/", 1)[-1] or "file"
    try:
        handle = await sftp_service.open_download(server, credential_id or None, db, full_path)
    except sftp_service.SftpFileNotFoundError:
        sftp_service.log_transfer(
            db, user, server, ssh_username, credential_id, "download",
            full_path, filename, 0, "failed", "文件不存在或无权限",
        )
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="文件不存在或无权限")
    except sftp_service.SftpIsDirectoryError:
        sftp_service.log_transfer(
            db, user, server, ssh_username, credential_id, "download",
            full_path, filename, 0, "failed", "目标为目录",
        )
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="目标为目录，请指定文件")
    except sftp_service.SftpError as exc:
        sftp_service.log_transfer(
            db, user, server, ssh_username, credential_id, "download",
            full_path, filename, 0, "failed", str(exc)[:500],
        )
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"SFTP 下载失败: {exc}")

    from fastapi.responses import StreamingResponse

    sftp_service.log_transfer(
        db, user, server, ssh_username, credential_id, "download",
        handle.path, handle.filename, handle.size, "success",
    )
    return StreamingResponse(
        sftp_service.iter_download(handle),
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": _content_disposition(handle.filename),
            "Content-Length": str(handle.size),
        },
    )


@router.get("/logs")
def sftp_logs(
    page: int = Query(1),
    page_size: int = Query(20),
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("audit:view")),
):
    """文件传输审计列表（需 audit:view）。"""
    if page < 1:
        page = 1
    if page_size < 1 or page_size > 200:
        page_size = 20

    query = db.query(FileTransferLog).order_by(FileTransferLog.id.desc())
    total = query.count()
    logs = query.offset((page - 1) * page_size).limit(page_size).all()

    items = []
    for log in logs:
        u = db.get(User, log.user_id)
        s = db.get(Server, log.server_id)
        items.append(
            {
                "id": log.id,
                "username": u.username if u else str(log.user_id),
                "ssh_username": log.ssh_username or "",
                "server_name": s.name if s else str(log.server_id),
                "server_ip": s.ip if s else "",
                "direction": log.direction,
                "path": log.path,
                "filename": log.filename,
                "size": log.size,
                "status": log.status,
                "error": log.error,
                "created_at": fmt_dt(log.created_at),
            }
        )
    return ok({"total": total, "items": items})
