"""应用配置：通过环境变量 / .env 注入。"""
from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # 应用
    APP_NAME: str = "运维综合管理平台"
    DEBUG: bool = False

    # 数据库：开发 sqlite:///./dev.db；生产 mysql+pymysql://user:pass@mysql:3306/ops
    DATABASE_URL: str = "sqlite:///./dev.db"

    # 安全
    SECRET_KEY: str = "change-me-in-production"
    FERNET_KEY: str = ""  # 凭据加密密钥（base64）；为空时自动生成（仅开发）
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 8

    # 内置管理员（种子数据）
    ADMIN_USERNAME: str = "admin"
    ADMIN_PASSWORD: str = "admin123"

    # WebShell
    SSH_CONNECT_TIMEOUT: float = 10.0
    MAX_CONCURRENT_SESSIONS: int = 50

    # 云同步超时（秒）
    CLOUD_SYNC_TIMEOUT: float = 60.0

    # SFTP 文件管理
    SFTP_MAX_UPLOAD_SIZE: int = 500 * 1024 * 1024  # 上传上限（默认 500MB，可配置）
    SFTP_OP_TIMEOUT: float = 300.0  # 单个远端操作超时（秒），大文件场景可放宽
    SFTP_CHUNK_SIZE: int = 1024 * 1024  # 流式分块大小（1MB）


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
