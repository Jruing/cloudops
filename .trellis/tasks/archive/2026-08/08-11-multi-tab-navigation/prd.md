# 多标签导航（WebShell/文件管理多开）

## Goal

为平台主布局增加「多标签导航」（tags-view）：页面以标签形式横向排列在内容区上方，可切换、可关闭；支持**同时打开多个 WebShell 会话与多个文件管理窗口**（不同服务器、甚至同一服务器多开），关闭标签时自动清理对应会话（断开 WebSocket、中断传输）。

## Background / Confirmed Facts

- 布局：`frontend/src/layouts/MainLayout.vue` —— `el-aside`（菜单）+ `el-container`（`el-header` 显示 `$route.meta.title` + `el-main` 内 `<router-view />`）。标签栏应插在 header 之下 / main 之上。
- 路由：所有页面均为 MainLayout children（`frontend/src/router/index.ts`），`terminal/:serverId` 与 `sftp/:serverId` 是独立子路由（无 menu 权限，从服务器页进入），均已配 `meta.title`。
- 生命周期：`terminal/index.vue` 已有 `onBeforeUnmount(() => disconnect())`（组件卸载自动断 WebSocket）—— 关闭标签 → 路由切换 → 组件卸载 → 自动断连的链路天然成立；`sftp/index.vue` 目前无卸载清理（上传/下载进行中关闭标签需补处理）。
- 状态管理：Pinia（`stores/auth.ts` 现有 auth store）；无 keep-alive（组件切换即销毁，多标签间状态不共享）。
- 入口：服务器页「WebShell」/「文件」按钮 → `router.push('/terminal/:id?credential_id=')` / `/sftp/:id?credential_id=`。

## Requirements

- R1 MainLayout 增加标签栏：访问过的页面生成标签（标题取自 meta.title，WebShell/文件管理带服务器标识），当前页高亮，可点击切换、点击 × 关闭。
- R2 多开：不同服务器/不同页面各自独立标签；支持同一服务器重复打开（路由同参数需强制新组件实例）。
- R3 关闭清理：关闭标签时若为当前页 → 切换到相邻标签；被关闭页面组件卸载（WebShell 断连已有、文件管理页补中断上传/下载）。
- R4 刷新行为：刷新后从当前路由重建标签（历史标签不持久化 —— WebShell 会话刷新即断，无残留幽灵标签）。

## Acceptance Criteria

- [ ] AC1 从服务器页打开 WebShell 或文件管理时，标签栏出现对应标签（标题含服务器标识），点击可切换、点击 × 可关闭（关闭弹确认）。
- [ ] AC2 打开两台不同服务器的 WebShell，两个标签可并行存在、各自独立工作（终端输入互不干扰）。
- [ ] AC3 同一服务器重复点击可新开第二个 WebShell/文件管理标签（新组件实例，互不影响，标签可分别关闭）。
- [ ] AC4 关闭 WebShell 标签（确认后）WebSocket 连接断开（后端会话结束、并发名额释放）；关闭文件管理标签不残留进行中的上传/下载。
- [ ] AC5 关闭当前标签后自动切换到左侧相邻标签；刷新页面后标签栏与当前路由一致，无失效幽灵标签。
- [ ] AC6 `npm run build`（vue-tsc + vite）通过；现有功能（WebShell 连接、SFTP 上传/下载、审计等）不回归。

## Out of Scope

- 标签持久化到 localStorage（刷新恢复全部历史标签）。
- 拖拽排序标签、固定/置顶标签、右键菜单（关闭其他/关闭左侧）等 IDE 级标签功能。
- 多标签页内 keep-alive 状态缓存（切换标签不保存页面滚动/输入状态）。

## Open Questions

- [x] Q1 标签范围：仅 WebShell / 文件管理两个可多开页面进标签栏；普通管理页仍走侧边栏菜单切换（不生成标签）。
- [x] Q2 重复打开交互：每次点击均**新开标签**（同一服务器可开多个相同类型会话）；标签堆积靠用户手动关闭，无需激活复用逻辑。
- [x] Q3 关闭确认：关闭任何标签均弹确认框（`ElMessageBox.confirm`，提示将断开会话/中断传输）；确认后关闭；允许关闭当前标签（关闭后切换到左侧相邻标签）。
- [x] Q4 同一服务器多开：URL 追加 `?_t=<时间戳>` 唯一化 + `<router-view :key="route.fullPath">` 强制独立组件实例（技术方案已定，无需用户确认）。
