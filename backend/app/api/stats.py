"""统计 API：首页仪表盘数据。"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, has_resource
from app.db.session import get_db
from app.models.asset import BusinessService, Server
from app.models.cloud import CloudAccount
from app.models.user import User
from app.schemas.base import ok

router = APIRouter(prefix="/api/stats", tags=["stats"])


@router.get("")
def get_stats(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """返回服务器/业务服务/云账号数量（按当前用户权限过滤）。"""
    is_admin = any(r.code == "admin" for r in user.roles)

    servers = db.query(Server).all()
    services = db.query(BusinessService).all()
    accounts = db.query(CloudAccount).all()

    if is_admin:
        server_count = len(servers)
        service_count = len(services)
    else:
        server_count = len([s for s in servers if has_resource(user, "server", s.id)])
        service_count = len([s for s in services if has_resource(user, "business_service", s.id)])

    return ok(
        {
            "server_count": server_count,
            "service_count": service_count,
            "cloud_account_count": len(accounts),
            "server_running_count": len([s for s in servers if s.status == "running"])
            if is_admin
            else 0,
        }
    )
