# Frontend Type Safety

> Type patterns, validation, strictness.

---

## TypeScript Strictness

`tsconfig.app.json` extends `@vue/tsconfig/tsconfig.dom.json` (strict). Key constraints:

- **No `baseUrl`** — TS 6.0 deprecated it; paths are relative: `"paths": { "@/*": ["./src/*"] }`.
- `vue-tsc -b` runs as part of `npm run build` — type errors fail the build.
- Existing views use `ref<any[]>` / `reactive<any>` for table data and forms (pragmatic MVP pattern). New shared code should prefer real types.

## API Response Typing

The backend envelope `{code, message, data}` is **unwrapped by the axios response interceptor** — `http.get/post/...` resolve to `data` directly.

`src/types/axios.d.ts` augments axios so calls are typed as `Promise<T>` instead of `Promise<AxiosResponse>`:

```ts
import 'axios'
declare module 'axios' {
  export interface AxiosInstance {
    get<T = any>(url: string, config?: AxiosRequestConfig): Promise<T>
    post<T = any>(url: string, data?: any, config?: AxiosRequestConfig): Promise<T>
    put<T = any>(url: string, data?: any, config?: AxiosRequestConfig): Promise<T>
    delete<T = any>(url: string, config?: AxiosRequestConfig): Promise<T>
  }
}
```

**Never remove this file** — without it every `await api.xxx()` in views is typed as `AxiosResponse` and the build breaks (TS2740/TS2339).

## Typing Conventions

| Situation | Pattern |
|-----------|---------|
| API module functions | `list: () => http.get('/servers')` → returns `Promise<any>` via augmentation |
| Shared entity shape | Define `interface ServerOut { ... }` in `types/` and use `http.get<ServerOut[]>` |
| Table rows / form state | `ref<any[]>` / `reactive<any>` acceptable in views (MVP) |
| Directive binding | `v-permission="'server:delete'"` — plain string literal |
| WebSocket messages | `JSON.parse` results cast to a local interface |

## Validation

- **No client-side form validation library** — rely on backend Pydantic validation (400 + detail toast) plus minimal required checks (`if (!form.name) ElMessage.warning(...)`).
- `el-input-number` bounds (`:min/:max`) mirror backend constraints (e.g. ssh_port 1–65535).
- Username/code patterns are enforced backend-side; frontend keeps inputs free-form.

## Common Mistakes

1. **Deleting `types/axios.d.ts`** → `npm run build` fails with AxiosResponse type errors everywhere.
2. **Adding `baseUrl` back** → TS 6.0 deprecation error (TS5101). Use relative paths only.
3. **`any[]` in stores** — Pinia store state should be typed (`UserInfo`, `string[]`); views may stay loose.
4. **Not awaiting typed unwrapped data** — remember `await roleApi.permissions()` already returns the array, no `.data` access.
