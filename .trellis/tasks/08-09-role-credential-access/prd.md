# 角色级 SSH 账号授权（限制可使用的登录用户）

## Goal

在现有「角色-资源（服务器/业务服务）」授权之上，增加**账号维度**的授权：角色绑定某台服务器时，可进一步限定该角色在这台服务器上**允许使用哪些 SSH 账号**（如仅 deploy、禁 root），WebShell 连接与账号选择均按此限制。管理员不受限。

## Background / 已确认事实（来自代码库）

- 机器授权：`RoleResource`（role_id + resource_type ∈ {server, business_service} + resource_id），`has_resource(user, type, id)` 判定（admin 角色全放行），`require_resource` 依赖注入；`list_servers` 对非管理员按绑定过滤。
- SSH 账号：`Server.ssh_username` 为主账号；`ServerCredential`（server_id, username, credential_encrypted, credential_type, is_default）支持一台机器多账号。
- WebShell：`GET /api/webshell/connect?server_id=&credential_id=&token=`，先 `has_resource(user, "server", server_id)` 校验机器，`credential_id=0` 时用主账号；前端弹窗选账号（`/api/servers/{id}/credentials` 返回全部账号）。
- 角色绑定 API：`PUT /api/roles/{role_id}/resources`（body: resource_type + resource_ids）重建式绑定；`_role_out` 返回 resources 列表。
- 会话审计：`WebShellSession` 记录实际 `ssh_username`，无需改动。
- 服务器列表 `_server_out` 返回 credentials 数组（含账号名）；详情/账号 CRUD 在 `servers.py`。

## Requirements

## Requirements

- R1 数据模型：新增 `RoleCredentialBinding(role_id, server_id, credential_id)`，`UniqueConstraint(role_id, server_id, credential_id)`；credential_id 关联 `ServerCredential.id`；删除服务器/凭据/角色时级联清理。
- R2 授权语义：**允许账号 = {该服务器主账号 ssh_username} ∪ {该角色显式绑定的 credential 用户名}**；admin 角色始终全放行；多角色用户取并集。
- R3 WebShell 连接校验：`/api/webshell/connect` 在 `has_resource` 校验之后，按 `credential_id` 校验账号是否在允许集合内；`credential_id=0`（主账号）恒允许；不允许则拒绝连接（close code + reason 明确提示）。
- R4 账号列表接口：`/api/servers/{id}/credentials` 与 `_server_out.credentials` 对非管理员按允许集合过滤（仅返回可用账号），前端弹窗只显示可选项；管理员返回全部。
- R5 角色绑定 API：新增 `PUT /api/roles/{role_id}/credentials`（body: [{server_id, credential_ids}] 重建式）与读取接口（角色详情 `_role_out` 附带 credential 绑定）；权限码 `role:bind-resource` 复用或新增 `role:bind-credential`。
- R6 前端：角色管理绑定弹窗中，已绑定服务器逐台展开「可用 SSH 账号」多选（默认仅主账号）；WebShell 账号选择弹窗按过滤后的账号渲染；若唯一可用账号为主账号，直接连接不弹窗。
- R7 审计兼容：`WebShellSession.ssh_username` 继续记录实际登录用户，无需迁移。
- R8 兼容性：存量数据升级后非主账号默认不可用（严格模式），管理员按角色补配置；提供迁移说明（可选脚本把现有全部凭据绑到 admin 之外的所有角色？——见 design 权衡，默认不自动绑定，避免越权）。

## Acceptance Criteria

- [ ] `role_credential_bindings` 表存在且外键/唯一约束正确；删除角色/服务器/凭据时级联清理无孤儿数据。
- [ ] admin 连接任意服务器任意账号不受限；普通用户连接绑定服务器：主账号可用；已绑定凭据账号可用；未绑定凭据账号被拒（WebSocket close 带明确 reason）。
- [ ] 普通用户账号列表接口只返回可用账号；多角色并集生效（任一角色允许即可见）。
- [ ] `PUT /api/roles/{role_id}/credentials` 重建式绑定正确，角色详情返回绑定关系；越权角色（无 role:bind-* 权限）调用被拒。
- [ ] 前端角色弹窗可逐台勾选账号并保存；WebShell 弹窗只显示可用账号；唯一主账号时直接连接。
- [ ] 后端测试通过（新增绑定/过滤/拒绝用例）；`uv run pytest` 全绿；前端 `npm run build` 通过。
- [ ] 升级文档/迁移说明写入 `design.md` 或 README 部署手册相应位置。

## Out of Scope

- 不做按用户（非角色）粒度的账号授权（仅角色级）。
- 不做业务服务（business_service）维度的账号授权（仅服务器）。
- 不做前端「禁 root」的显式开关（通过不设主账号+不绑定实现，见已确认决策）。
- 不自动迁移存量绑定（默认严格收紧，需管理员配置）。

## Open Questions（阻塞项）

## 已确认决策

- 账号授权粒度：**方案 A** —— 按「服务器-账号」绑定，新增 `RoleCredentialBinding(role_id, server_id, credential_id)` 表；配置 UI 在角色绑定弹窗中逐台机器勾选账号。
- 默认策略：**严格** —— 角色绑定服务器但未配置账号限制时，仅主账号（`ssh_username`）可用；其他账号需显式勾选才放行。
- 主账号处理：**主账号兜底** —— 主账号永远可用（无需勾选），配置只追加其他账号。最终语义：**允许账号 = {主账号} ∪ {显式绑定的账号}**；未配置 = 仅主账号。禁 root 等需求通过「不把 root 设为主账号 + 不绑定 root 凭据」实现。
- 多角色用户：取各角色账号权限的**并集**。
- 任务已创建；先保存代码（git index 已修复重建，工作区干净，225 文件已跟踪）。
