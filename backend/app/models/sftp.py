"""SFTP 文件传输审计模型。"""
from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base
from app.utils.time_utils import utc8_now


class FileTransferLog(Base):
    """一次文件上传/下载记录（成功与失败均写入）。"""

    __tablename__ = "file_transfer_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    server_id: Mapped[int] = mapped_column(ForeignKey("servers.id"), index=True)
    credential_id: Mapped[int | None] = mapped_column(Integer, nullable=True)  # 0/None = 主账号
    ssh_username: Mapped[str] = mapped_column(
        String(64), default="", server_default="", index=True
    )  # 实际 SSH 登录用户
    direction: Mapped[str] = mapped_column(String(16))  # upload | download
    path: Mapped[str] = mapped_column(String(2048))  # 远端完整路径（含文件名）
    filename: Mapped[str] = mapped_column(String(512), default="", server_default="")
    size: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")  # 0 = 未知
    status: Mapped[str] = mapped_column(String(16), default="success")  # success | failed
    error: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc8_now)
