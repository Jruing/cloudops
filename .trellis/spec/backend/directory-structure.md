# Backend Directory Structure

> How backend code is organized in this project.

---

## Overview

The backend follows a **layered architecture** under `backend/app/`. Each layer has a strict responsibility; code must be placed in the correct layer. Dependencies flow one way: `api → services → models/db`, `schemas` are shared.

## Layout

```
backend/
├── app/
│   ├── main.py                 # FastAPI entry: router registration, CORS, lifespan (init_db + seed_data)
│   ├── core/                   # Cross-cutting: config, security, auth dependencies
│   │   ├── config.py           # Pydantic Settings — ALL env vars declared here
│   │   ├── security.py         # hash_password / verify_password, JWT create/decode, Fernet encrypt/decrypt
│   │   └── deps.py             # get_db? No — get_db lives in db/session.py. Here: get_current_user, require_permission, require_resource, has_resource
│   ├── models/                 # SQLAlchemy ORM models ONLY (no business logic)
│   │   ├── user.py             # User, Role, Permission, UserRole, RolePermission, RoleResource
│   │   ├── asset.py            # Server, BusinessService, ServerServiceLink
│   │   ├── cloud.py            # CloudAccount
│   │   ├── webshell.py         # WebShellSession, CommandLog, SessionRecording
│   │   └── sftp.py             # FileTransferLog（SFTP 上传/下载审计）
│   ├── schemas/                # Pydantic v2 request/response models (no ORM imports in API layer beyond typing)
│   │   ├── base.py             # ApiResponse[T] envelope + ok() helper + Page[T]
│   │   ├── auth.py             # LoginRequest, TokenResponse, ChangePasswordRequest, MeOut
│   │   ├── user.py             # UserCreate/Update/Out, RoleCreate/Update/Out, RoleBind*
│   │   └── asset.py            # ServerCreate/Update/Out, ServiceCreate/Update/Out, CloudAccount*
│   ├── api/                    # Route handlers ONLY — thin, delegate to services or direct ORM for simple CRUD
│   │   ├── auth.py             # POST /api/auth/login, GET /api/auth/me, PUT /api/auth/password
│   │   ├── users.py            # /api/users CRUD + role assignment
│   │   ├── roles.py            # /api/roles CRUD + bind-permissions + bind-resources + GET /api/roles/permissions
│   │   ├── servers.py          # /api/servers CRUD + credential binding
│   │   ├── services.py         # /api/services CRUD + bind servers
│   │   ├── clouds.py           # /api/clouds CRUD + POST /{id}/sync
│   │   ├── webshell.py         # WebSocket /api/webshell/connect + audit REST (sessions/commands/recording)
│   │   └── sftp.py             # /api/sftp list/upload/download/logs（SFTP 文件管理）
│   ├── services/               # Business logic layer
│   │   ├── ssh_proxy.py        # asyncssh connection, CommandAuditor, RecordingWriter, session slots
│   │   ├── sftp_service.py     # SFTP list/upload/download、路径规范化、FileTransferLog 审计
│   │   └── sync/               # Cloud sync providers
│   │       ├── base.py         # CloudSyncProvider ABC + get_provider() factory
│   │       ├── aliyun.py       # AliyunProvider (alibabacloud SDK)
│   │       ├── tencent.py      # TencentProvider (tencentcloud SDK)
│   │       └── aws.py          # AWSProvider (boto3)
│   ├── db/
│   │   ├── session.py          # Base (DeclarativeBase), engine factory, SessionLocal, get_db dependency
│   │   └── init_db.py          # init_db() create_all + seed_data() (permissions, roles, admin)
│   └── utils/                  # Shared helpers (currently empty — add here, not in api/)
├── alembic/                    # Migrations (autogenerate against app.models)
├── tests/                      # pytest suite (conftest.py, test_auth.py, test_assets.py)
├── pyproject.toml + uv.lock    # uv-managed deps (add via `uv add`)
└── Dockerfile                  # python:3.12-slim + uv sync --frozen
```

## Placement Rules

| What | Goes in | Never in |
|------|---------|----------|
| ORM classes / columns | `models/*.py` | `api/`, `schemas/` |
| Pydantic request/response | `schemas/*.py` | `models/` |
| HTTP route + auth deps | `api/*.py` | `services/` |
| Business logic (sync, ssh proxy, audit) | `services/*.py` | `api/` (keep handlers thin) |
| Env var reading | `core/config.py` only | anywhere else |
| JWT/password/encryption helpers | `core/security.py` | inline in routes |
| Auth dependencies | `core/deps.py` | inline per-route |

## Routing Conventions

- Every router declares its own prefix: `router = APIRouter(prefix="/api/servers", tags=["servers"])`
- Routers are registered in `app/main.py` via `app.include_router(x.router)` — no manual path joins
- **Route order matters**: static paths (e.g. `GET /api/roles/permissions`) must be declared BEFORE parameterized paths (`/{role_id}`) when the same HTTP method is used — otherwise the parameter path swallows the static one.
- Endpoint names: `list_x` (GET collection), `get_x` (GET one), `create_x` (POST), `update_x` (PUT), `delete_x` (DELETE), `bind_x` (PUT sub-resource).
