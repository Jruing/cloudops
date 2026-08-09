"""FastAPI 依赖注入：数据库会话、当前用户、权限校验、资源校验。"""
from collections.abc import Generator

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.user import Role, User

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """校验 JWT，返回当前用户；无效/禁用抛 401。"""
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="未登录")
    subject = decode_access_token(credentials.credentials)
    if subject is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="登录已失效")
    user = db.get(User, int(subject))
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="用户不可用")
    return user


def _user_permission_codes(user: User) -> set[str]:
    codes: set[str] = set()
    for role in user.roles:
        for perm in role.permissions:
            codes.add(perm.code)
    return codes


def require_permission(code: str):
    """工厂：校验当前用户是否拥有指定权限码。"""

    def checker(user: User = Depends(get_current_user)) -> User:
        if code not in _user_permission_codes(user):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=f"缺少权限: {code}")
        return user

    return checker


def is_admin(user: User) -> bool:
    """用户是否拥有 admin 内置角色（全放行）。"""
    return any(r.code == "admin" for r in user.roles)


def has_resource(user: User, resource_type: str, resource_id: int) -> bool:
    """判断用户是否通过其角色绑定了指定资源（服务器/业务服务）。管理员视为拥有全部。"""
    if is_admin(user):
        return True
    for role in user.roles:
        for res in role.resources:
            if res.resource_type == resource_type and res.resource_id == resource_id:
                return True
    return False


def allowed_credential_ids(db: Session, user: User, server_id: int) -> set[int]:
    """返回用户在该服务器上可用的 ServerCredential.id 集合。

    - admin → 该服务器全部凭据
    - 普通用户 → 各角色 credential_bindings 并集（任一角色允许即可用）
    - 主账号不在集合中：主账号恒可用，WebShell 用 credential_id=0 表示
    """
    from app.models.asset import ServerCredential

    if is_admin(user):
        rows = db.query(ServerCredential).filter(ServerCredential.server_id == server_id).all()
        return {c.id for c in rows}
    ids: set[int] = set()
    for role in user.roles:
        for b in role.credential_bindings:
            if b.server_id == server_id:
                ids.add(b.credential_id)
    return ids


def require_resource(resource_type: str, resource_id: int):
    """工厂：校验当前用户是否有权访问指定资源。"""

    def checker(user: User = Depends(get_current_user)) -> User:
        if not has_resource(user, resource_type, resource_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="无权访问该资源"
            )
        return user

    return checker


def user_permission_codes(user: User) -> list[str]:
    """供 /auth/me 返回权限码列表（前端按钮权限）。"""
    return sorted(_user_permission_codes(user))


def user_roles(user: User) -> list[Role]:
    return list(user.roles)
