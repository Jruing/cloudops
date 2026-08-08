# Backend Database Guidelines

> ORM, migrations, query patterns, naming conventions.

---

## ORM: SQLAlchemy 2.x Declarative

All models inherit from `Base` in `app/db/session.py` and use **Mapped / mapped_column** style (not the legacy `Column`).

```python
class Server(Base):
    __tablename__ = "servers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(128), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())
```

Rules:

- `id: Mapped[int] = mapped_column(Integer, primary_key=True)` on every table.
- `server_default=func.now()` for created_at; `onupdate=func.now()` for updated_at.
- Index hot query columns (`username`, `ip`, `instance_id`, `code`).
- Relationships use `lazy="selectin"` to avoid N+1 on the small MVP data set; revisit for large tables.
- Many-to-many link tables (`user_roles`, `role_permissions`, `server_services`) are explicit classes with `UniqueConstraint` + `ondelete="CASCADE"` FKs.

## Database Switching (SQLite dev / MySQL prod)

- `DATABASE_URL` env var (declared in `app/core/config.py`) selects the engine — never hardcode a URL in code.
- `app/db/session.py` `_make_engine()`:
  - SQLite → `connect_args={"check_same_thread": False}`
  - MySQL → `pool_size=10, max_overflow=20, pool_pre_ping=True`
- `connect_args` for SQLite is mandatory (FastAPI serves requests on multiple threads).

## Migrations (Alembic)

```bash
uv run alembic revision --autogenerate -m "describe change"   # generate
uv run alembic upgrade head                                    # apply
uv run alembic downgrade -1                                    # rollback
```

- `alembic/env.py` imports `app.models` (registers all tables) and sets `target_metadata = Base.metadata`.
- `config.set_main_option("sqlalchemy.url", settings.DATABASE_URL)` — migrations follow the same env-driven URL.
- Run a migration for **every schema change**; never rely on `create_all` in production (that's dev seed only).

## Seeding (`app/db/init_db.py`)

- `init_db()` → `Base.metadata.create_all` (dev only, idempotent).
- `seed_data(db)` inserts, guarded by existence checks (idempotent, safe to re-run):
  - `BUILTIN_PERMISSIONS` list of `(code, name, type)` tuples; type ∈ `menu | button | api`.
  - Built-in roles: `admin` (all permissions), `ops` (limited view + webshell + audit).
  - Built-in admin user from `settings.ADMIN_USERNAME/PASSWORD` with `must_change_password=True`.
- **Permission codes use `domain:action`** (e.g. `server:create`, `webshell:connect`, `cloud:sync`).

## Naming Conventions

| Item | Convention | Example |
|------|-----------|---------|
| Table name | snake_case plural | `business_services` |
| Model class | PascalCase singular | `BusinessService` |
| FK column | `<target>_id` | `server_id`, `role_id` |
| Encrypted secret column | `<name>_encrypted` | `ssh_credential_encrypted`, `access_key_encrypted` |
| Enum-like string column | snake_case values with comment | `cloud_provider` ∈ {aliyun, tencent, aws, manual} |
| Resource type discriminator | snake_case | `resource_type` ∈ {server, business_service} |
