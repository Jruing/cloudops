"""云账号模型：CloudAccount（各云 API 密钥，Fernet 加密存储）。"""
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base
from app.utils.time_utils import utc8_now


class CloudAccount(Base):
    __tablename__ = "cloud_accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    provider: Mapped[str] = mapped_column(String(32), index=True)  # aliyun | tencent | aws
    name: Mapped[str] = mapped_column(String(128))
    access_key_encrypted: Mapped[str] = mapped_column(String(1024), default="")
    secret_key_encrypted: Mapped[str] = mapped_column(String(1024), default="")
    regions: Mapped[str] = mapped_column(String(512), default="")  # 逗号分隔
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    last_sync_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc8_now)
