# 录入服务器支持云厂商同步预览确认

## Goal

在"录入服务器"对话框中支持**单选切换录入方式**：手动录入 / 云厂商同步。云同步模式下选择云账号 → 拉取实例列表（预览，不入库）→ 用户勾选 → 确认后仅将选中的实例入库。

## Confirmed Facts

- 前端：`frontend/src/views/server/index.vue` 的录入对话框（当前仅手动录入表单）
- 后端已有：`POST /api/clouds/{id}/sync`（同步即 upsert 入库）、`CloudAccount` 模型、三家 `CloudSyncProvider.fetch_instances()`
- 方案：**A（预览→确认两步）**——新增 sync-preview 只拉取展示；确认时传勾选的 instance_id 只入库选中项
- 后端 `POST /api/clouds/{id}/sync` 需改为接收可选 `instance_ids` 参数（为空=全量同步，兼容旧行为）；新增 `POST /api/clouds/{id}/sync-preview` 只返回标准化实例列表

## Requirements

- [ ] 录入服务器对话框顶部提供"录入方式"单选：手动录入 / 云厂商同步
- [ ] 手动录入模式：现有表单不变
- [ ] 云厂商同步模式：下拉选择已配置的云账号（需 `cloud:list` 权限可读）→ 点击"拉取实例"调 sync-preview → 表格展示实例（instance_id/名称/IP/地域/状态）供勾选
- [ ] 确认后调 `POST /api/clouds/{id}/sync`（body: `{"instance_ids": [...]}`）仅入库勾选实例；空列表校验
- [ ] 同步结果反馈：新增/更新数量提示
- [ ] 后端 `sync-preview` 返回标准化实例列表（复用三家 provider 的 `fetch_instances`）
- [ ] 后端 `sync` 支持可选 `instance_ids` 过滤（未传则全量，保持原行为）

## Acceptance Criteria

- [ ] 管理员打开录入对话框可切换"云厂商同步"，选择云账号后展示实例列表
- [ ] 勾选部分实例确认后，仅勾选项出现在服务器列表（source=sync）
- [ ] 不勾选直接确认被阻止并提示
- [ ] 后端 `POST /api/clouds/{id}/sync` 不带 instance_ids 时仍全量同步（兼容云账号页按钮）
- [ ] 未配置云账号时云同步模式有提示引导

## Out of Scope

- 定时同步、同步差异对比（新增/下线高亮）、实例批量绑定 SSH 凭据/业务服务（后续）
