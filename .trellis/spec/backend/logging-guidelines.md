# Backend Logging Guidelines

> Log levels, structured logging, what (not) to log.

---

## Overview

The backend currently has **minimal logging** — FastAPI/uvicorn access logs plus explicit error surfacing via the unified response envelope. Before adding logging, follow these conventions.

## Log Levels

| Level | Use for |
|-------|---------|
| DEBUG | SSH session payload detail, cloud SDK request dumps (never in prod) |
| INFO | Server startup/shutdown, cloud sync results (`created/updated/total`), WebShell session open/close (id, user, server) |
| WARNING | Failed SSH connect, cloud sync partial failure, audit write failure (rollback) |
| ERROR | Unhandled exceptions, auth anomalies, credential decrypt failures |

## What to Log

- Cloud sync outcome: provider, account id, created/updated/total counts, duration.
- WebShell session lifecycle: session id, user id, server id, started/ended.
- Audit writer failures: session id, exception — but NEVER the payload itself (may contain secrets typed by users).
- DB migration/seed actions (init_db, seed_data) at startup.

## What NEVER to Log (Secrets)

- ❌ Passwords, SSH private keys, plaintext credentials.
- ❌ Cloud AccessKey / SecretKey (even encrypted forms — treat as sensitive).
- ❌ JWT tokens (even truncated — avoid).
- ❌ Full command output from WebShell sessions (may contain secrets); log only the audit success/failure.

If an exception string could embed a secret (e.g. `f"同步失败: {exc}"` where the SDK echoes the AccessKey), sanitize before logging.

## How to Log

Use the standard library `logging` with a module logger (FastAPI/uvicorn already configure the root handler):

```python
import logging

logger = logging.getLogger(__name__)

logger.info("cloud sync done", extra={"provider": "aliyun", "created": 3, "updated": 2})
```

Avoid `print()`. In Docker, `PYTHONUNBUFFERED=1` is already set so logs stream to `docker compose logs`.

## Structured Fields

Prefer `extra={...}` or f-string key=value pairs in the message (no external JSON formatter yet):

```
logger.warning("ssh connect failed server_id=%s err=%s", server_id, exc)
```

Keep fields stable across messages so grepping works: `server_id=`, `user_id=`, `session_id=`, `provider=`.
