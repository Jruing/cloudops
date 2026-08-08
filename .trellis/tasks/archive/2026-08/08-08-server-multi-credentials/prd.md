# 服务器支持多 SSH 账号与凭据

## Goal

一台服务器可配置多个 SSH 账号（如 root、deploy、app），每个账号独立密码/私钥凭据。WebShell 连接时弹出账号选择器，选中账号后使用对应凭据连接。

## Confirmed Facts

- 现状：`servers` 表单列存一个 `ssh_username` + 单个加密凭据（`ssh_credential_encrypted` + `credential_type`），WebShell 只连该固定账号
- 推荐方案已确认：
  1. **独立 `server_credentials` 表**（server_id + username + 加密凭据 + 类型 + 默认标记）
  2. **WebShell 连接弹账号选择器**（默认选中主账号）
  3. **账号跟随服务器授权**（能访问服务器即能用其全部账号，MVP 简化）
- 后端已有 Fernet 加解密（`encrypt_credential`/`decrypt_credential`）、asyncssh 凭据连接逻辑

## Requirements

- [ ] 新增 `server_credentials` 模型（id, server_id FK, username, credential_encrypted, credential_type, is_default, created_at）
- [ ] 服务器详情/编辑接口关联账号列表（兼容保留 servers.ssh_username 作主账号）
- [ ] 账号 CRUD API：`POST/GET/PUT/DELETE /api/servers/{id}/credentials`
- [ ] 同步出的服务器可补录账号
- [ ] WebShell 连接接口支持 `credential_id` 参数，用指定账号凭据连接；缺省用默认账号
- [ ] 前端服务器详情/编辑对话框：账号管理（增删改、设默认）
- [ ] WebShell 连接前弹账号选择器（多账号时）

## Acceptance Criteria

- [ ] 一台服务器可添加多个账号（root 密码 + deploy 私钥），互不影响
- [ ] 编辑/删除账号即时生效；设默认账号用于 WebShell 缺省连接
- [ ] WebShell 选择账号后以该账号凭据成功连接（密码与私钥均验证）
- [ ] 无账号回退旧逻辑（servers.ssh_username + 原凭据）
- [ ] 凭据加密存储不回显；账号列表不泄露密码/私钥

## Out of Scope

- 账号级 RBAC 授权（跟随服务器授权即可）、凭据轮换/过期、审计按账号统计（后续）
