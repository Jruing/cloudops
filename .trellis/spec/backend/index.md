# Backend Development Guidelines

> Best practices for backend development in this project.

---

## Overview

Backend is a **FastAPI + SQLAlchemy 2.x** service managed by **uv**. It provides the ops-platform REST API and WebSocket (WebShell) endpoints for managing cloud servers, RBAC permissions, and SSH session auditing.

**Stack**: FastAPI · SQLAlchemy 2.x (declarative) · Alembic · Pydantic v2 · python-jose (JWT) · bcrypt · cryptography (Fernet) · asyncssh · uv (env/deps)

**Environment**: Python >= 3.12, dependencies locked via `uv.lock`.

---

## Pre-Development Checklist

Before writing backend code, ensure:

- [ ] Run commands via `uv run` (e.g. `uv run uvicorn app.main:app --reload`, `uv run pytest`)
- [ ] Add new dependencies with `uv add <pkg>` (never edit `pyproject.toml` by hand for deps)
- [ ] Read `directory-structure.md` — place code in the correct layer
- [ ] Read `error-handling.md` — use the unified `{code, message, data}` response envelope
- [ ] Read `database-guidelines.md` — follow ORM/model conventions and migration flow
- [ ] Read `quality-guidelines.md` — avoid forbidden patterns
- [ ] Run `uv run pytest` before finishing

## Quality Check

Before declaring backend work done:

- [ ] `uv run pytest` passes
- [ ] New endpoints return the unified envelope `{code: 0, message, data}`
- [ ] Auth-protected endpoints use `Depends(get_current_user)` / `Depends(require_permission(...))`
- [ ] Resource-scoped endpoints enforce `has_resource(user, type, id)` for non-admin
- [ ] Secrets/credentials are encrypted via `encrypt_credential()` before storage
- [ ] Schema changes have an Alembic migration (`uv run alembic revision --autogenerate`)
- [ ] No `print()` — use structured logging if needed

---

## Guidelines Index

| Guide | Description | Status |
|-------|-------------|--------|
| [Directory Structure](./directory-structure.md) | Layer layout: core/models/schemas/api/services/db | Active |
| [Database Guidelines](./database-guidelines.md) | SQLAlchemy 2.x, SQLite/MySQL switching, Alembic | Active |
| [Error Handling](./error-handling.md) | Unified envelope, HTTPException, error matrix | Active |
| [Quality Guidelines](./quality-guidelines.md) | Forbidden patterns, code standards | Active |
| [Logging Guidelines](./logging-guidelines.md) | Log levels, what to log, secrets never logged | Active |
