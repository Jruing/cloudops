# 运维综合管理平台 — 实施计划

> 复杂任务：必须完成本文件并在 `task.py start` 前通过用户评审。

## 阶段总览

| 阶段 | 内容 | 交付物 | 验证 |
|------|------|--------|------|
| P0 | 项目脚手架 | backend/ + frontend/ 骨架、git 初始化 | 双端可启动 |
| P1 | 后端：认证 + RBAC | 用户/角色/权限 API、JWT、种子数据 | pytest 通过 |
| P2 | 后端：资产管理 | 服务器 CRUD、业务服务、云账号、三家同步 | pytest + 手动同步 |
| P3 | 后端：WebShell + 审计 | WebSocket 终端、会话/命令/录屏 | pytest + 手动连接 |
| P4 | 前端：框架 + 登录 + RBAC | Vite 工程、登录页、路由守卫、按钮指令 | 浏览器验证 |
| P5 | 前端：业务页面 | 服务器/服务/用户/角色/云/审计/终端页 | 浏览器验证 |
| P6 | 部署 | Dockerfile ×2、docker-compose.yml、nginx.conf、.env.example | compose up 通过 |

## P0 脚手架

- [ ] `git init` + `.gitignore`（Python、Node、.env、dev.db、__pycache__、node_modules）
- [ ] `backend/`：用 **uv** 初始化（`uv init`）+ `uv add` 管理依赖（fastapi, uvicorn[standard], sqlalchemy 2.x, alembic, pydantic-settings, python-jose/cryptography, passlib/bcrypt, asyncssh, alibabacloud_ecs20140526, tencentcloud-sdk-python, boto3, pymysql, pytest, httpx）；`uv.lock` 锁定版本
- [ ] `backend/app/` 按 design.md 目录结构建骨架（core/models/schemas/api/services/db/utils）
- [ ] `backend/app/core/config.py`：Pydantic Settings（DATABASE_URL、SECRET_KEY、FERNET_KEY、JWT_EXPIRE_MINUTES）
- [ ] `backend/app/db/session.py`：SQLAlchemy engine/session（SQLite/MySQL 切换）
- [ ] `frontend/`：`npm create vite@latest`（vue-ts 模板）+ 依赖（pinia, vue-router, element-plus, axios, xterm, @xterm/addon-fit）
- [ ] `frontend/vite.config.ts`：`/api`、`/ws` 代理到 `http://localhost:8000`
- 验证：`uv run uvicorn app.main:app` 启动返回健康检查；`npm run dev` 打开页面；`git init` 完成

## P1 后端：认证 + RBAC

- [ ] `models/user.py`：User、Role、Permission、UserRole、RolePermission、RoleResource
- [ ] `core/security.py`：bcrypt 密码哈希、JWT 签发/校验、Fernet 加解密工具
- [ ] `core/deps.py`：get_db、get_current_user、require_permission(code)、require_resource(type, id)
- [ ] `api/auth.py`：POST /api/auth/login、GET /api/auth/me（返回用户+权限码列表）、PUT /api/auth/password
- [ ] `api/users.py`：用户 CRUD、分配/移除角色、启用/禁用
- [ ] `api/roles.py`：角色 CRUD、角色-权限绑定、角色-资源绑定（server/business_service）
- [ ] `db/init_db.py`：建表 + 种子数据（admin 账号、内置角色：管理员/运维，内置权限项含按钮权限 server:sync/server:delete/server:create/webshell:connect 等）
- [ ] 测试：`tests/test_auth.py`、`tests/test_rbac.py`
- 验证：pytest 全绿；curl 登录拿 token、无权限 403

## P2 后端：资产管理 + 云同步

- [ ] `models/asset.py`：Server、BusinessService、ServerServiceLink
- [ ] `models/cloud.py`：CloudAccount
- [ ] `api/servers.py`：服务器 CRUD（手动录入 source=manual；更新 SSH 凭据；按权限过滤列表=只返回用户资源绑定的服务器）
- [ ] `api/services.py`：业务服务 CRUD + 与服务器多对多关联
- [ ] `api/clouds.py`：云账号 CRUD（密钥 Fernet 加密入库）、POST /api/clouds/{id}/sync 手动触发同步
- [ ] `services/sync/base.py`：`fetch_instances()` 抽象基类 + 结果标准化（统一字段：instance_id/name/ip/region/status/os）
- [ ] `services/sync/aliyun.py`：DescribeInstances → 标准化
- [ ] `services/sync/tencent.py`：DescribeInstances → 标准化
- [ ] `services/sync/aws.py`：boto3 describe_instances → 标准化
- [ ] 同步 upsert 逻辑：(provider, instance_id) 去重，source=sync，更新 last_sync_at
- [ ] 测试：`tests/test_assets.py`（CRUD+权限过滤）、`tests/test_sync.py`（mock 三家 SDK 返回）
- 验证：pytest 全绿；手动录入服务器；mock 同步三家实例入库

## P3 后端：WebShell + 审计

- [ ] `services/ssh_proxy.py`：asyncssh 连接封装（凭据解密、超时、连接池限制）
- [ ] `api/webshell.py` WebSocket：`/api/webshell/connect?server_id=X`
  - 鉴权：require_resource(server, X)；未授权拒绝
  - 双向转发：客户端→SSH stdin；SSH stdout→客户端
  - 终端 resize 消息处理
- [ ] 审计写入：会话开始/结束 → webshell_sessions；命令捕获（输出流分析）→ command_logs；终端输出序列（带时间戳）→ session_recordings
- [ ] `api/webshell.py` REST：GET 会话列表、GET 会话命令日志、GET 会话回放数据（按时间戳重放）
- [ ] 审计查询权限：仅 audit:view 权限角色
- [ ] 测试：`tests/test_webshell.py`（mock asyncssh 连接、鉴权拒绝、审计写入）
- 验证：pytest 全绿；浏览器连本地 SSH 目标主机成功；审计数据可查可回放

## P4 前端：框架 + 登录 + RBAC

- [ ] 路由表 + 守卫（未登录→login；无菜单权限→403 页）
- [ ] Pinia stores：auth（token、用户、权限码）、permission（菜单/按钮）
- [ ] axios 封装：baseURL、token 注入、401 自动登出、统一错误提示
- [ ] 登录页（表单 + 提交 + 跳转）
- [ ] 布局：侧边栏菜单（按权限过滤）+ 顶栏（用户信息/登出）
- [ ] `directives/permission.ts`：`v-permission` 指令（无权限移除 DOM）
- 验证：登录/登出流程通；不同角色菜单与按钮不同

## P5 前端：业务页面

- [ ] 服务器管理页：列表（来源/云厂商/状态标签）、手动录入表单、编辑/删除、绑定 SSH 凭据、WebShell 入口按钮
- [ ] 业务服务页：列表 + CRUD + 关联服务器（多选）
- [ ] 云账号页：CRUD + 同步按钮 + 同步结果反馈
- [ ] 用户管理页：列表 + CRUD + 分配角色
- [ ] 角色管理页：列表 + CRUD + 权限勾选树 + 资源绑定（选择服务器/业务服务）
- [ ] 审计页：会话列表 + 命令日志详情 + 录屏回放视图
- [ ] WebShell 页：xterm.js 终端 + WebSocket + resize + 连接状态提示
- 验证：全流程浏览器走通（管理员建角色→绑定资源→建用户→分配角色→用户登录→只能看授权服务器→WebShell 连接→审计可见）

## P6 部署

- [ ] `backend/Dockerfile`（python:3.12-slim + uvicorn）
- [ ] `frontend/Dockerfile`（node 构建 → nginx:alpine 托管）
- [ ] `frontend/nginx.conf`（SPA fallback + /api、/ws 代理）
- [ ] `docker-compose.yml`（backend、frontend、mysql:8 + 数据卷）
- [ ] `.env.example`（DATABASE_URL、SECRET_KEY、FERNET_KEY、MYSQL_*）
- [ ] `backend` 启动 init_db（建表 + 种子数据）
- 验证：`docker compose up -d` 全绿；浏览器经 nginx 访问；WebShell 可用

## 全局校验命令

```bash
# 后端
cd backend && uv run pytest                  # 全部单测
cd backend && uv run uvicorn app.main:app --reload   # 开发启动（uv 管理环境）

# 前端
cd frontend && npm run build              # 类型检查 + 构建
cd frontend && npm run dev                # 开发启动

# 部署
docker compose up -d --build              # 一键部署
docker compose logs -f backend            # 日志
```

## 风险点 / 回滚点

- **P3 WebSocket + asyncssh**：并发与断线问题 → 限制并发会话数；回滚=保留 paramiko 方案（同步线程池）
- **P3 命令审计**：识别准确率有限 → MVP 接受，文档标注限制
- **P2 云 SDK**：三 SDK 依赖重、API 差异 → 全部 mock 测试先行，真实密钥后补
- **迁移**：每阶段结束跑 `alembic revision` 固化 schema；回滚 `alembic downgrade -1`

## task.py start 前置检查

- [ ] prd.md 验收标准全部可测
- [ ] design.md 评审通过
- [ ] 用户批准最终规划总结
- [ ] implement.jsonl / check.jsonl 已录入 spec 与 research 条目
