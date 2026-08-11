"""SFTP 文件管理：Pydantic 请求/响应模型（视图）。"""
from pydantic import BaseModel


class FileEntry(BaseModel):
    """远端目录条目（列表视图）。"""

    name: str
    is_dir: bool
    size: int
    mtime: str | None = None  # yyyy-mm-dd hh:mm:ss


class FileListOut(BaseModel):
    """目录浏览结果。"""

    path: str  # realpath 解析后的规范路径
    items: list[FileEntry]


class LogEntry(BaseModel):
    """文件传输审计条目（镜像 webshell 会话列表视图）。"""

    id: int
    username: str  # 平台用户
    ssh_username: str  # 实际 SSH 登录用户
    server_name: str
    server_ip: str
    direction: str  # upload | download
    path: str
    filename: str
    size: int
    status: str  # success | failed
    error: str | None = None
    created_at: str | None = None
