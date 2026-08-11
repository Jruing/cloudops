# 多标签导航（WebShell/文件管理多开）— 技术设计

## 1. 架构与边界

```
MainLayout.vue
 ├── el-aside（侧边菜单，不变）
 ├── el-header（标题 + 用户，不变）
 ├── TabsBar.vue（新增，header 下方）
 │    └── tabsStore（Pinia：标签列表 + 增删/激活逻辑）
 └── el-main
      └── <router-view :key="route.fullPath" />   ← key 变更：强制同路由不同参数独立实例
```

**边界**：纯前端改动。新增 `frontend/src/stores/tabs.ts`（Pinia）+ `frontend/src/components/TabsBar.vue`（或内联 MainLayout）；修改 `MainLayout.vue`（插入标签栏 + router-view key）、`router/index.ts`（可选：meta 标记 `tab: true`）、`views/terminal/index.vue` 与 `views/sftp/index.vue`（服务器名上报标题 + 卸载清理补全）、`views/server/index.vue`（多开跳转追加 `_t`）。**后端零改动**。

## 2. 数据流与契约

### tabsStore（Pinia，`stores/tabs.ts`）

```ts
interface TabItem {
  key: string        // 唯一键 = 完整 URL（含 _t），如 /terminal/5?_t=1699...
  path: string       // 路由 path（切换用 router.push）
  fullPath: string   // 含 query
  title: string      // 显示标题：WebShell - 服务器名 / 文件管理 - 服务器名
  type: 'terminal' | 'sftp'
  closable: boolean  // 恒 true（本任务无固定标签）
}

state: { tabs: TabItem[] }
actions:
  addTab(tab)          // 不存在同 key 时追加
  closeTab(key): string|null  // 删除并返回相邻标签 path（被删项左侧优先，无则右侧），null=无剩余
  updateTitle(key, title)     // 页面加载到服务器名后回调更新
  reset(currentRoute)         // 刷新后从当前路由重建
```

- **标签添加时机**：`MainLayout` 内 `watch(() => route.fullPath)` —— 当 `route.meta.tab === true`（terminal/sftp）时 `tabsStore.addTab(...)`。普通页面不生成标签。
- **标题**：初始用 `WebShell #<serverId>`（页面加载前），页面 `onMounted` 拉到 `server.name` 后 `updateTitle` 为 `WebShell - <name>`（terminal 页已有 server 拉取；sftp 页同）。
- **关闭**：TabsBar 点击 × → `ElMessageBox.confirm('关闭后将断开该 WebShell 会话/中断文件操作，确定关闭？')` → 确认后 `closeTab(key)` → 若被关的是当前页 → `router.push(相邻 path)`；非当前页直接删。
- **刷新**：`onMounted` 时 `tabsStore.reset(route)` —— 仅保留当前路由对应标签（WebShell 会话刷新即断，重建无意义）。

### 多开实例化（关键）

- 服务器页按钮跳转时追加唯一参数：`/terminal/5?_t=${Date.now()}`、`/sftp/5?_t=${Date.now()}`（保留原 `credential_id` query）。
- `<router-view :key="route.fullPath" />`：不同 `_t` → 不同 fullPath → 不同 key → 强制新建组件实例；同 key（刷新/回退到同一 URL）→ 复用实例。
- **副作用核查**：key 改为 fullPath 后，普通页面（/servers、/audit 等）导航时会因 query 不同而重建组件（如 /servers?page=2 与 /servers 不同 key）。当前普通页面导航无 query 变化，仅登录重定向带 redirect query —— 需确认 redirect 场景不触发异常重建（重建=重新拉数据，可接受）。
- terminal/sftp 页读取参数不受影响（serverId 在 params，credential_id/_t 在 query，均按现有逻辑读取）。

### 关闭清理链路（依赖现有生命周期）

| 场景 | 机制 | 现状 |
|---|---|---|
| 关闭当前 WebShell 标签 | 确认 → router.push 相邻 → 组件卸载 → `onBeforeUnmount(disconnect)` 断 WS | ✅ 已有 |
| 关闭非当前 WebShell 标签 | 组件已卸载（无 keep-alive），无活动连接 | ✅ 天然成立 |
| 关闭文件管理标签（上传中） | 需补：sftp 页持上传 AbortController，`onBeforeUnmount` 时 abort | ⚠️ 待补 |
| 关闭文件管理标签（下载中） | 下载走浏览器 blob，组件卸载后 objectURL 泄漏 —— 卸载时 revoke 已创建的 URL | ⚠️ 待补（小） |

## 3. 关键实现要点

### TabsBar.vue（新增组件）

- `el-tabs type="card"` 或自定义 tab 条（推荐 `el-tabs` + `closable`，`@tab-click`/`@tab-remove` 接 store）；超出宽度横向滚动（`overflow-x: auto`）。
- 激活态绑定 `route.fullPath`（与 tab.key 一致）。
- 关闭：`@tab-remove="(key) => onClose(key)"` → confirm → store 关闭 + 必要时 router.push。

### 服务器页入口（server/index.vue）

- `pickAccount` 的 target 生成处（openTerminal/openFile）追加 `_t`：
  ```ts
  const t = Date.now()
  router.push(`/terminal/${row.id}?credential_id=${credId}&_t=${t}`)
  ```
- 单账号快速路径同样追加 `_t`。

### sftp 页补清理

- 上传：`handleUpload` 创建 `AbortController`，`sftpApi.upload` 的 axios config 传 `signal`；`onBeforeUnmount(() => controller.abort())`（上传中断，后端连接随请求取消释放）。
- 下载 objectURL：组件卸载时 revoke（页面级 ref 记录当前 url）。

### 路由 meta

- `router/index.ts`：terminal/sftp 路由加 `meta: { tab: true, ... }`。

## 4. 测试方案

纯前端改动，无后端测试。验证方式：
- `npm run build`（vue-tsc 类型检查 + vite 构建）
- 手动验证清单（dev 模式）：
  1. 开两台不同服务器 WebShell → 两标签并行、输入互不干扰（AC2）
  2. 同服务器重复点「WebShell」两次 → 两个标签、两个独立终端实例（AC3）
  3. 关闭当前 WebShell 标签 → 弹确认 → 确认后切换相邻标签；后端 webshell 会话记录 ended（审计页可见）（AC4）
  4. 文件管理上传中关标签 → 上传中断无残留（AC4）
  5. 刷新 → 标签栏只有当前路由一个标签（AC5）
  6. 回归：WebShell 连接/审计、SFTP 上传/下载、服务器 CRUD 正常（AC6）

## 5. 兼容性与回滚

- 纯增量前端：新增 store/组件，改动 MainLayout/router 元信息/server 页跳转/sftp 页清理；不改后端、不改数据。
- **兼容性**：`_t` 参数对后端透明（后端忽略未知 query）；旧书签/旧 URL（无 `_t`）仍可打开（key=fullPath 唯一，标签正常生成，只是同服务器多开需新 URL —— 旧 URL 单开不受影响）。
- 回滚：移除 TabsBar/路由 meta/`_t` 追加/key 还原，恢复原样；无数据风险。

## 6. 风险与权衡

| 风险 | 影响 | 缓解 |
|---|---|---|
| router-view key 化导致普通页面意外重建 | 低 | 当前普通页面导航无 query 变化；redirect 场景重建可接受（重新拉数据） |
| 同服务器多开标签无限堆积 | 低 | 每次新开是用户决策；标签可随时关闭；后续可加数量上限 |
| 关闭确认弹窗打断快速操作 | 低 | 用户决策（防误关优先） |
| sftp 上传中断的远端残留 | 低 | 后端已实现失败清理（上轮任务）；abort 触发请求取消 → 后端 finally 清理 |
| 刷新后标签丢失 | 无 | 设计如此（WebShell 会话刷新即断） |
