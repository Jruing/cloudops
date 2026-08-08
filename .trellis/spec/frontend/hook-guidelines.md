# Frontend Hook Guidelines

> Composables, data fetching patterns.

---

## Overview

The project currently has **no custom composables** (`useXxx` functions) — logic stays inside page components. Create a composable in `src/utils/` (or `src/composables/` if it grows) only when **two or more components** need the same logic.

## When to Extract a Composable

| Situation | Action |
|-----------|--------|
| One component owns the logic | Keep inline in `<script setup>` |
| Two+ components share fetch/CRUD for the same entity | Extract `useServerList()` / `useCrud(resource)` |
| WebShell terminal lifecycle | Keep in `views/terminal/index.vue` (single consumer) |
| Pure formatting helpers (providerName, tag mapping) | `utils/` plain functions — NOT composables |

## Data Fetching Pattern (current)

- Direct calls in `onMounted(load)` with a `loading` ref — simple and sufficient for MVP.
- API objects in `@/api/index.ts` return already-unwrapped data (interceptor strips `{code,message,data}`).
- No react-query/useRequest library — do not add one without discussion.

## Composable Shape (when needed)

```ts
// src/utils/useCrud.ts (illustrative convention)
import { onMounted, ref } from 'vue'
import type { AxiosPromise } from 'axios'

export function useList<T>(fetcher: () => Promise<T[]>) {
  const items = ref<T[]>([])
  const loading = ref(false)
  async function load() {
    loading.value = true
    try { items.value = await fetcher() } finally { loading.value = false }
  }
  onMounted(load)
  return { items, loading, load }
}
```

Rules:

- Prefix with `use`; return refs (auto-unwrapped in template).
- Never manage Pinia state from inside a composable unless it receives the store as a param.
- Name side-effect-free helpers in `utils/` without `use` prefix.

## Common Mistakes

1. **Composable-per-microfeature** — premature extraction creates indirection; extract on the second consumer.
2. **Composables calling stores directly** — pass deps in, return values out; keep them testable.
3. **Loading state duplication** — a single `loading` ref per view, not per button (except long per-row actions like cloud sync).
