"""WebShell 审计模型：会话、命令日志、录屏回放。"""
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base
from app.utils.time_utils import utc8_now


class WebShellSession(Base):
    __tablename__ = "webshell_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    server_id: Mapped[int] = mapped_column(ForeignKey("servers.id"), index=True)
    ssh_username: Mapped[str] = mapped_column(String(64), default="", server_default="", index=True)  # 实际 SSH 登录用户
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utc8_now)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="active")  # active | closed | failed


class CommandLog(Base):
    __tablename__ = "command_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("webshell_sessions.id"), index=True)
    command: Mapped[str] = mapped_column(Text)
    executed_at: Mapped[datetime] = mapped_column(DateTime, default=utc8_now)
    exit_code: Mapped[int | None] = mapped_column(Integer, nullable=True)


class SessionRecording(Base):
    __tablename__ = "session_recordings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("webshell_sessions.id"), index=True)
    data: Mapped[str] = mapped_column(Text)  # 终端输出序列（JSON：[[ts, data], ...]）
    format: Mapped[str] = mapped_column(String(16), default="seq")  # seq | cast
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc8_now)
