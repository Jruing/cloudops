# SFTP 文件管理（上传/目录浏览/下载）

## Goal

为运维综合管理平台增加 SFTP 文件管理能力：用户从 Web 界面对有 SSH 访问权的服务器进行**文件上传、目录浏览、文件下载**。复用现有 SSH 凭据体系与权限模型，被管主机零安装，无新增权限模型。

## Background / Confirmed Facts

- 后端 FastAPI，已依赖 `asyncssh`（原生支持 SFTP `start_sftp_client`）；WebShell 已通过 SSH 连接被管主机。
- `backend/app/services/ssh_proxy.py::connect_server()` 统一连接：服务器主账号或角色绑定凭据（`credential_id`），含解密、超时、并发名额（`acquire_slot`/`release_slot`，上限 `MAX_CONCURRENT_SESSIONS=50`）。
- 权限模型：`has_resource(user, "server", server_id)`（服务器级）+ `allowed_credential_ids(db, user, server_id)`（账号级），WebSocket 入口同样只做这两层校验；前端按钮用 `v-permission="'webshell:connect'"`。
- 审计模型：`WebShellSession`/`CommandLog`/`SessionRecording`（`backend/app/models/webshell.py`）；审计页 `frontend/src/views/audit/index.vue` 展示会话列表 + 命令抽屉，路由 `meta.permission='menu:audit'`，API 权限码 `audit:view`。
- 前端模式：路由 `terminal/:serverId?credential_id=`（子页无 menu 权限）；服务器页 WebShell 按钮 → 账号选择弹窗 → `router.push`；API 统一走 `frontend/src/api/index.ts` 的 `http` 实例（axios）。
- 配置：`backend/app/core/config.py` Settings 注入（环境变量/.env）；测试用 pytest + 内存 SQLite + TestClient（`backend/tests/conftest.py`）。
- **nginx 现状**：`frontend/nginx.conf` 的 `/api/` 代理无 `client_max_body_size`（nginx 默认 1MB），无 `proxy_read/send_timeout`（默认 60s）—— 上传必须同步放开。

## Requirements

- R1 协议 SFTP，复用 `connect_server()` 连接逻辑（主账号或 `credential_id` 角色绑定账号）。
- R2 目录浏览：`GET /api/sftp/list`，从 `/` 自由导航整个文件系统（Q2 决策：不做路径 jail，与 SSH 信任模型一致），展示名称/类型/大小/修改时间。
- R3 上传：`POST /api/sftp/upload`，multipart 流式分块写远端，浏览器端 XHR 进度（axios `onUploadProgress`，零后端改动）。
- R4 下载：`GET /api/sftp/download`，后端代理流式返回单文件，浏览器原生进度。
- R5 入口：服务器页「文件」按钮（复用 `webshell:connect` 权限码 + 账号选择弹窗）→ 独立文件管理页 `/sftp/:serverId?credential_id=`。
- R6 审计：新建 `FileTransferLog`，记录操作人/服务器/账号/方向/路径/文件名/大小/结果/时间；审计页加「文件传输」标签展示（API `audit:view` 保护）。
- R7 安全与稳定性：`SFTP_MAX_UPLOAD_SIZE`（默认 500MB，可配置，将来 2G 仅改配置）、`SFTP_OP_TIMEOUT`（默认 300s，可配置）超时保护；传输占用并发名额并在 finally 释放；路径规范化（去 NUL/控制字符、折叠斜杠、`realpath` 解析）；nginx 同步加 `client_max_body_size 500m` + 代理超时。

## Acceptance Criteria

- [ ] AC1 有权限用户从服务器页「文件」按钮进入文件管理页，选择服务器与账号后看到远端目录列表（名称/类型/大小/修改时间）。
- [ ] AC2 可逐级进入子目录、返回上级（含 `..`），面包屑展示当前路径。
- [ ] AC3 上传本地文件到当前目录成功，列表刷新可见；超 500MB（或配置值）给出明确错误（413/明确提示）；上传有进度条。
- [ ] AC4 下载远端文件成功且内容一致；文件不存在/无权限给出明确错误。
- [ ] AC5 无服务器访问权（`has_resource` 拒绝）与未授权账号（`allowed_credential_ids` 拒绝）均被拒；未登录 401。
- [ ] AC6 上传/下载成功与失败均写入 `FileTransferLog`，审计页「文件传输」标签可查看。
- [ ] AC7 新增后端 pytest 用例通过（含 SFTP 列表/上传/下载往返 + 权限/大小限制拒绝路径），现有用例不回归；`npm run build` 通过。

## Out of Scope

- 目录打包下载（zip）、远端删除/重命名/新建目录。
- 标准 FTP/FTP(S) 协议、断点续传、秒传。
- WebShell 终端内嵌文件操作；上传进度服务端精确回传（用浏览器端 XHR 进度替代）。

## Key Decisions (已确认)

| # | 决策 | 结论 |
|---|------|------|
| Q1 | 上传上限 | 默认 500MB，`SFTP_MAX_UPLOAD_SIZE` 可配置；流式设计保证调 2G 仅改配置；nginx 必须同步放开（当前默认 1MB 是阻塞项） |
| Q2 | 浏览范围 | 整个文件系统，从 `/` 导航，不做路径 jail |
| Q3 | 进度反馈 | 上传用 axios `onUploadProgress`（零后端改动）；下载用浏览器原生 |
| Q4 | 审计 | 新建 `FileTransferLog` + 审计页「文件传输」标签 |

## Open Questions

无（已全部解决）。
