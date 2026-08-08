"""云账号管理 API：CRUD、密钥加密入库、手动触发同步。"""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.deps import require_permission
from app.core.security import encrypt_credential
from app.db.session import get_db
from app.models.asset import Server
from app.models.cloud import CloudAccount
from app.models.user import User
from app.schemas.asset import (
    CloudAccountCreate,
    CloudAccountOut,
    CloudAccountUpdate,
    SyncRequest,
)
from app.schemas.base import ok

router = APIRouter(prefix="/api/clouds", tags=["clouds"])


def _account_out(a: CloudAccount) -> dict:
    return CloudAccountOut(
        id=a.id,
        provider=a.provider,
        name=a.name,
        regions=a.regions,
        enabled=a.enabled,
        last_sync_at=a.last_sync_at.isoformat() if a.last_sync_at else None,
        created_at=a.created_at.isoformat() if a.created_at else None,
    ).model_dump()


@router.get("")
def list_accounts(
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("cloud:list")),
):
    accounts = db.query(CloudAccount).order_by(CloudAccount.id).all()
    return ok([_account_out(a) for a in accounts])


@router.post("")
def create_account(
    body: CloudAccountCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("cloud:create")),
):
    account = CloudAccount(
        provider=body.provider,
        name=body.name,
        access_key_encrypted=encrypt_credential(body.access_key),
        secret_key_encrypted=encrypt_credential(body.secret_key),
        regions=body.regions,
    )
    db.add(account)
    db.commit()
    db.refresh(account)
    return ok(_account_out(account))


@router.put("/{account_id}")
def update_account(
    account_id: int,
    body: CloudAccountUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("cloud:update")),
):
    account = db.get(CloudAccount, account_id)
    if account is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="云账号不存在")
    if body.name is not None:
        account.name = body.name
    if body.access_key:
        account.access_key_encrypted = encrypt_credential(body.access_key)
    if body.secret_key:
        account.secret_key_encrypted = encrypt_credential(body.secret_key)
    if body.regions is not None:
        account.regions = body.regions
    if body.enabled is not None:
        account.enabled = body.enabled
    db.commit()
    db.refresh(account)
    return ok(_account_out(account))


@router.delete("/{account_id}")
def delete_account(
    account_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("cloud:delete")),
):
    account = db.get(CloudAccount, account_id)
    if account is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="云账号不存在")
    db.delete(account)
    db.commit()
    return ok(message="已删除")


@router.post("/{account_id}/sync-preview")
def preview_sync(
    account_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("cloud:sync")),
):
    """仅拉取云厂商实例列表（预览，不入库）。"""
    from app.services.sync.base import get_provider

    account = db.get(CloudAccount, account_id)
    if account is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="云账号不存在")
    if not account.enabled:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="云账号已禁用")
    try:
        provider = get_provider(account)
        instances = provider.fetch_instances()
    except Exception as exc:  # noqa: BLE001 - 同步失败需反馈给用户
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"同步失败: {exc}") from exc

    # 标记已在库中的实例（便于前端展示"已存在"）
    existing_ids = {
        s.instance_id
        for s in db.query(Server).filter(
            Server.cloud_provider == account.provider, Server.source == "sync"
        ).all()
    }
    result = []
    for inst in instances:
        result.append(
            {
                "instance_id": inst["instance_id"],
                "name": inst["name"],
                "ip": inst["ip"],
                "region": inst["region"],
                "status": inst["status"],
                "os": inst["os"],
                "exists": inst["instance_id"] in existing_ids,
            }
        )
    return ok(result)


@router.post("/{account_id}/sync")
def sync_account(
    account_id: int,
    body: SyncRequest | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("cloud:sync")),
):
    """手动触发云厂商实例同步（upsert 到 servers，source=sync）。

    body.instance_ids 非空时仅同步指定实例；空或缺省 = 全量同步。
    """
    from app.services.sync.base import get_provider

    account = db.get(CloudAccount, account_id)
    if account is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="云账号不存在")
    if not account.enabled:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="云账号已禁用")
    try:
        provider = get_provider(account)
        instances = provider.fetch_instances()
    except Exception as exc:  # noqa: BLE001 - 同步失败需反馈给用户
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"同步失败: {exc}") from exc

    instance_ids = (body.instance_ids if body else []) or []
    if instance_ids:
        wanted = set(instance_ids)
        instances = [inst for inst in instances if inst["instance_id"] in wanted]

    created, updated = 0, 0
    for inst in instances:
        server = (
            db.query(Server)
            .filter(
                Server.cloud_provider == account.provider,
                Server.instance_id == inst["instance_id"],
            )
            .first()
        )
        if server is None:
            server = Server(
                name=inst["name"],
                ip=inst["ip"],
                region=inst["region"],
                cloud_provider=account.provider,
                instance_id=inst["instance_id"],
                source="sync",
                status=inst["status"],
                os=inst["os"],
            )
            db.add(server)
            created += 1
        else:
            server.name = inst["name"]
            server.ip = inst["ip"] or server.ip
            server.region = inst["region"]
            server.status = inst["status"]
            server.os = inst["os"]
            updated += 1

    account.last_sync_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.commit()
    return ok({"created": created, "updated": updated, "total": len(instances)})
