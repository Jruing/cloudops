"""安全工具：密码哈希、JWT 签发/校验、凭据 Fernet 加解密。"""
from datetime import datetime, timedelta, timezone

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


def _fernet() -> Fernet:
    key = settings.FERNET_KEY
    if not key:
        # 开发模式：自动生成密钥（每次启动变化，仅用于无密钥的本地环境）
        return Fernet(Fernet.generate_key())
    return Fernet(key.encode())


def encrypt_credential(plain: str) -> str:
    return _fernet().encrypt(plain.encode()).decode()


def decrypt_credential(token: str) -> str:
    return _fernet().decrypt(token.encode()).decode()
