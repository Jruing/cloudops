# 运维综合管理平台

统一管理阿里云 / 腾讯云 / AWS 服务器资产，RBAC 权限控制，WebShell 登录主机（含命令审计与终端录屏回放）。

## 技术栈

| 层 | 技术 |
|----|------|
| 后端 | FastAPI + SQLAlchemy 2.x + Alembic + asyncssh（uv 管理环境） |
| 前端 | Vue3 + Vite + TypeScript + Element Plus + Pinia + xterm.js |
| 数据库 | 开发 SQLite / 生产 MySQL |
| 部署 | Docker Compose（backend + frontend/nginx + mysql） |

## 目录结构

```
backend/     FastAPI 后端（app/ 下按 core/models/schemas/api/services/db 分层）
frontend/    Vue3 前端（src/ 下按 views/stores/api/router/directives 分层）
docker-compose.yml  生产部署编排
.env.example        环境变量模板
```

## 本地开发

### 后端（uv 管理）

```bash
cd backend
uv sync                       # 安装依赖
uv run uvicorn app.main:app --reload   # 启动，默认 SQLite
uv run pytest                 # 运行测试
```

- 首次启动自动建表并生成种子数据：管理员 `admin / admin123`（首次登录建议改密）
- 默认数据库 `backend/dev.db`（SQLite）

### 前端

```bash
cd frontend
npm install
npm run dev                   # http://localhost:5173，/api 代理到 :8000
```

## 生产部署（Docker Compose）

```bash
cp .env.example .env          # 修改其中所有密钥/密码（SECRET_KEY、FERNET_KEY 必填）
docker compose up -d --build
```

- 前端：http://<host>/（nginx，80 端口）
- 后端 API：http://<host>:8000/docs（Swagger）
- 数据库：MySQL 8（数据卷持久化）

生成密钥：

```bash
# JWT 签名密钥
openssl rand -hex 32

# 凭据加密密钥（FERNET_KEY，必填，否则已存 SSH 凭据重启后无法解密）
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

## 核心功能

- **服务器资产**：阿里云/腾讯云/AWS 云账号密钥加密入库，一键同步实例（来源标记 sync）；手动录入服务器（来源标记 manual），SSH 凭据 Fernet 加密存储
- **业务服务**：登记自研后台服务，与服务器多对多关联
- **用户权限**：JWT 登录 + RBAC（用户-角色-权限），角色绑定资源（服务器/业务服务），按钮级权限（前端 v-permission 指令 + 后端双重校验）
- **角色级 SSH 账号授权**：角色绑定服务器后可进一步限定该服务器上允许使用的 SSH 账号（`role_credential_bindings` 表）。允许账号 = {服务器主账号 `ssh_username`} ∪ {角色显式绑定的 ServerCredential 账号}；admin 角色全放行；多角色用户取并集。WebShell 连接与账号选择均按此限制
- **WebShell**：浏览器 xterm.js ⇄ WebSocket ⇄ asyncssh 代理连接，凭据不落地前端
- **审计**：连接会话记录、命令级日志、终端录屏回放（时间戳序列重放）

## 升级 / 迁移说明

> 适用于从旧版本升级到「角色级 SSH 账号授权」版本的环境。

1. **数据库升级**：执行 `uv run alembic upgrade head`（新增 `role_credential_bindings` 表，三外键均 `ON DELETE CASCADE`，唯一约束 `(role_id, server_id, credential_id)`）。SQLite 开发库也可直接重启后端由 `init_db()` 自动建表（幂等）。
2. **权限种子**：重启后执行种子数据（`init_db`/`seed_data` 幂等），新增权限码 `role:bind-credential`（绑定账号权限，button 类型）；admin 内置角色自动获得。
3. **严格模式（默认）**：升级后非主账号**默认不可用**——角色只绑定服务器、未配置账号绑定时，该角色成员仅能使用服务器主账号（`servers.ssh_username`）登录；其余 ServerCredential 账号需由管理员在「角色管理 → 资源」弹窗中逐台勾选后才放行。
4. **配置方式**：管理员进入「角色管理 → 资源绑定」，选择服务器后展开「SSH 账号授权」勾选允许的账号并保存；主账号恒可用无需勾选。若需禁用某个账号（如 root），将其从主账号与绑定中移除即可（服务器编辑页可改主账号）。
5. **回滚**：`uv run alembic downgrade -1` 可安全移除该表（仅删除绑定关系，不影响凭据/角色/服务器数据）。

## 已知限制（MVP）

- 命令审计基于终端输出流分析，无法 100% 精确识别命令边界
- 云同步为手动触发，无定时任务
- SSH 跳过 host key 校验（内网信任环境）
