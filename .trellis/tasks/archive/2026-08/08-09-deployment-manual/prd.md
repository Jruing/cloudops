# 编写部署手册（Docker Compose + 裸机，前端 nginx）

## Goal

为「运维综合管理平台」（FastAPI 后端 + Vue3 前端 + MySQL 8）编写一份**详细的生产部署手册**，覆盖 Docker Compose 部署与裸机部署两条路径，前端均采用 nginx 托管。手册写入仓库 `docs/deployment.md`，作为运维部署的标准操作文档。

## Background / 已确认事实（来自代码库）

- 架构：`backend/`（FastAPI + SQLAlchemy 2.x + Alembic，uv 管理环境）+ `frontend/`（Vue3 + Vite + TS + Element Plus + Pinia + xterm.js）+ MySQL 8。
- Compose 编排：`docker-compose.yml` 定义 backend(:8000)、frontend/nginx(:80)、mysql:8.0 三服务，`mysql_data` 卷持久化，backend 依赖 mysql healthy。
- 前端镜像：node:24-alpine 构建 → nginx:1.27-alpine 托管 `dist/`；`nginx.conf` 含 SPA history fallback、`/api/` REST 反代、`/api/webshell/` WebSocket 升级（read timeout 3600s）、`/assets/` 7d 缓存。
- 后端镜像：python:3.12-slim + uv，启动命令 `uvicorn app.main:app --host 0.0.0.0 --port 8000`；lifespan 中 `init_db()` 自动建表 + `seed_data()` 生成管理员种子数据。
- 环境变量模板 `.env.example`：`MYSQL_ROOT_PASSWORD`/`MYSQL_DATABASE`/`MYSQL_USER`/`MYSQL_PASSWORD`/`SECRET_KEY`/`FERNET_KEY`/`ADMIN_USERNAME`/`ADMIN_PASSWORD`。
- 密钥要求：`SECRET_KEY`（`openssl rand -hex 32`）、`FERNET_KEY`（Fernet base64，生产必填，否则已存 SSH 凭据重启后无法解密）。
- 健康检查端点：`GET /api/health` → `{"status": "ok"}`。
- 开发代理：Vite dev server 将 `/api`（含 ws）代理到 `localhost:8000`；生产由 nginx 同源反代，后端 CORS 全放开（生产靠 nginx 同源）。
- 已知限制：SSH 跳过 host key 校验（内网信任环境）、云同步为手动触发、命令审计基于终端输出流分析。

## Requirements

- R1 手册位置：`docs/deployment.md`（仓库内），中文编写。
- R2 包含 Docker Compose 部署完整流程：前置条件、`.env` 配置（含密钥生成命令）、构建启动、验证（健康检查 / 页面 / WebShell）、常见故障排查。
- R3 包含裸机部署完整流程：**MySQL 裸机安装**（apt 安装 mysql-server + 建库建用户）、后端（uv 安装依赖 + systemd 服务 + uvicorn）、前端（npm build + nginx 托管 dist + 反代配置），整条链路不依赖 Docker。
- R4 两套部署均给出 nginx 配置：SPA fallback、`/api/` REST 反代、`/api/webshell/` WebSocket 升级、`/assets/` 缓存。
- R5 包含 HTTPS 配置示例（证书申请/自签或 Let's Encrypt、443 监听、WebSocket 走 wss）。
- R6 包含升级 / 回滚 / 备份章节：数据库备份恢复（mysqldump）、镜像/代码升级步骤、回滚策略。
- R7 包含生产环境安全基线：密钥更换、默认管理员改密、端口暴露最小化、防火墙建议。
- R8 手册命令可直接复制执行，关键步骤含预期输出/验证方式。

## Acceptance Criteria

- [ ] `docs/deployment.md` 存在，结构完整（目录、Docker Compose 部署、裸机部署、nginx、HTTPS、升级/回滚/备份、故障排查、安全基线）。
- [ ] Docker Compose 章节的命令与 `docker-compose.yml`、`.env.example`、`frontend/nginx.conf` 实际内容一致。
- [ ] 裸机章节命令完整可执行（MySQL 安装建库 → 后端依赖 + systemd → 前端 build + nginx），链路不依赖 Docker。
- [ ] nginx 章节同时覆盖 Docker 内 nginx.conf 与裸机宿主 nginx 配置，包含 WebSocket 升级与 SPA fallback。
- [ ] HTTPS 章节含证书获取与 443 配置示例，WebSocket 升级为 wss。
- [ ] 升级/回滚/备份章节含 mysqldump 备份恢复命令与回滚步骤。
- [ ] 所有密钥生成、环境变量引用与 README.md / .env.example 一致。

## Out of Scope

- 不改动任何代码、Dockerfile、nginx.conf、docker-compose.yml（除非发现文档与实现不一致需修正，另行确认）。
- 不提供 Kubernetes / 云厂商托管服务（RDS、SLB 等）部署方案。
- 不做 CI/CD 流水线配置。
- 不覆盖 Windows / macOS 生产部署。

## 已确认决策

- 手册位置：`docs/deployment.md`，中文。
- 覆盖范围：Docker Compose 部署 **和** 裸机部署（含 MySQL 裸机安装、升级/回滚/备份章节）都要。
- 裸机章节 MySQL：包含裸机安装（推荐方案，链路完整不依赖 Docker）。
- 裸机章节目标操作系统：**Ubuntu 22.04 LTS（apt）为主**，与项目镜像的 Debian 系风格一致；RHEL 系差异以附注形式简要提示。
