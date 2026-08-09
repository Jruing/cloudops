"""服务器管理 API：CRUD（手动录入）、SSH 凭据绑定、权限过滤。"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.deps import (
    allowed_credential_ids,
    get_current_user,
    has_resource,
    is_admin,
    require_permission,
)
from app.core.security import encrypt_credential
from app.db.session import get_db
from app.models.asset import BusinessService, Server, ServerCredential
from app.models.user import User
from app.schemas.asset import (
    CredentialCreate,
    CredentialOut,
    CredentialUpdate,
    ServerCreate,
    ServerOut,
    ServerUpdate,
)
from app.schemas.base import ok
from app.utils.time_utils import fmt_dt

router = APIRouter(prefix="/api/servers", tags=["servers"])


def _server_out(s: Server, user: User | None = None, db: Session | None = None) -> dict:
    """序列化服务器；非管理员时 credentials 按角色允许集合过滤。"""
    creds = s.credentials
    if user is not None and db is not None and not is_admin(user):
        allowed = allowed_credential_ids(db, user, s.id)
        creds = [c for c in creds if c.id in allowed]
    return ServerOut(
        id=s.id,
        name=s.name,
        ip=s.ip,
        region=s.region,
        cloud_provider=s.cloud_provider,
        instance_id=s.instance_id,
        source=s.source,
        ssh_port=s.ssh_port,
        ssh_username=s.ssh_username,
        has_credential=bool(s.ssh_credential_encrypted),
        credential_type=s.credential_type,
        os=s.os,
        status=s.status,
        remark=s.remark,
        created_at=fmt_dt(s.created_at),
        services=[{"id": sv.id, "name": sv.name, "code": sv.code} for sv in s.services],
        credentials=[
            {
                "id": c.id,
                "username": c.username,
                "credential_type": c.credential_type,
                "has_credential": bool(c.credential_encrypted),
                "is_default": c.is_default,
                "created_at": fmt_dt(c.created_at),
            }
            for c in creds
        ],
    ).model_dump()


def _apply_credential(s: Server, body) -> None:
    """将请求中的明文凭据加密入库；未提供则保持不变。"""
    if body.ssh_password:
        s.ssh_credential_encrypted = encrypt_credential(body.ssh_password)
        s.credential_type = "password"
    elif body.ssh_private_key:
        s.ssh_credential_encrypted = encrypt_credential(body.ssh_private_key)
        s.credential_type = "private_key"


@router.get("")
def list_servers(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    ip: str = "",
    cloud_provider: str = "",
    source: str = "",
    status: str = "",
    page: int = 0,
    page_size: int = 20,
):
    """服务器列表。

    - 带 page 参数：返回 {total, items} 分页结构（支持 ip/cloud_provider/source/status 过滤）
    - 不带 page：返回全量数组（兼容角色/服务绑定的下拉选择）
    """
    query = db.query(Server)
    if ip:
        query = query.filter(Server.ip.like(f"%{ip}%"))
    if cloud_provider:
        query = query.filter(Server.cloud_provider == cloud_provider)
    if source:
        query = query.filter(Server.source == source)
    if status:
        query = query.filter(Server.status == status)

    servers = query.order_by(Server.id).all()

    # 权限过滤：管理员全部，普通用户只看绑定的
    if is_admin(user):
        result = servers
    else:
        result = [s for s in servers if has_resource(user, "server", s.id)]

    # 兼容模式：不带 page 返回全量数组
    if not page:
        return ok([_server_out(s, user, db) for s in result])

    total = len(result)
    start = (page - 1) * page_size
    items = [_server_out(s, user, db) for s in result[start : start + page_size]]
    return ok({"total": total, "items": items})


@router.get("/{server_id}")
def get_server(
    server_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    server = db.get(Server, server_id)
    if server is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="服务器不存在")
    if not has_resource(user, "server", server_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无权访问该服务器")
    return ok(_server_out(server, user, db))


@router.post("")
def create_server(
    body: ServerCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_permission("server:create")),
):
    server = Server(
        name=body.name,
        ip=body.ip,
        region=body.region,
        cloud_provider=body.cloud_provider,
        source="manual",
        ssh_port=body.ssh_port,
        ssh_username=body.ssh_username,
        os=body.os,
        status=body.status,
        remark=body.remark,
    )
    _apply_credential(server, body)
    if body.service_ids:
        server.services = db.query(BusinessService).filter(BusinessService.id.in_(body.service_ids)).all()
    db.add(server)
    db.commit()
    db.refresh(server)
    return ok(_server_out(server, user, db))


@router.put("/{server_id}")
def update_server(
    server_id: int,
    body: ServerUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_permission("server:update")),
):
    server = db.get(Server, server_id)
    if server is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="服务器不存在")
    for field in ("name", "ip", "region", "ssh_port", "ssh_username", "os", "status", "remark"):
        val = getattr(body, field)
        if val is not None:
            setattr(server, field, val)
    _apply_credential(server, body)
    if body.service_ids is not None:
        server.services = db.query(BusinessService).filter(BusinessService.id.in_(body.service_ids)).all()
    db.commit()
    db.refresh(server)
    return ok(_server_out(server, user, db))


@router.delete("/{server_id}")
def delete_server(
    server_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("server:delete")),
):
    server = db.get(Server, server_id)
    if server is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="服务器不存在")
    db.delete(server)
    db.commit()
    return ok(message="已删除")


# ── SSH 账号凭据管理 ─────────────────────────────────────────────────


def _cred_out(c: ServerCredential) -> dict:
    return CredentialOut(
        id=c.id,
        username=c.username,
        credential_type=c.credential_type,
        has_credential=bool(c.credential_encrypted),
        is_default=c.is_default,
        created_at=fmt_dt(c.created_at),
    ).model_dump()


def _get_server_or_404(db: Session, server_id: int) -> Server:
    server = db.get(Server, server_id)
    if server is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="服务器不存在")
    return server


@router.get("/{server_id}/credentials")
def list_credentials(
    server_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_permission("server:list")),
):
    """服务器账号列表：管理员返回全部；普通用户只返回角色允许的账号。"""
    server = _get_server_or_404(db, server_id)
    if not has_resource(user, "server", server_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无权访问该服务器")
    allowed = allowed_credential_ids(db, user, server_id)
    creds = [c for c in server.credentials if c.id in allowed]
    return ok([_cred_out(c) for c in creds])


@router.post("/{server_id}/credentials")
def create_credential(
    server_id: int,
    body: CredentialCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("server:update")),
):
    server = _get_server_or_404(db, server_id)
    if body.password and body.private_key:
        raise HTTPException(status_code=400, detail="密码与私钥只能提供一种")
    if not body.password and not body.private_key:
        raise HTTPException(status_code=400, detail="请提供密码或私钥")
    cred = ServerCredential(
        server_id=server.id,
        username=body.username,
        credential_type="private_key" if body.private_key else "password",
        is_default=body.is_default,
    )
    _apply_cred_to(cred, body)
    if body.is_default:
        _clear_defaults(db, server.id)
    db.add(cred)
    db.commit()
    db.refresh(cred)
    return ok(_cred_out(cred))


@router.put("/{server_id}/credentials/{cred_id}")
def update_credential(
    server_id: int,
    cred_id: int,
    body: CredentialUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("server:update")),
):
    server = _get_server_or_404(db, server_id)
    cred = db.get(ServerCredential, cred_id)
    if cred is None or cred.server_id != server.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="凭据不存在")
    if body.username is not None:
        cred.username = body.username
    if body.password:
        cred.credential_encrypted = encrypt_credential(body.password)
        cred.credential_type = "password"
    elif body.private_key:
        cred.credential_encrypted = encrypt_credential(body.private_key)
        cred.credential_type = "private_key"
    if body.is_default is not None:
        if body.is_default:
            _clear_defaults(db, server.id)
        cred.is_default = body.is_default
    db.commit()
    db.refresh(cred)
    return ok(_cred_out(cred))


@router.delete("/{server_id}/credentials/{cred_id}")
def delete_credential(
    server_id: int,
    cred_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("server:update")),
):
    server = _get_server_or_404(db, server_id)
    cred = db.get(ServerCredential, cred_id)
    if cred is None or cred.server_id != server.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="凭据不存在")
    db.delete(cred)
    db.commit()
    return ok(message="已删除")


def _apply_cred_to(cred: ServerCredential, body) -> None:
    """将请求明文凭据加密写入凭据对象。"""
    if body.private_key:
        cred.credential_encrypted = encrypt_credential(body.private_key)
        cred.credential_type = "private_key"
    elif body.password:
        cred.credential_encrypted = encrypt_credential(body.password)
        cred.credential_type = "password"


def _clear_defaults(db: Session, server_id: int) -> None:
    """清除该服务器所有账号的默认标记（设新默认前调用）。"""
    for c in db.query(ServerCredential).filter(ServerCredential.server_id == server_id).all():
        c.is_default = False
