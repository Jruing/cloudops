"""认证 API：登录、当前用户信息、修改密码。"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, user_permission_codes
from app.core.security import create_access_token, hash_password, verify_password
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    MeOut,
    TokenResponse,
    UserOut,
)
from app.schemas.base import ok

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login")
def login(body: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == body.username).first()
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="用户名或密码错误")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="账号已禁用")
    token = create_access_token(user.id)
    return ok({"access_token": token, "token_type": "bearer"})


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return ok(
        MeOut(
            user=UserOut(
                id=user.id,
                username=user.username,
                display_name=user.display_name,
                email=user.email,
                is_active=user.is_active,
                must_change_password=user.must_change_password,
                roles=[r.code for r in user.roles],
            ),
            permissions=user_permission_codes(user),
            menus=["server", "service", "user", "role", "cloud", "audit"],
        ).model_dump()
    )


@router.put("/password")
def change_password(
    body: ChangePasswordRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(body.old_password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="原密码错误")
    user.password_hash = hash_password(body.new_password)
    user.must_change_password = False
    db.commit()
    return ok(message="密码已修改")
