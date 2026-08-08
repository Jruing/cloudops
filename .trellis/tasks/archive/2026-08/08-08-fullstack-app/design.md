# 运维综合管理平台 — 技术设计

## 1. 架构总览

```
┌─────────────┐     HTTPS/WSS      ┌──────────────────┐
│  Vue3 前端   │ ────────────────► │   FastAPI 后端    │
│ (Vite/TS)   │  REST + WebSocket │  (SQLAlchemy)    │
└─────────────┘                   └───────┬──────────┘
                                          │
                            ┌─────────────┼─────────────┐
                            ▼             ▼             ▼
                       ┌─────────┐   ┌────────┐   ┌──────────┐
                       │ MySQL   │   │ 目标主机 │   │ 云厂商 API │
                       │ (生产)   │   │ (SSH)  │   │ 阿里/腾讯/AWS│
                       │ SQLite  │   └────────┘   └──────────┘
                       │ (开发)   │
                       └─────────┘
```

- **前后端分离**：代码独立（`backend/` 与 `frontend/` 两个目录/仓库），开发时 Vite 代理 `/api` 到 FastAPI，WebSocket 直连后端。
- **部署**：Docker Compose（backend + frontend(nginx) + mysql 三个服务）；开发环境后端直接跑 SQLite。
- **WebShell 链路**：浏览器 xterm.js ⇄ 前端 WebSocket ⇄ FastAPI WebSocket 端点 ⇄ asyncssh 连接目标主机；数据流经后端，便于审计。

## 2. 后端设计（FastAPI + SQLAlchemy 2.x + Alembic）

### 2.1 目录结构

```
backend/
├── app/
│   ├── main.py                 # FastAPI 入口，路由注册，CORS，启动事件
│   ├── core/
│   │   ├── config.py           # Pydantic Settings（环境变量：DATABASE_URL、SECRET_KEY、加密密钥等）
│   │   ├── security.py         # JWT 签发/校验、密码哈希、凭据加解密(Fernet)
│   │   └── deps.py             # 依赖注入：get_db、get_current_user、require_permission
│   ├── models/                 # SQLAlchemy ORM 模型
│   │   ├── user.py             # User、Role、Permission、UserRole、RolePermission
│   │   ├── asset.py            # Server、BusinessService、ServerServiceLink
│   │   ├── cloud.py            # CloudAccount（各云 API 密钥）
│   │   ├── webshell.py         # WebShellSession、CommandLog、SessionRecording
│   │   └── audit.py            # 操作审计（预留）
│   ├── schemas/                # Pydantic v2 模型（请求/响应）
│   ├── api/
│   │   ├── auth.py             # 登录、刷新、当前用户
│   │   ├── users.py            # 用户 CRUD、分配角色
│   │   ├── roles.py            # 角色 CRUD、角色-权限、角色-资源绑定
│   │   ├── servers.py          # 服务器 CRUD（手动录入）
│   │   ├── services.py         # 业务服务 CRUD + 服务器关联
│   │   ├── clouds.py           # 云厂商账号管理 + 触发同步
│   │   └── webshell.py         # WebSocket 终端、会话列表、审计查询/回放
│   ├── services/               # 业务逻辑层
│   │   ├── sync/
│   │   │   ├── base.py         # 云同步抽象基类
│   │   │   ├── aliyun.py       # 阿里云 ECS 同步
│   │   │   ├── tencent.py      # 腾讯云 CVM 同步
│   │   │   └── aws.py          # AWS EC2 同步 (boto3)
│   │   └── ssh_proxy.py        # asyncssh 代理连接、凭据解密
│   ├── db/
│   │   ├── session.py          # engine/session 工厂（按 DATABASE_URL 切换 SQLite/MySQL）
│   │   └── init_db.py          # 建表、种子数据（管理员账号、内置角色/权限）
│   └── utils/
├── alembic/                    # 数据库迁移
├── tests/
├── pyproject.toml + uv.lock          # uv 管理依赖与虚拟环境（uv init / uv add / uv run）
└── Dockerfile
```

### 2.2 数据模型

**RBAC 权限模型**（经典 RBAC + 资源绑定 + 按钮权限）：

- `users`（id, username, password_hash, display_name, email, is_active, created_at）
- `roles`（id, name, code, description, is_builtin）
- `permissions`（id, code, name, type）— `type` ∈ {menu, button, api}；按钮权限即 `type=button` 的权限项（如 `server:sync`、`server:delete`、`webshell:connect`）
- `user_roles`（user_id, role_id）— 用户-角色多对多
- `role_permissions`（role_id, permission_id）— 角色-权限多对多
- `role_resources`（role_id, resource_type, resource_id）— **角色与资源绑定**：`resource_type` ∈ {server, business_service}，`resource_id` 指向对应资源；权限校验 = 用户角色含该资源
- `users` 内置账号：admin（初始化种子数据创建，默认密码首次登录强制改密）

**资产模型**：

- `servers`（id, name, ip, region, cloud_provider ∈ {aliyun, tencent, aws, manual}, instance_id（云实例ID，手动录入可空）, source ∈ {sync, manual}, ssh_port, ssh_username, ssh_credential_encrypted（Fernet 加密）, os, status, remark, created_at, updated_at）
  - 云同步时以 `(cloud_provider, instance_id)` 唯一去重，更新实例状态
  - `source` 区分同步/手动录入
- `business_services`（id, name, code, description, port, status, created_at）
- `server_services`（server_id, service_id）— 服务器-业务服务多对多（一个服务可部署多台服务器）

**云账号模型**：

- `cloud_accounts`（id, provider, name, access_key_encrypted, secret_key_encrypted, regions, last_sync_at, enabled）

**WebShell 审计模型**：

- `webshell_sessions`（id, user_id, server_id, started_at, ended_at, status）
- `command_logs`（id, session_id, command, executed_at, exit_code）— 命令级审计
- `session_recordings`（id, session_id, data, format）— 录屏回放数据（终端输出序列，按时间戳记录；回放时按序重放）

### 2.3 认证与鉴权

- JWT（access token 短期 + refresh token 可选），密码 bcrypt 哈希
- 鉴权依赖：`get_current_user`（校验 JWT）→ `require_permission(code)`（校验角色-权限）→ `require_resource(resource_type, resource_id)`（校验角色-资源绑定）
- 按钮权限：登录后 `/api/auth/me` 返回用户权限码列表，前端据此控制按钮显隐

### 2.4 云厂商同步

- 抽象基类 `CloudSyncProvider`：`fetch_instances(account) -> list[dict]`，三家实现：
  - 阿里云：`alibabacloud_ecs20140526` SDK（DescribeInstances）
  - 腾讯云：`tencentcloud-sdk-python`（DescribeInstances）
  - AWS：`boto3`（describe_instances）
- 同步流程：读取云账号 → 调 API 拉取实例 → upsert 到 `servers`（source=sync）→ 更新 `last_sync_at`；同步为**手动触发**（管理员点按钮），不做定时任务（MVP）
- 同步出的服务器不含 SSH 凭据，需管理员在平台上补充/绑定凭据后方可 WebShell

### 2.5 WebShell 与审计

- 技术选型：**asyncssh**（异步 SSH 库，天然适配 FastAPI WebSocket 事件循环）或 paramiko；推荐 asyncssh
- 前端：**xterm.js** + @xterm/addon-fit
- 流程：用户点"连接" → 前端 WebSocket 连 `ws://backend/api/webshell/connect?server_id=X` → 后端校验 `require_resource(server, X)` → 解密 SSH 凭据 → asyncssh 连目标主机 → 双向转发数据
- 审计实现：
  - 会话开始/结束 → `webshell_sessions`
  - 命令捕获：SSH channel 输出流中识别命令提示符后的输入行（或通过 PTY 回显分析），记录到 `command_logs`
  - 录屏：将终端输出（含时间戳）追加写入 `session_recordings`；回放端点按时间戳重放输出序列
  - 审计数据仅管理员/有审计权限角色可查看

### 2.6 数据库切换

- `DATABASE_URL` 环境变量控制：开发 `sqlite:///./dev.db`，生产 `mysql+pymysql://user:pass@mysql:3306/ops`（Compose 内）
- SQLAlchemy 2.x 声明式 + Alembic 迁移；SQLite/MySQL 差异（如 JSON、长文本）在模型中规避

## 3. 前端设计（Vue3 + Vite + TypeScript）

### 3.1 目录结构

```
frontend/
├── src/
│   ├── main.ts
│   ├── App.vue
│   ├── router/                 # 路由 + 守卫（登录校验、角色/权限拦截）
│   ├── stores/                 # Pinia：auth（用户/权限码）、permission、app
│   ├── api/                    # axios 封装 + 各模块 API（auth/user/role/server/service/cloud/audit）
│   ├── views/
│   │   ├── login/
│   │   ├── dashboard/
│   │   ├── server/             # 服务器列表/详情（手动录入、云同步入口、WebShell 入口）
│   │   ├── service/            # 业务服务管理
│   │   ├── user/               # 用户管理
│   │   ├── role/               # 角色管理（权限分配、资源绑定）
│   │   ├── cloud/              # 云账号管理 + 同步
│   │   └── audit/              # 审计列表 / 回放
│   ├── components/             # 通用组件、WebShellTerminal.vue
│   ├── directives/             # v-permission 按钮权限指令
│   ├── utils/
│   └── types/
├── vite.config.ts              # /api 代理 → http://localhost:8000
├── Dockerfile                  # nginx 静态托管 + SPA fallback
└── nginx.conf
```

### 3.2 关键设计

- UI 库：Element Plus（管理后台成熟生态）
- 按钮权限：自定义指令 `v-permission="'server:delete'"`，无权限则移除元素；登录后从 `/api/auth/me` 拉取权限码列表存 Pinia
- 路由守卫：未登录跳登录页；按菜单权限过滤侧边栏
- WebShell 页：xterm.js 挂载 + WebSocket；支持 resize（发送终端尺寸）、断线重连提示
- 状态管理：Pinia（auth/permission 持久化到 localStorage）

## 4. Docker Compose 部署

```yaml
services:
  backend:    # fastapi + uvicorn，暴露 8000
  frontend:   # nginx 托管 dist，代理 /api 与 /ws 到 backend，暴露 80
  mysql:      # mysql:8，挂载数据卷
```

- 环境变量通过 `.env` 注入（DATABASE_URL、SECRET_KEY、凭据加密密钥 FERNET_KEY）
- 前端 nginx 配置：SPA history 路由 fallback + `/api`、`/ws` 反向代理
- 首次启动：backend 启动时 `init_db` 创建表 + 种子数据（admin 账号、内置角色、权限项）

## 5. 重要权衡与决策记录

| 决策 | 选择 | 理由/权衡 |
|------|------|-----------|
| SSH 库 | asyncssh | 原生异步，适配 WebSocket；备选 paramiko（同步，需线程池） |
| 命令审计 | 输出流分析捕获 | 实现简单；无法 100% 精确识别每条命令边界（后续可换 PTY 层拦截） |
| 录屏 | 终端输出序列存储 | 轻量可回放；文件体积小于真实录屏视频，后续可换 castv2 格式 |
| 云同步 | 手动触发 | MVP 不做定时任务；后续加 Celery/APScheduler |
| UI 库 | Element Plus | 国内生态、中后台组件全 |
| 凭据加密 | Fernet (cryptography) | 对称加密简单可靠；密钥经环境变量注入 |
| 数据库 | SQLAlchemy 双引擎 | 开发 SQLite 零依赖；生产 MySQL 兼容 |
| 项目/环境管理 | uv | 快速依赖解析与锁定（uv.lock）、统一虚拟环境；替代 poetry/venv |

## 6. 风险与回滚

- **WebSocket + asyncssh 稳定性**：断线重连、超时、并发连接上限（MVP 限制并发会话数）
- **命令审计准确性**：MVP 接受"尽力而为"，明确标注为已知限制
- **凭据安全**：加密密钥泄露=凭据泄露；密钥只经环境变量，不进代码库
- **云厂商 SDK 差异**：三家返回字段标准化在同步基类中统一映射
- 回滚点：Alembic downgrade；Compose 版本回退镜像 tag
