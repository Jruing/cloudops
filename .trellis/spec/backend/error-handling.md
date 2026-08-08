# Backend Error Handling

> Error types, handling strategies, unified envelope.

---

## Unified Response Envelope

Every REST endpoint returns `{code, message, data}` (see `app/schemas/base.py`):

```python
class ApiResponse(BaseModel, Generic[T]):
    code: int = 0
    message: str = "ok"
    data: T | None = None

def ok(data: Any = None, message: str = "ok") -> ApiResponse:
    return ApiResponse(code=0, message=message, data=data)
```

- Success: `return ok(data)` → `{"code": 0, "message": "ok", "data": ...}`
- Errors: raise `HTTPException` — FastAPI returns `{"detail": "..."}` which the frontend axios interceptor surfaces.
- Do NOT hand-roll `{"code": 1, ...}` error bodies; use HTTPException with proper status codes.

## Error Matrix (canonical)

| Condition | HTTP | detail |
|-----------|------|--------|
| Missing/invalid token | 401 | `未登录` / `登录已失效` / `用户不可用` |
| Wrong credentials | 401 | `用户名或密码错误` |
| Disabled account | 403 | `账号已禁用` |
| Missing permission code | 403 | `缺少权限: <code>` |
| No resource access | 403 | `无权访问该资源` / `无权访问该服务器` |
| Resource not found | 404 | `<实体>不存在` (服务器/用户/角色/服务/云账号) |
| Duplicate unique field | 400 | `用户名已存在` / `角色编码已存在` / `服务编码已存在` |
| Invalid request body | 400 | Pydantic validation (auto) |
| Cloud sync failure | 502 | `同步失败: <exc>` |
| SSH connect failure | WS close 1000 + json error | `SSH 连接失败: <exc>` |
| No SSH credential | (via WS) | `该服务器未配置 SSH 凭据` |

## Auth Flow (standard pattern)

```python
# 1. Any authenticated user
user: User = Depends(get_current_user)

# 2. Requires a permission code (menu/button/api)
_: User = Depends(require_permission("server:create"))

# 3. Requires access to a specific resource (server / business_service)
user: User = Depends(require_resource("server", server_id))  # factory
# or, inside handler when filtering lists:
if not has_resource(user, "server", server_id):
    raise HTTPException(403, "无权访问该服务器")
```

## WebSocket Error Handling

WebSockets cannot use HTTPException — the handler closes with custom codes:

| Code | Meaning |
|------|---------|
| 4403 | 无权访问该服务器 (no resource access) |
| 4404 | 服务器不存在 |
| 4429 | 并发会话数已达上限 |

Frontend reads `event.code` in `ws.onclose` and maps to user messages.

## Business-Logic Errors (services layer)

- `services/ssh_proxy.py` raises `RuntimeError("该服务器未配置 SSH 凭据")` — caught in the API layer and mapped to a WS error message (never crash the handler).
- Sync providers raise raw SDK exceptions — `api/clouds.py` wraps with `try/except` → `HTTPException(502, f"同步失败: {exc}")`.
- Audit writers (`CommandAuditor._record`, `RecordingWriter.flush`) wrap DB writes in try/except + rollback — **audit failure must never kill the WebShell session**.

## Anti-patterns

- ❌ Returning `{"code": 1, "msg": ...}` manually — use HTTPException (frontend expects HTTP status + detail).
- ❌ Letting unhandled exceptions escape a WebSocket handler — always wrap the pump loop and close cleanly.
- ❌ Logging raw secrets in error messages (see logging-guidelines.md).
