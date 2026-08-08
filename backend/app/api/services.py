"""业务服务管理 API：CRUD + 与服务器关联。"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, has_resource, require_permission
from app.db.session import get_db
from app.models.asset import BusinessService, Server
from app.models.user import User
from app.schemas.asset import ServiceCreate, ServiceOut, ServiceUpdate
from app.schemas.base import ok
from app.utils.time_utils import fmt_dt

router = APIRouter(prefix="/api/services", tags=["services"])


def _service_out(s: BusinessService) -> dict:
    return ServiceOut(
        id=s.id,
        name=s.name,
        code=s.code,
        description=s.description,
        port=s.port,
        status=s.status,
        created_at=fmt_dt(s.created_at),
        servers=[{"id": sv.id, "name": sv.name, "ip": sv.ip} for sv in s.servers],
    ).model_dump()


@router.get("")
def list_services(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    name: str = "",
    status: str = "",
    page: int = 0,
    page_size: int = 20,
):
    """业务服务列表。

    - 带 page 参数：返回 {total, items} 分页结构（支持 name/status 过滤）
    - 不带 page：返回全量数组（兼容服务器录入对话框的关联服务下拉）
    """
    query = db.query(BusinessService)
    if name:
        query = query.filter(BusinessService.name.like(f"%{name}%"))
    if status:
        query = query.filter(BusinessService.status == status)

    services = query.order_by(BusinessService.id).all()

    # 权限过滤：管理员全部，普通用户只看绑定的
    if any(r.code == "admin" for r in user.roles):
        result = services
    else:
        result = [s for s in services if has_resource(user, "business_service", s.id)]

    # 兼容模式：不带 page 返回全量数组
    if not page:
        return ok([_service_out(s) for s in result])

    total = len(result)
    start = (page - 1) * page_size
    items = [_service_out(s) for s in result[start : start + page_size]]
    return ok({"total": total, "items": items})


@router.post("")
def create_service(
    body: ServiceCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("service:create")),
):
    if db.query(BusinessService).filter(BusinessService.code == body.code).first():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="服务编码已存在")
    service = BusinessService(
        name=body.name, code=body.code, description=body.description, port=body.port, status=body.status
    )
    db.add(service)
    db.commit()
    db.refresh(service)
    return ok(_service_out(service))


@router.put("/{service_id}")
def update_service(
    service_id: int,
    body: ServiceUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("service:update")),
):
    service = db.get(BusinessService, service_id)
    if service is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="服务不存在")
    for field in ("name", "description", "port", "status"):
        val = getattr(body, field)
        if val is not None:
            setattr(service, field, val)
    db.commit()
    db.refresh(service)
    return ok(_service_out(service))


@router.delete("/{service_id}")
def delete_service(
    service_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("service:delete")),
):
    service = db.get(BusinessService, service_id)
    if service is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="服务不存在")
    db.delete(service)
    db.commit()
    return ok(message="已删除")


@router.put("/{service_id}/servers")
def bind_servers(
    service_id: int,
    server_ids: list[int],
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("service:update")),
):
    service = db.get(BusinessService, service_id)
    if service is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="服务不存在")
    service.servers = db.query(Server).filter(Server.id.in_(server_ids)).all()
    db.commit()
    db.refresh(service)
    return ok(_service_out(service))
