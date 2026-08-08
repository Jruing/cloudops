"""用户管理 API：CRUD、分配角色。"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.deps import require_permission
from app.core.security import hash_password
from app.db.session import get_db
from app.models.user import Role, User
from app.schemas.base import ok
from app.utils.time_utils import fmt_dt
from app.schemas.user import UserCreate, UserOut, UserUpdate

router = APIRouter(prefix="/api/users", tags=["users"])


def _user_out(u: User) -> dict:
    return UserOut(
        id=u.id,
        username=u.username,
        display_name=u.display_name,
        email=u.email,
        is_active=u.is_active,
        must_change_password=u.must_change_password,
        created_at=fmt_dt(u.created_at),
        roles=[{"id": r.id, "name": r.name, "code": r.code} for r in u.roles],
    ).model_dump()


@router.get("")
def list_users(
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("user:list")),
    username: str = "",
    page: int = 0,
    page_size: int = 20,
):
    """用户列表。

    - 带 page 参数：返回 {total, items} 分页结构（支持 username 过滤）
    - 不带 page：返回全量数组（兼容角色分配用户等场景）
    """
    query = db.query(User)
    if username:
        query = query.filter(User.username.like(f"%{username}%"))

    users = query.order_by(User.id).all()

    # 兼容模式：不带 page 返回全量数组
    if not page:
        return ok([_user_out(u) for u in users])

    total = len(users)
    start = (page - 1) * page_size
    items = [_user_out(u) for u in users[start : start + page_size]]
    return ok({"total": total, "items": items})


@router.post("")
def create_user(
    body: UserCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("user:create")),
):
    if db.query(User).filter(User.username == body.username).first():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="用户名已存在")
    user = User(
        username=body.username,
        password_hash=hash_password(body.password),
        display_name=body.display_name,
        email=body.email,
    )
    if body.role_ids:
        user.roles = db.query(Role).filter(Role.id.in_(body.role_ids)).all()
    db.add(user)
    db.commit()
    db.refresh(user)
    return ok(_user_out(user))


@router.put("/{user_id}")
def update_user(
    user_id: int,
    body: UserUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("user:update")),
):
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="用户不存在")
    if body.display_name is not None:
        user.display_name = body.display_name
    if body.email is not None:
        user.email = body.email
    if body.is_active is not None:
        user.is_active = body.is_active
    if body.password:
        user.password_hash = hash_password(body.password)
        user.must_change_password = False
    if body.role_ids is not None:
        user.roles = db.query(Role).filter(Role.id.in_(body.role_ids)).all()
    db.commit()
    db.refresh(user)
    return ok(_user_out(user))


@router.delete("/{user_id}")
def delete_user(
    user_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("user:delete")),
):
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="用户不存在")
    if user.username == "admin":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="不允许删除内置管理员")
    db.delete(user)
    db.commit()
    return ok(message="已删除")
