"""角色管理 API：CRUD、角色-权限绑定、角色-资源绑定、角色-账号绑定。"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.deps import require_permission
from app.db.session import get_db
from app.models.asset import Server, ServerCredential
from app.models.user import Permission, Role, RoleCredentialBinding, RoleResource, User
from app.schemas.base import ok
from app.schemas.user import (
    RoleBindCredentials,
    RoleBindPermissions,
    RoleBindResources,
    RoleCreate,
    RoleOut,
    RoleUpdate,
)

router = APIRouter(prefix="/api/roles", tags=["roles"])


def _role_out(r: Role) -> dict:
    return RoleOut(
        id=r.id,
        name=r.name,
        code=r.code,
        description=r.description,
        is_builtin=r.is_builtin,
        permissions=[{"id": p.id, "code": p.code, "name": p.name, "type": p.type} for p in r.permissions],
        resources=[
            {"resource_type": res.resource_type, "resource_id": res.resource_id}
            for res in r.resources
        ],
        credential_bindings=[
            {"server_id": b.server_id, "credential_id": b.credential_id}
            for b in r.credential_bindings
        ],
    ).model_dump()


@router.get("")
def list_roles(
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("role:list")),
    name: str = "",
    page: int = 0,
    page_size: int = 20,
):
    """角色列表。

    - 带 page 参数：返回 {total, items} 分页结构（支持 name 过滤）
    - 不带 page：返回全量数组（兼容用户/角色分配下拉等场景）
    """
    query = db.query(Role)
    if name:
        query = query.filter(Role.name.like(f"%{name}%"))

    roles = query.order_by(Role.id).all()

    # 兼容模式：不带 page 返回全量数组
    if not page:
        return ok([_role_out(r) for r in roles])

    total = len(roles)
    start = (page - 1) * page_size
    items = [_role_out(r) for r in roles[start : start + page_size]]
    return ok({"total": total, "items": items})


@router.post("")
def create_role(
    body: RoleCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("role:create")),
):
    if db.query(Role).filter(Role.code == body.code).first():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="角色编码已存在")
    role = Role(name=body.name, code=body.code, description=body.description)
    db.add(role)
    db.commit()
    db.refresh(role)
    return ok(_role_out(role))


@router.put("/{role_id}")
def update_role(
    role_id: int,
    body: RoleUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("role:update")),
):
    role = db.get(Role, role_id)
    if role is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="角色不存在")
    if body.name is not None:
        role.name = body.name
    if body.description is not None:
        role.description = body.description
    db.commit()
    db.refresh(role)
    return ok(_role_out(role))


@router.delete("/{role_id}")
def delete_role(
    role_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("role:delete")),
):
    role = db.get(Role, role_id)
    if role is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="角色不存在")
    if role.is_builtin:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="不允许删除内置角色")
    db.delete(role)
    db.commit()
    return ok(message="已删除")


@router.put("/{role_id}/permissions")
def bind_permissions(
    role_id: int,
    body: RoleBindPermissions,
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("role:bind-permission")),
):
    role = db.get(Role, role_id)
    if role is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="角色不存在")
    role.permissions = db.query(Permission).filter(Permission.id.in_(body.permission_ids)).all()
    db.commit()
    db.refresh(role)
    return ok(_role_out(role))


@router.put("/{role_id}/resources")
def bind_resources(
    role_id: int,
    body: RoleBindResources,
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("role:bind-resource")),
):
    if body.resource_type not in ("server", "business_service"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="resource_type 无效")
    role = db.get(Role, role_id)
    if role is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="角色不存在")
    # 重建该类型的资源绑定
    db.query(RoleResource).filter(
        RoleResource.role_id == role_id,
        RoleResource.resource_type == body.resource_type,
    ).delete()
    for rid in body.resource_ids:
        db.add(RoleResource(role_id=role_id, resource_type=body.resource_type, resource_id=rid))
    db.commit()
    db.refresh(role)
    return ok(_role_out(role))


@router.put("/{role_id}/credentials")
def bind_credentials(
    role_id: int,
    body: RoleBindCredentials,
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("role:bind-credential")),
):
    """重建式绑定角色在指定服务器上可用的 SSH 账号（ServerCredential）。

    请求体：{"bindings": [{"server_id": 1, "credential_ids": [10, 11]}, ...]}
    主账号（servers.ssh_username）恒可用，无需（也不能）在此绑定。
    """
    role = db.get(Role, role_id)
    if role is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="角色不存在")

    new_bindings: list[RoleCredentialBinding] = []
    seen: set[tuple[int, int]] = set()
    for item in body.bindings:
        server = db.get(Server, item.server_id)
        if server is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"服务器不存在: {item.server_id}")
        for cred_id in item.credential_ids:
            cred = db.get(ServerCredential, cred_id)
            if cred is None or cred.server_id != item.server_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"凭据不存在或不属于该服务器: {cred_id}",
                )
            key = (item.server_id, cred_id)
            if key in seen:
                continue  # 去重
            seen.add(key)
            new_bindings.append(
                RoleCredentialBinding(role_id=role_id, server_id=item.server_id, credential_id=cred_id)
            )

    # 重建式：先删该角色全部账号绑定，再写入
    db.query(RoleCredentialBinding).filter(RoleCredentialBinding.role_id == role_id).delete()
    db.add_all(new_bindings)
    db.commit()
    db.refresh(role)
    return ok(_role_out(role))


@router.get("/permissions")
def list_permissions(
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("role:list")),
):
    perms = db.query(Permission).order_by(Permission.id).all()
    return ok([{"id": p.id, "code": p.code, "name": p.name, "type": p.type} for p in perms])
