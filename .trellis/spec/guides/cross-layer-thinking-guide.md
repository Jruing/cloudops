# Cross-Layer Thinking Guide

> Thinking checklist for backend ↔ frontend contract changes. Points to specs — does not duplicate them.

---

## When to Use

Use this checklist whenever a change touches **more than one layer**: new API endpoint, changed request/response shape, new permission code, WebSocket protocol change, or deployment wiring.

## Checklist

1. **Envelope consistency**
   - [ ] Success responses use `{code: 0, message, data}` (backend `ok()`, `schemas/base.py`)
   - [ ] Frontend `api/http.ts` interceptor unwraps `data` — new endpoints get no special handling
   - [ ] Errors are `HTTPException` with `detail` (frontend toasts it automatically)

2. **Auth & permission codes**
   - [ ] New button/menu → new code in `backend/app/db/init_db.py` `BUILTIN_PERMISSIONS` (`domain:action`)
   - [ ] Backend enforces via `Depends(require_permission("domain:action"))` — never trust client-side checks alone
   - [ ] Frontend adds `v-permission="'domain:action'"` on the button and/or `hasPermission` for menus
   - [ ] Seed is idempotent — adding a code is safe on existing DBs (init_db guards by existence)

3. **Resource-scoped access (servers / business_services)**
   - [ ] Backend list endpoints filter by `has_resource(user, type, id)` for non-admin
   - [ ] Detail/WebShell endpoints call `require_resource` / explicit 403
   - [ ] Frontend assumes the list is already filtered — do NOT re-filter client-side by role

4. **Naming / serialization**
   - [ ] API field names are snake_case (Python default) — frontend uses `row.display_name`, not `row.displayName`
   - [ ] Timestamps serialize as ISO strings (`created_at`); frontend displays as-is or formats locally
   - [ ] Enum-ish fields use stable lowercase values (`sync`/`manual`, `aliyun`/`tencent`/`aws`) — shared between FE tag maps and BE columns

5. **WebSocket protocol (WebShell)**
   - [ ] Client → server messages: `{"type":"input","data":str}` and `{"type":"resize","cols","rows"}`
   - [ ] Server → client: raw text frames (already UTF-8 decoded)
   - [ ] Close codes: 4403 forbidden / 4404 not found / 4429 too many sessions — frontend maps codes to messages
   - [ ] Token passed via query param `?token=` for WS (can't set headers from browser)

6. **Credentials & secrets**
   - [ ] Plaintext credential only in the create/update request body; response never contains it (only `has_credential`)
   - [ ] Encrypted at rest via `encrypt_credential()` (Fernet) — `FERNET_KEY` shared via env, never in git
   - [ ] Never log credentials (backend) / never store in localStorage (frontend)

7. **Deployment wiring**
   - [ ] New API path under `/api/` works in dev via vite proxy (ws: true for websocket)
   - [ ] Production nginx: REST via `location /api/`, WS via dedicated `location /api/webshell/` with upgrade headers
   - [ ] New env vars added to `core/config.py` + `docker-compose.yml` + `.env.example` (three places!)

## Cross-Layer Common Mistake

**Symptom**: frontend shows raw Python error or `{detail: ...}` styling, or empty table.

**Cause**: backend returned a non-envelope body (e.g. returned ORM object or raised without HTTPException), or frontend accessed `.data.data` twice because the interceptor already unwrapped.

**Check**: read the network tab response shape first; the interceptor unwraps exactly one level (`{code,message,data}` → `data`).
