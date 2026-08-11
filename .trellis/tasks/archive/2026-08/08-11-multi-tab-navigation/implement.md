# 多标签导航（WebShell/文件管理多开）— 实施计划

## 实施清单（按序）

### 前端

- [x] 1. `frontend/src/stores/tabs.ts`（新）：`TabItem` 接口 + Pinia store（tabs 数组、`addTab` / `closeTab`(返回相邻 path) / `updateTitle` / `reset`）
- [x] 2. `frontend/src/components/TabsBar.vue`（新）：标签条组件（el-tabs card 风格 / 横向滚动），激活态绑定 `route.fullPath`，× 关闭 → `ElMessageBox.confirm` → store 关闭 + 必要时跳相邻标签
- [x] 3. `frontend/src/layouts/MainLayout.vue`：header 下插入 `<TabsBar />`；`<router-view :key="route.fullPath" />`；`watch(route.fullPath)` 对 `meta.tab` 页面自动 addTab；onMounted `tabsStore.reset(route)`
- [x] 4. `frontend/src/router/index.ts`：terminal/sftp 路由 `meta` 增加 `tab: true`
- [x] 5. `frontend/src/views/server/index.vue`：`openTerminal`/`openFile`（含单账号快速路径）跳转 URL 追加 `_t=${Date.now()}`（保留 credential_id）
- [x] 6. `frontend/src/views/terminal/index.vue`：onMounted 拉到 server.name 后 `tabsStore.updateTitle(route.fullPath, 'WebShell - <name>')`；确认现有 onBeforeUnmount 断连逻辑保留
- [x] 7. `frontend/src/views/sftp/index.vue`：① 标题上报（`文件管理 - <name>`）；② 上传持 AbortController + `onBeforeUnmount` abort；③ 下载 objectURL 卸载时 revoke
- [x] 8. `npm run build`（vue-tsc + vite）通过

### 手动验证（dev 模式，逐条核对 AC）

- [ ] 9. 开两台不同服务器 WebShell → 两标签并行、输入互不干扰（AC2）
- [ ] 10. 同服务器重复点「WebShell」→ 两个独立终端标签（AC3）；文件管理同理
- [ ] 11. 关闭当前 WebShell 标签 → 弹确认 → 确认后切相邻标签；后端会话 ended（审计页可见）；刷新 → 仅当前路由一个标签（AC4/AC5）
- [ ] 12. 上传中关闭文件管理标签 → 上传中断；回归 WebShell/SFTP/服务器 CRUD 正常（AC4/AC6）

## 验证命令

```bash
cd frontend && npm run build                     # 类型检查 + 构建（已通过）
# 手动验证：npm run dev 后按上述清单逐条核对（待人工执行）
```

## 风险文件 / 回滚点

- `frontend/src/layouts/MainLayout.vue`（router-view key 化 —— 影响所有页面渲染；普通页面重建可接受但需回归）
- `frontend/src/stores/tabs.ts` + `TabsBar.vue`（核心新逻辑）
- `frontend/src/views/server/index.vue`（跳转 URL 加 `_t` —— 后端对未知 query 透明）
- 回滚：移除 TabsBar/store/meta/`_t`、key 还原，前端即恢复；无后端/数据改动
