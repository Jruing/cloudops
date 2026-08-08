# Frontend Component Guidelines

> Component patterns, props, composition.

---

## Composition Style

- Every component uses `<script setup lang="ts">` — no Options API.
- `ref` for primitives/objects held individually; `reactive` for grouped form objects.
- Lifecycle via `onMounted` / `onBeforeUnmount` — data loading lives in `onMounted(load)`.

```vue
<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { serverApi } from '@/api'

const servers = ref<any[]>([])
const loading = ref(false)

async function load() {
  loading.value = true
  try {
    servers.value = await serverApi.list()
  } finally {
    loading.value = false
  }
}
onMounted(load)
</script>
```

## Element Plus Conventions

- Table pages: `<el-card>` wrapper → `.toolbar` (action buttons) → `<el-table :data v-loading border stripe>`.
- Dialog forms: `el-dialog` with `el-form label-width="90~100px"`; footer = 取消 + 保存.
- Form state pattern — one reactive object reused for create AND edit (id=0 means create):

```ts
const form = reactive<any>({ id: 0, name: '', ip: '', ... })
function openDialog(row?: any) {
  Object.assign(form, { id: row?.id || 0, ... })
  dialogVisible.value = true
}
async function save() {
  if (form.id) await serverApi.update(form.id, payload)
  else await serverApi.create(payload)
  ElMessage.success('保存成功')
  dialogVisible.value = false
  load()
}
```

- Tags for enum states: `<el-tag :type>` maps e.g. provider → color; helper functions `providerName()` / `providerTag()` live in the component.
- Success feedback via `ElMessage.success(...)`; errors are auto-shown by the axios interceptor (do NOT duplicate try/catch to show errors).

## Button Permissions

Every action button that maps to a backend permission code gets `v-permission`:

```vue
<el-button v-permission="'server:delete'" type="danger" @click="remove(row)">删除</el-button>
```

The directive removes the element from the DOM when the current user lacks the code (registered globally in `main.ts`).

## Dialogs & Async Actions

- `ElMessageBox.confirm(...)` before destructive deletes (role: 删除服务器/用户/角色/云账号/服务).
- Long-running actions (cloud sync) track a per-row loading state: `:loading="syncingId === row.id"`.
- `v-loading="loading"` on tables while fetching.

## Common Mistakes

1. **Forgetting `:key`** on `v-for` over tags/options → use `:key="item.id"` always.
2. **Direct axios in views** — always import from `@/api` (handles baseURL, token, envelope unwrap).
3. **Duplicate error toasts** — the interceptor already toasts `error.response.data.detail`; don't add `catch { ElMessage.error(...) }` in the view.
4. **Dialog not reset between opens** — always `Object.assign(form, {...defaults})` in `openDialog`, don't mutate a shared object without resetting.
