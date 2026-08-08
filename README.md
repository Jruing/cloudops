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
- **WebShell**：浏览器 xterm.js ⇄ WebSocket ⇄ asyncssh 代理连接，凭据不落地前端
- **审计**：连接会话记录、命令级日志、终端录屏回放（时间戳序列重放）

## 已知限制（MVP）

- 命令审计基于终端输出流分析，无法 100% 精确识别命令边界
- 云同步为手动触发，无定时任务
- SSH 跳过 host key 校验（内网信任环境）
