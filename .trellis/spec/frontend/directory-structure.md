# Frontend Directory Structure

> How frontend code is organized in this project.

---

## Overview

Feature-scoped layout under `src/`. Pages live in `views/<feature>/index.vue`; shared logic lives in `api/`, `stores/`, `directives/`, `utils/`, `types/`.

## Layout

```
frontend/
├── index.html
├── vite.config.ts              # @ alias, /api proxy → http://localhost:8000 (ws: true)
├── tsconfig.app.json           # strict TS, @/* paths
├── nginx.conf                  # prod: SPA fallback + /api + /api/webshell/ (WS upgrade)
├── Dockerfile                  # node build → nginx:alpine
└── src/
    ├── main.ts                 # createApp + Pinia + router + ElementPlus(zh-cn) + v-permission
    ├── App.vue                 # bare <router-view/>
    ├── style.css               # global reset
    ├── layouts/
    │   └── MainLayout.vue      # sidebar menu (permission-filtered) + header (user dropdown, change pwd dialog)
    ├── router/
    │   └── index.ts            # routes + beforeEach guard (login check, fetchMe, menu permission)
    ├── stores/
    │   └── auth.ts             # Pinia: token/user/permissions + login/fetchMe/logout + hasPermission getter
    ├── api/
    │   ├── http.ts             # axios instance: baseURL /api, token inject, 401 redirect, envelope unwrap
    │   └── index.ts            # authApi/userApi/roleApi/serverApi/serviceApi/cloudApi/auditApi/sftpApi
    ├── directives/
    │   └── permission.ts       # v-permission directive (removes element if no permission)
    ├── views/
    │   ├── login/index.vue     # login form → auth.login → redirect
    │   ├── server/index.vue    # server CRUD + credential + WebShell entry (v-permission on buttons)
    │   ├── service/index.vue   # business service CRUD + bind servers
    │   ├── cloud/index.vue     # cloud account CRUD + sync trigger
    │   ├── user/index.vue      # user CRUD + role assignment
    │   ├── role/index.vue      # role CRUD + permission checkbox groups + resource binding
    │   ├── audit/index.vue     # el-tabs：会话审计 + 文件传输日志
    │   ├── terminal/index.vue  # xterm.js + WebSocket WebShell
    │   └── sftp/index.vue      # SFTP 文件管理（列表/上传进度/下载/面包屑）
    ├── utils/                  # shared helpers (empty; add here)
    └── types/
        └── axios.d.ts          # module augmentation: axios methods return unwrapped Promise<T>
```

## Placement Rules

| What | Goes in |
|------|---------|
| Route table + guards | `router/index.ts` |
| Global state (token, user, permissions) | `stores/auth.ts` |
| All HTTP calls | `api/index.ts` (per-domain objects) |
| axios config/interceptors | `api/http.ts` (imported only by `api/index.ts`) |
| Button permission logic | `directives/permission.ts` |
| Page components | `views/<feature>/index.vue` |
| Reusable components | `src/components/` (create if more than one page shares it) |
| Shared pure functions | `utils/` |
| Global type declarations | `types/` |

## Routing Conventions

- Top-level route: `/` → `MainLayout.vue` with children; `/login` is `meta.public`.
- Every protected child route sets `meta: { title, permission: '<menu:code>' }`.
- Guard logic in `router.beforeEach`: public → allow; not logged in → `/login?redirect=...`; no cached user → `fetchMe()`; missing `meta.permission` → redirect `/servers`.
- WebShell route: `/terminal/:serverId` (no menu permission — access is enforced by backend resource check).

## Dev Proxy

`vite.config.ts` proxies `/api` → `http://localhost:8000` with `ws: true` so WebSocket (WebShell) works in dev through the same origin.
