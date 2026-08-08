"""安全工具：密码哈希、JWT 签发/校验、凭据 Fernet 加解密。"""
from datetime import datetime, timedelta, timezone
from pathlib import Path

import bcrypt
from cryptography.fernet import Fernet
from jose import JWTError, jwt

from app.core.config import settings

# ── 密码哈希（bcrypt）──────────────────────────────────────────────────


def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode("utf-8")[:72], bcrypt.gensalt()).decode()


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode("utf-8")[:72], hashed.encode())
    except ValueError:
        return False

# ── JWT ──────────────────────────────────────────────────────────────


def create_access_token(subject: str | int, expires_minutes: int | None = None) -> str:
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=expires_minutes or settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )
    payload = {"sub": str(subject), "exp": expire}
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> str | None:
    """返回 subject（用户 ID 字符串）；无效/过期返回 None。"""
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
        return payload.get("sub")
    except JWTError:
        return None


# ── 凭据加解密（Fernet）──────────────────────────────────────────────


_dev_key_file = Path(__file__).resolve().parent.parent.parent / ".dev_fernet.key"
_dev_fernet: Fernet | None = None


def _fernet() -> Fernet:
    """返回 Fernet 实例。

    - 生产：使用 settings.FERNET_KEY（base64），未配置会抛错，避免密钥漂移。
    - 开发：FERNET_KEY 为空时从本地 .dev_fernet.key 文件加载/生成，保证
      同一数据库在多次进程重启间可解密（每次生成新密钥会导致已存凭据无法解密）。
    """
    global _dev_fernet
    key = settings.FERNET_KEY
    if key:
        return Fernet(key.encode())
    if _dev_fernet is None:
        if _dev_key_file.exists():
            _dev_fernet = Fernet(_dev_key_file.read_text(encoding="utf-8").strip().encode())
        else:
            raw_key = Fernet.generate_key()
            _dev_fernet = Fernet(raw_key)
            _dev_key_file.write_text(raw_key.decode(), encoding="utf-8")
    return _dev_fernet


def encrypt_credential(plain: str) -> str:
    return _fernet().encrypt(plain.encode()).decode()


def decrypt_credential(token: str) -> str:
    return _fernet().decrypt(token.encode()).decode()
