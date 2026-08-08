"""资产模型：Server、BusinessService、ServerServiceLink。"""
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base
from app.utils.time_utils import utc8_now


class Server(Base):
    __tablename__ = "servers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(128), index=True)
    ip: Mapped[str] = mapped_column(String(64), index=True)
    region: Mapped[str] = mapped_column(String(64), default="")
    cloud_provider: Mapped[str] = mapped_column(String(32), default="manual")  # aliyun|tencent|aws|manual
    instance_id: Mapped[str] = mapped_column(String(128), default="", index=True)  # 云实例 ID
    source: Mapped[str] = mapped_column(String(16), default="manual")  # sync | manual
    ssh_port: Mapped[int] = mapped_column(Integer, default=22)
    ssh_username: Mapped[str] = mapped_column(String(64), default="root")
    ssh_credential_encrypted: Mapped[str] = mapped_column(Text, default="")  # Fernet 加密（密码或私钥）
    credential_type: Mapped[str] = mapped_column(String(16), default="password")  # password | private_key
    os: Mapped[str] = mapped_column(String(64), default="")
    status: Mapped[str] = mapped_column(String(32), default="unknown")  # running|stopped|unknown
    remark: Mapped[str] = mapped_column(String(512), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc8_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc8_now, onupdate=utc8_now)
    services: Mapped[list["BusinessService"]] = relationship(
        secondary="server_services", back_populates="servers", lazy="selectin"
    )
    credentials: Mapped[list["ServerCredential"]] = relationship(
        back_populates="server", cascade="all, delete-orphan", lazy="selectin"
    )


class ServerCredential(Base):
    """服务器 SSH 账号凭据：一台服务器可配置多个账号（root/deploy/app）。"""

    __tablename__ = "server_credentials"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    server_id: Mapped[int] = mapped_column(ForeignKey("servers.id", ondelete="CASCADE"), index=True)
    username: Mapped[str] = mapped_column(String(64))
    credential_encrypted: Mapped[str] = mapped_column(Text, default="")  # Fernet 加密
    credential_type: Mapped[str] = mapped_column(String(16), default="password")  # password | private_key
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc8_now)

    server: Mapped["Server"] = relationship(back_populates="credentials")

class BusinessService(Base):
    __tablename__ = "business_services"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(128), index=True)
    code: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    description: Mapped[str] = mapped_column(String(512), default="")
    port: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(32), default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc8_now)

    servers: Mapped[list["Server"]] = relationship(
        secondary="server_services", back_populates="services", lazy="selectin"
    )


class ServerServiceLink(Base):
    __tablename__ = "server_services"
    __table_args__ = (UniqueConstraint("server_id", "service_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    server_id: Mapped[int] = mapped_column(ForeignKey("servers.id", ondelete="CASCADE"))
    service_id: Mapped[int] = mapped_column(ForeignKey("business_services.id", ondelete="CASCADE"))
