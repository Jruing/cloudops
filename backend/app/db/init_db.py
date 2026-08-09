"""建表与种子数据：内置角色、权限项、管理员账号。"""
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.models.user import Permission, Role, User
from app.db.session import Base, engine

# 内置权限项（menu / button / api）
BUILTIN_PERMISSIONS: list[tuple[str, str, str]] = [
    # 菜单
    ("menu:server", "服务器菜单", "menu"),
    ("menu:service", "业务服务菜单", "menu"),
    ("menu:user", "用户管理菜单", "menu"),
    ("menu:role", "角色管理菜单", "menu"),
    ("menu:cloud", "云账号菜单", "menu"),
    ("menu:audit", "审计菜单", "menu"),
    # 服务器
    ("server:list", "服务器列表", "api"),
    ("server:create", "创建服务器", "button"),
    ("server:update", "编辑服务器", "button"),
    ("server:delete", "删除服务器", "button"),
    ("server:sync", "云同步", "button"),
    ("webshell:connect", "WebShell 连接", "button"),
    # 业务服务
    ("service:list", "服务列表", "api"),
    ("service:create", "创建服务", "button"),
    ("service:update", "编辑服务", "button"),
    ("service:delete", "删除服务", "button"),
    # 用户
    ("user:list", "用户列表", "api"),
    ("user:create", "创建用户", "button"),
    ("user:update", "编辑用户", "button"),
    ("user:delete", "删除用户", "button"),
    # 角色
    ("role:list", "角色列表", "api"),
    ("role:create", "创建角色", "button"),
    ("role:update", "编辑角色", "button"),
    ("role:delete", "删除角色", "button"),
    ("role:bind-permission", "绑定权限", "button"),
    ("role:bind-resource", "绑定资源", "button"),
    ("role:bind-credential", "绑定账号权限", "button"),
    # 云账号
    ("cloud:list", "云账号列表", "api"),
    ("cloud:create", "创建云账号", "button"),
    ("cloud:update", "编辑云账号", "button"),
    ("cloud:delete", "删除云账号", "button"),
    ("cloud:sync", "触发同步", "button"),
    # 审计
    ("audit:view", "查看审计", "api"),
    ("audit:delete", "删除审计", "button"),
]


def init_db() -> None:
    """创建所有表（幂等）并填充种子数据。"""
    import app.models  # noqa: F401 - 注册所有模型

    Base.metadata.create_all(bind=engine)


def seed_data(db: Session) -> None:
    """填充种子数据：权限、角色、管理员。已有则跳过。"""
    # 权限
    perm_map: dict[str, Permission] = {}
    for code, name, ptype in BUILTIN_PERMISSIONS:
        perm = db.query(Permission).filter(Permission.code == code).first()
        if perm is None:
            perm = Permission(code=code, name=name, type=ptype)
            db.add(perm)
        perm_map[code] = perm
    db.commit()

    # 内置角色：管理员（全部权限）
    admin_role = db.query(Role).filter(Role.code == "admin").first()
    if admin_role is None:
        admin_role = Role(name="管理员", code="admin", description="拥有全部权限", is_builtin=True)
        db.add(admin_role)
        db.flush()
    admin_role.permissions = list(perm_map.values())

    # 内置角色：运维（基础查看 + WebShell，资源需另行绑定）
    ops_role = db.query(Role).filter(Role.code == "ops").first()
    if ops_role is None:
        ops_role = Role(name="运维", code="ops", description="按绑定资源授权（服务器/业务服务）", is_builtin=True)
        db.add(ops_role)
        db.flush()
    ops_codes = [
        "menu:server", "menu:service", "menu:audit",
        "server:list", "service:list", "webshell:connect", "audit:view",
    ]
    ops_role.permissions = [perm_map[c] for c in ops_codes if c in perm_map]

    db.commit()

    # 内置管理员账号
    admin = db.query(User).filter(User.username == settings.ADMIN_USERNAME).first()
    if admin is None:
        admin = User(
            username=settings.ADMIN_USERNAME,
            password_hash=hash_password(settings.ADMIN_PASSWORD),
            display_name="系统管理员",
            must_change_password=True,
        )
        admin.roles = [admin_role]
        db.add(admin)
        db.commit()
