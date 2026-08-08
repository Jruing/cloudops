# 审计记录登录服务器的 SSH 用户

## Goal

审计会话记录中补充"登录用户"——即本次 WebShell 实际使用的 **SSH 账号**（如 root/ubuntu，来自 server_credentials 或服务器主账号），区别于平台登录用户。

## Confirmed Facts

- `webshell_sessions` 现有字段：user_id（平台用户）、server_id、started_at、ended_at、status
- WebShell 连接逻辑（`ssh_proxy.connect_server`）已能确定实际 SSH 用户名：
  - 指定 `credential_id` → 用该账号的 `username`
  - 缺省 → 用 `servers.ssh_username`（主账号）
- 审计列表接口 `GET /api/webshell/sessions` 返回平台用户名，前端审计页有"用户"列

## Requirements

- [ ] `webshell_sessions` 加 `ssh_username` 字段（String(64)，记录连接时实际 SSH 用户）
- [ ] Alembic 迁移生成
- [ ] `create_session_record` 接收并写入 ssh_username
- [ ] WebShell 连接处：从 connect_server 结果/参数确定 ssh_username 并传入
- [ ] 会话列表接口返回 `ssh_username`
- [ ] 前端审计页表格加"登录用户"列

## Acceptance Criteria

- [ ] 用指定账号（credential_id）连接后，审计记录的 ssh_username = 该账号用户名
- [ ] 缺省连接时，ssh_username = 服务器主账号（servers.ssh_username）
- [ ] 审计列表接口与页面展示 ssh_username 列

## Out of Scope

- 按 SSH 用户统计/过滤（后续）、命令级 SSH 用户归属
