# Backend Quality Guidelines

> Code standards, forbidden patterns.

---

## Code Standards

- **Python 3.12+**, type hints on every function signature (`def list_users(...) -> list[dict]`).
- Use `Mapped[...]` / `mapped_column` in models; Pydantic v2 `model_dump()` / `model_validate()` (never deprecated `.dict()` / `.parse_obj()`).
- Keep API handlers thin: query/serialize inline for simple CRUD, but move anything with logic to `services/`.
- DB sessions come from `Depends(get_db)`; commit explicitly after mutation. WebSocket handlers use `SessionLocal()` directly (no request-scoped dependency).
- Comments in Chinese for user-facing messages, English for code comments where the codebase already uses them — keep consistent per file.

## Forbidden Patterns

| Pattern | Why it's bad | Instead |
|---------|-------------|---------|
| `print()` for logging | No levels, no structured output, pollutes stdout | structured logging or FastAPI logging |
| Hardcoded secrets/URLs in code | Leaks credentials, breaks env-based switching | `core/config.py` Settings + env vars |
| Storing plaintext passwords/credentials | Trivial breach | `hash_password()` (bcrypt) / `encrypt_credential()` (Fernet) |
| Returning raw ORM objects from routes | Leaks internals (e.g. `password_hash`, encrypted creds) | Pydantic Out schemas, build dicts explicitly |
| `db.query(...).all()` then filter in Python for authz on large sets | N+1 / memory blowup | DB-side join/filter, or keep for MVP-small sets only |
| Catching `Exception: pass` without comment | Swallows real errors silently | narrow except + log + re-raise or explicit noqa comment |
| Using `datetime.now()` for created_at | Timezone inconsistency | `server_default=func.now()` or timezone-aware |
| Adding deps by hand-editing pyproject.toml | Lockfile drift, missing sync | `uv add <pkg>` |
| passlib + bcrypt | passlib is unmaintained and breaks with bcrypt>=4.1 (`password cannot be longer than 72 bytes` on startup) | use `bcrypt` directly (`hashpw`/`checkpw`) |

## Common Mistakes

### 1. Route shadowing (static vs parameterized paths)

**Symptom**: `GET /api/roles/permissions` returns 422 instead of the permission list.

**Cause**: `/{role_id}` was declared before `/permissions` for the same method — the parameter route matched first and tried to coerce `"permissions"` to int.

**Fix**: declare static sub-paths before parameterized ones:

```python
@router.get("/permissions")   # FIRST
...
@router.get("/{role_id}")     # THEN
```

**Prevention**: always put static route segments above `/{param}` routes in the same router file.

### 2. uv build failure after `uv init`

**Symptom**: `uv add` fails with `Expected a Python module at: src/...`.

**Cause**: `uv init` scaffolds a src-layout package with `uv_build` backend; this project uses a top-level `app/` layout that isn't a package.

**Fix**: switch build backend to setuptools with empty package list:

```toml
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[tool.setuptools]
packages = []
```

### 3. Windows paths with backslashes in Python strings

**Symptom**: `SyntaxError: (unicode error) 'unicodeescape' codec can't decode bytes`.

**Cause**: `"C:\Users\..."` inside a string literal — `\U` is an invalid escape.

**Fix**: use forward slashes (`"C:/Users/..."`) or raw strings.

### 4. Fernet key rotation

**Symptom**: after restarting with a new `FERNET_KEY`, previously stored SSH credentials fail to decrypt (WebShell connect errors).

**Cause**: Fernet is symmetric — stored ciphertext was encrypted with the old key.

**Fix**: treat `FERNET_KEY` as permanent for the DB lifetime; generate once, store in `.env`, never rotate casually. `settings.FERNET_KEY=""` auto-generates a new key per process — acceptable for dev only, catastrophic for prod data.

### 5. asyncssh 连接泄漏（SFTP/SSH 子操作失败路径）

**Symptom**: `conn.start_sftp_client()` 或 SFTP 操作抛异常后，SSH 连接未关闭（占用连接与并发名额直至 GC）。

**Cause**: 只在成功路径 finally 里 `conn.close()`，except 分支漏掉；`acquire_slot()` 名额与连接生命周期分离后，任一环节失败都可能导致另一半泄漏。

**Fix**: 连接获取函数内部分层释放 —— 已获取的名额在连接建立失败时自释放；调用方用 `acquired` 标志避免双重释放；所有分支（成功/异常/超时）finally 同时 `sftp.close(); conn.close(); release_slot()`。

```python
async def _acquire(server, credential_id, db):
    if not await acquire_slot():
        raise HTTPException(429, "并发会话数已达上限")
    acquired = True
    try:
        conn = await connect_server(server, credential_id or None, db)
        try:
            sftp = await conn.start_sftp_client()
        except Exception:
            conn.close()          # 关键：子操作失败也要关连接
            raise
    except Exception:
        if acquired:
            await release_slot()  # 名额自释放，调用方不再二次释放
            acquired = False
        raise
    return conn, sftp, acquired
```

**Prevention**: 凡 `connect_server` + 并发名额组合，审查每个异常路径的释放；测试覆盖「连接成功但 start_sftp_client 失败」场景。

- Tests live in `backend/tests/`, fixtures in `conftest.py` (session-scoped `setup_db` seeds the DB once; `client`, `admin_token`, `auth_headers`, `ops_user` fixtures).
- Run via `uv run pytest` — `pythonpath = ["."]` is configured in pyproject.toml.
- Test matrix to cover per endpoint: success + auth 401 + permission 403 + resource-403 (non-admin) + not-found 404.
- Credential round-trip assertion: create server with `ssh_password`, assert `has_credential is True` and plaintext never appears in the response JSON.
