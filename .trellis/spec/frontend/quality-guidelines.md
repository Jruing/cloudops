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

### 5. axios 主动取消（abort）误弹错误 toast

**Symptom**: 组件卸载/用户取消时 `AbortController.abort()` 后，全局拦截器弹出 `canceled` / `Request failed with status code 0` 错误提示。

**Cause**: `ERR_CANCELED` 错误无 `response`，落入拦截器通用 else 分支被当作真实错误 toast。

**Fix**: 拦截器错误分支对 `error.code === 'ERR_CANCELED'` 静默 reject（保留错误对象，视图侧 catch 自行处理）：

```ts
(error) => {
  if (error.code === 'ERR_CANCELED') return Promise.reject(error)  // 主动中断：不提示
  ...
}
```

**Prevention**: 任何「卸载时 abort 长请求」（上传/下载/轮询）的页面，必须配拦截器静默分支，否则关页面即弹错。

### 6. 同路由多开（多标签）—— `_t` 参数 + router-view key

**Symptom**: `/terminal/5` 点两次只得到一个实例（Vue Router 同路由参数复用组件）。

**Fix**: 跳转 URL 追加唯一参数 `&_t=${Date.now()}`（后端忽略未知 query），`<router-view :key="route.fullPath" />` 强制不同 fullPath 独立组件实例；关闭/切换用 fullPath（含 query）跳转，避免丢参数。参考：`frontend/src/stores/tabs.ts` + `TabsBar.vue`（08-11-multi-tab-navigation 任务）。

**Gotcha**: `el-tabs` 点击 × 只触发 `tab-remove`、不改 v-model —— 关闭确认框取消时不会误切换/误关；确认后同 tick 内 store 关闭 + `router.push` 相邻 fullPath 即可。

## Build Gate

`npm run build` = `vue-tsc -b && vite build` — both type-check and bundling must pass before commit. A chunk-size warning (>500 kB) is acceptable for MVP (xterm + element-plus); do not disable the warning silently.
