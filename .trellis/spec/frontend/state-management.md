# Frontend State Management

> Local state, global state, server state.

---

## Overview

Single Pinia store (`src/stores/auth.ts`) for auth state; everything else is local component state. This is intentional — server state is fetched per view and refreshed manually.

## The Auth Store (canonical)

```ts
export const useAuthStore = defineStore('auth', {
  state: () => ({
    token: localStorage.getItem('token') || '',
    user: JSON.parse(localStorage.getItem('user') || 'null'),
    permissions: JSON.parse(localStorage.getItem('permissions') || '[]'),
  }),
  getters: {
    isLoggedIn: (state) => !!state.token,
    hasPermission: (state) => (code: string) => state.permissions.includes(code),
  },
  actions: {
    async login(username, password) { /* authApi.login → set token → fetchMe() */ },
    async fetchMe() { /* authApi.me() → set user + permissions → persist */ },
    logout() { /* clear state + localStorage */ },
  },
})
```

Rules:

- **Persist to localStorage** on every mutation (`token`, `user`, `permissions`), remove on logout.
- `fetchMe()` is called by the router guard when no cached user exists (handles refresh).
- `hasPermission(code)` is the single source of truth for the `v-permission` directive and menu filtering.

## Server State (per-view)

- Lists are `ref<any[]>([])` inside the owning view, reloaded via `load()` on mount / after mutations.
- **No global cache** — after create/update/delete, call `load()` again (simple and correct for MVP).
- Cross-view refresh (e.g. role page needs servers + services): the view fetches all dependencies in `load()`.

## Menu Visibility

`MainLayout.vue` renders menu items with `v-if="has('<menu:code>')"` — driven by the permissions array, never hardcoded per role.

## Rules

1. Only auth state goes in Pinia. Add a new store only when two+ unrelated views share the state.
2. Never store raw API responses in Pinia unless it's genuinely global (user, permissions).
3. `localStorage` keys are fixed strings: `token`, `user`, `permissions` — keep them in sync in every action.
4. Do not put secrets (SSH credentials) in Pinia or localStorage — they never leave the backend.

## Common Mistakes

1. **Storing whole server lists in Pinia** — causes stale data across views; refetch instead.
2. **Forgetting to persist after fetchMe** — page refresh loses permissions → guard breaks.
3. **Mutating store state directly from components** — use store actions only.
