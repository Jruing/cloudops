# Frontend Quality Guidelines

> Code standards, forbidden patterns.

---

## Code Standards

- **Vue 3 `<script setup lang="ts">` only**; no Options API, no `this` in templates.
- All HTTP through `@/api/index.ts` module objects — views never import axios directly.
- Chinese UI text (user-facing), English identifiers/comments — consistent with the codebase.
- Component-local helpers (`providerName`, `providerTag`, `load`, `openDialog`) defined in the same file; extract to `utils/` on second use.

## Forbidden Patterns

| Pattern | Why it's bad | Instead |
|---------|-------------|---------|
| Raw `axios` / `fetch` in views | Bypasses token injection + envelope unwrap + 401 handling | `@/api` module functions |
| `ElMessage.error` in catch blocks | Duplicate toasts — interceptor already surfaces `detail` | let interceptor handle, keep `catch {}` empty |
| Hardcoded role checks (`if (user.roles.includes('admin'))`) in UI | Roles are extensible; breaks custom roles | permission codes via `hasPermission('xxx:yyy')` / `v-permission` |
| `localStorage` writes outside the auth store | Key drift, stale state | store actions only |
| Storing SSH credentials / secrets client-side | Plaintext in browser storage | never; backend-only |
| `any` everywhere in shared code | Loses type safety where it matters | typed interfaces in `types/`, `any` only for view row convenience |
| `baseUrl` in tsconfig | TS 6.0 deprecation error | relative `paths` only |

## Common Mistakes

### 1. Removing `types/axios.d.ts`

**Symptom**: `npm run build` fails with `TS2740: Type 'AxiosResponse' is missing properties from type 'any[]'` on every `await api.list()`.

**Cause**: without the module augmentation, axios methods type as `Promise<AxiosResponse>` while the interceptor actually returns unwrapped data.

**Fix**: restore `src/types/axios.d.ts` (see type-safety.md).

### 2. v-permission on elements without permission codes

**Symptom**: menu/buttons disappear for everyone including admin.

**Cause**: typo in the code string (e.g. `'server:delete '` with a space, or a code that isn't in `BUILTIN_PERMISSIONS`).

**Fix**: codes are defined once in `backend/app/db/init_db.py` — copy them verbatim; verify against `/api/auth/me` permissions array.

### 3. WebSocket URL in production

**Symptom**: WebShell works in dev (`vite proxy ws:true`) but fails behind nginx.

**Cause**: production must proxy `/api/webshell/` with `Upgrade`/`Connection` headers; `location /api/` without `proxy_http_version 1.1` + upgrade headers drops the WS handshake.

**Fix**: nginx.conf keeps a dedicated `/api/webshell/` location with `proxy_set_header Upgrade $http_upgrade; proxy_set_header Connection "upgrade";`.

### 4. Terminal garbage output

**Symptom**: mojibake/`[?1049h` escape codes in xterm.

**Cause**: missing `convertEol`/proper term type, or sending raw JSON instead of the `{type:'input',data}` message the backend expects.

**Fix**: terminal page sends `JSON.stringify({ type: 'input', data })`; backend echoes text directly (already decoded). Use `term_type="xterm-256color"` server-side.

## Build Gate

`npm run build` = `vue-tsc -b && vite build` — both type-check and bundling must pass before commit. A chunk-size warning (>500 kB) is acceptable for MVP (xterm + element-plus); do not disable the warning silently.
