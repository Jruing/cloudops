# 运维综合管理平台 部署手册

> 适用版本：仓库当前 `master` 分支代码
> 更新日期：2026-08-09
> 部署方式：**Docker Compose**（推荐）与**裸机部署**（Ubuntu 22.04 LTS）两种，前端均由 **nginx** 托管

---

## 目录

1. [架构与端口概览](#1-架构与端口概览)
2. [前置条件](#2-前置条件)
3. [密钥与环境变量准备](#3-密钥与环境变量准备)
4. [方式一：Docker Compose 部署](#4-方式一docker-compose-部署)
5. [方式二：裸机部署（Ubuntu 22.04）](#5-方式二裸机部署ubuntu-2204)
6. [nginx 配置详解](#6-nginx-配置详解)
7. [HTTPS 配置](#7-https-配置)
8. [升级 / 回滚 / 备份](#8-升级--回滚--备份)
9. [生产安全基线](#9-生产安全基线)
10. [常见故障排查](#10-常见故障排查)

---

## 1. 架构与端口概览

### 1.1 架构

```
                         ┌──────────────────────────────┐
                         │         nginx (前端托管)       │
                         │  :80/:443                     │
                         │  ├─ /            → 静态 dist/  │
                         │  ├─ /assets/     → 静态缓存 7d │
                         │  ├─ /api/        → 后端 REST    │
                         │  └─ /api/webshell/ → WebSocket │
                         └──────────┬───────────────────┘
                                    │ 反向代理
                         ┌──────────▼───────────────────┐
                         │    FastAPI 后端 (uvicorn)      │
                         │    :8000                      │
                         │    init_db() 自动建表+种子数据  │
                         └──────────┬───────────────────┘
                                    │ SQLAlchemy
                         ┌──────────▼───────────────────┐
                         │         MySQL 8.0             │
                         │    ops_platform 库            │
                         └──────────────────────────────┘
```

- 浏览器 → nginx（80/443）→ 后端（8000），**同源部署**，前端不直接暴露 8000 端口。
- WebShell 走 WebSocket：`/api/webshell/connect`，nginx 需配置 Upgrade 头转发。

### 1.2 端口清单

| 端口 | 服务 | 说明 |
|------|------|------|
| 80 / 443 | nginx | 前端页面 + 反向代理 + WebSocket；生产建议仅暴露这两个 |
| 8000 | FastAPI 后端 | 仅内网/本机可访问，不对外暴露 |
| 3306 | MySQL | 仅内网/本机可访问，不对外暴露 |

---

## 2. 前置条件

| 部署方式 | 要求 |
|----------|------|
| Docker Compose | Docker Engine ≥ 20.10 + Docker Compose v2（`docker compose` 子命令） |
| 裸机 | Ubuntu 22.04 LTS；Python ≥ 3.12；Node.js ≥ 22.12（构建前端用，Vite 8 要求）；nginx ≥ 1.18；MySQL 8.0 |
检查 Docker 环境：

```bash
docker --version
docker compose version
```

> RHEL/CentOS（Rocky/Alma）差异：包管理用 `dnf`，MySQL 用官方 yum 源（`mysql80-community`），systemd 单元文件写法一致。本文以 Ubuntu 22.04 为主。

---

## 3. 密钥与环境变量准备

> ⚠️ **生产环境必须先生成并替换所有默认密钥/密码，否则存在严重安全风险。**

### 3.1 生成密钥

```bash
# JWT 签名密钥（64 位十六进制）
openssl rand -hex 32
# 示例输出: 3f8b2c1a9d4e7f6a5b3c2d1e0f9a8b7c6d5e4f3a2b1c0d9e8f7a6b5c4d3e2f1a0

# 凭据加密密钥 FERNET_KEY（base64，生产必填）
python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
# 示例输出: xxxxxxxx-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx=
```

> `FERNET_KEY` 为空时，后端每次启动都会生成新密钥，**已存储的 SSH 凭据将无法解密**。生产必须显式设置并妥善保管（丢失后已存凭据不可恢复）。

### 3.2 数据库密码

生成 3 个高强度密码（可用 `openssl rand -base64 18`）：

| 变量 | 用途 |
|------|------|
| `MYSQL_ROOT_PASSWORD` | MySQL root 密码 |
| `MYSQL_PASSWORD` | 应用账号 `ops` 的密码（与 root 不同） |
| `ADMIN_PASSWORD` | 平台内置管理员初始密码（登录后建议立即修改） |

---

## 4. 方式一：Docker Compose 部署

### 4.1 获取代码

```bash
git clone <你的仓库地址> ops-platform
cd ops-platform
```

### 4.2 配置 .env

```bash
cp .env.example .env
vim .env
```

按第 3 节生成的值修改 `.env`：

```dotenv
# ── 数据库（生产 MySQL）──
MYSQL_ROOT_PASSWORD=<你的root密码>
MYSQL_DATABASE=ops_platform
MYSQL_USER=ops
MYSQL_PASSWORD=<你的应用密码>

# ── 后端安全 ──
SECRET_KEY=<openssl rand -hex 32 的输出>
FERNET_KEY=<Fernet.generate_key() 的输出>

# ── 内置管理员 ──
ADMIN_USERNAME=admin
ADMIN_PASSWORD=<你的管理员初始密码>
```

> `.env` 已被 `.gitignore` 忽略，不会提交到仓库；**严禁**把真实密钥提交进 git。

### 4.3 构建并启动

```bash
docker compose up -d --build
```

首次构建会拉取镜像并编译前端（约几分钟）。启动顺序：mysql（健康检查通过）→ backend（自动建表+种子数据）→ frontend。

### 4.4 验证

```bash
# 查看容器状态（mysql 应为 healthy，backend/frontend 为 running）
docker compose ps
# 后端健康检查
curl http://localhost:8000/api/health
# 预期: {"status":"ok"}

# 前端页面
curl -I http://localhost/
# 预期: HTTP/1.1 200 OK
```

浏览器访问 `http://<服务器IP>/`，使用 `ADMIN_USERNAME` / `ADMIN_PASSWORD` 登录，然后：

1. 进入「云账号」添加云厂商密钥，测试同步；
2. 添加一台服务器（或同步实例），点击 WebShell 验证终端连接与命令审计。

### 4.5 日常运维命令

```bash
docker compose logs -f backend      # 跟踪后端日志
docker compose logs -f frontend     # 跟踪 nginx 日志
docker compose restart backend      # 重启后端
docker compose down                 # 停止（保留数据卷）
docker compose down -v              # 停止并删除数据卷（⚠️ 会清空数据库！）
```

---

## 5. 方式二：裸机部署（Ubuntu 22.04）

> 整条链路不依赖 Docker：MySQL 原生安装 + 后端 systemd 托管 + nginx 托管前端。

### 5.1 系统准备

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y curl git build-essential
```

### 5.2 安装 MySQL 8.0

```bash
sudo apt install -y mysql-server
sudo systemctl enable --now mysql
sudo systemctl status mysql      # 应为 active (running)
```

执行安全初始化（设置 root 密码、移除匿名用户）：

```bash
sudo mysql_secure_installation
```

创建应用数据库与账号（用 root 登录）：

```bash
sudo mysql -u root -p

-- 在 MySQL 提示符中执行：
CREATE DATABASE ops_platform CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'ops'@'localhost' IDENTIFIED BY '<你的应用密码>';
CREATE USER 'ops'@'127.0.0.1' IDENTIFIED BY '<你的应用密码>';
GRANT ALL PRIVILEGES ON ops_platform.* TO 'ops'@'localhost';
GRANT ALL PRIVILEGES ON ops_platform.* TO 'ops'@'127.0.0.1';
FLUSH PRIVILEGES;
EXIT;
```

> 本机部署只需 `localhost`/`127.0.0.1` 两个账号即可；后端通过 TCP 连 `127.0.0.1:3306`。

验证：

```bash
mysql -u ops -p -h 127.0.0.1 -e "SELECT VERSION();"
```

### 5.3 安装 Python 3.12 与 uv

Ubuntu 22.04 自带 Python 3.10，需单独安装 3.12：

```bash
sudo apt install -y software-properties-common
sudo add-apt-repository ppa:deadsnakes/ppa -y
sudo apt update
sudo apt install -y python3.12 python3.12-venv python3.12-dev

# 安装 uv（官方脚本）
curl -LsSf https://astral.sh/uv/install.sh | sh
source $HOME/.local/bin/env   # 或重新登录 shell
uv --version
```

### 5.4 部署后端

```bash
# 创建运行用户（不允许登录）
sudo useradd -r -s /usr/sbin/nologin opsapp || true

sudo mkdir -p /opt/ops-platform
sudo chown opsapp:opsapp /opt/ops-platform
```

以 `opsapp` 用户拉取代码并安装依赖：

```bash
sudo -u opsapp bash -c '
cd /opt/ops-platform
git clone <你的仓库地址> .
cd backend
uv sync --frozen --no-dev
'
```

> 生产环境可只同步 backend 目录；前端构建产物放 nginx 目录（见 5.5）。

创建后端环境配置文件 `/opt/ops-platform/backend/.env`：

```bash
sudo -u opsapp tee /opt/ops-platform/backend/.env > /dev/null <<'EOF'
DATABASE_URL=mysql+pymysql://ops:<你的应用密码>@127.0.0.1:3306/ops_platform
SECRET_KEY=<openssl rand -hex 32 的输出>
FERNET_KEY=<Fernet.generate_key() 的输出>
ADMIN_USERNAME=admin
ADMIN_PASSWORD=<你的管理员初始密码>
EOF

# 权限收紧
sudo chmod 600 /opt/ops-platform/backend/.env
```

> 首次启动时后端会自动执行 `init_db()` 建表并写入种子数据（内置角色、权限、管理员），无需手工执行迁移。

创建 systemd 服务 `/etc/systemd/system/ops-backend.service`：

```ini
[Unit]
Description=Ops Platform Backend (FastAPI)
After=network.target mysql.service
Wants=mysql.service

[Service]
Type=simple
User=opsapp
Group=opsapp
WorkingDirectory=/opt/ops-platform/backend
EnvironmentFile=/opt/ops-platform/backend/.env
ExecStart=/opt/ops-platform/backend/.venv/bin/uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
```

启动并设置开机自启：

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now ops-backend
sudo systemctl status ops-backend     # 应为 active (running)

# 验证健康检查
curl http://127.0.0.1:8000/api/health
# 预期: {"status":"ok"}
```

### 5.5 部署前端（nginx）

安装 nginx 与 Node.js：

```bash
sudo apt install -y nginx

# 安装 Node.js 22（官方源）
curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash -
sudo apt install -y nodejs
node --version    # v22.12+（Vite 8 要求）

构建前端：

```bash
sudo -u opsapp bash -c '
cd /opt/ops-platform/frontend
npm ci
npm run build
'
# 产物在 frontend/dist/
```

把构建产物放到 nginx 目录并设置权限：

```bash
sudo mkdir -p /var/www/ops-platform
sudo cp -r /opt/ops-platform/frontend/dist/* /var/www/ops-platform/
sudo chown -R www-data:www-data /var/www/ops-platform
```

创建 nginx 站点配置 `/etc/nginx/sites-available/ops-platform`：

```nginx
server {
    listen 80;
    server_name _;

    root /var/www/ops-platform;
    index index.html;

    # SPA history 路由 fallback
    location / {
        try_files $uri $uri/ /index.html;
    }

    # 后端 REST API 反向代理
    location /api/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }

    # WebShell WebSocket 反向代理
    location /api/webshell/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_read_timeout 3600s;
    }

    # 静态资源缓存
    location /assets/ {
        expires 7d;
        add_header Cache-Control "public, immutable";
    }
}
```

启用站点并重载：

```bash
sudo ln -s /etc/nginx/sites-available/ops-platform /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default   # 移除默认站点，避免端口冲突
sudo nginx -t                                 # 配置语法检查
sudo systemctl reload nginx
```

### 5.6 裸机验证

```bash
curl http://localhost/api/health
# 预期: {"status":"ok"}（经 nginx 反代到后端）

curl -I http://localhost/
# 预期: HTTP/1.1 200 OK
```

浏览器访问 `http://<服务器IP>/` 登录，测试 WebShell 与审计功能（同 4.4）。

### 5.7 裸机日常运维

```bash
sudo systemctl status ops-backend    # 后端状态
sudo journalctl -u ops-backend -f    # 跟踪后端日志
sudo systemctl restart ops-backend   # 重启后端
sudo tail -f /var/log/nginx/access.log /var/log/nginx/error.log
```

---

## 6. nginx 配置详解

两套部署的 nginx 职责一致，差异只在 `proxy_pass` 目标与配置文件位置：

| 项 | Docker Compose | 裸机 |
|----|----------------|------|
| 配置文件 | `frontend/nginx.conf`（打进镜像 `/etc/nginx/conf.d/default.conf`） | `/etc/nginx/sites-available/ops-platform` |
| 静态根目录 | `/usr/share/nginx/html` | `/var/www/ops-platform` |
| 后端地址 | `http://backend:8000`（compose 服务名） | `http://127.0.0.1:8000` |
| 后端是否暴露 8000 | 是（compose 映射，建议改内网） | 否（uvicorn 只监听 127.0.0.1） |

### 6.1 SPA history 路由

```nginx
location / {
    try_files $uri $uri/ /index.html;
}
```

前端使用 vue-router history 模式，刷新 `/servers` 等深层路径时由 nginx 回退到 `index.html`。

### 6.2 REST API 反代

```nginx
location /api/ {
    proxy_pass http://<backend>;          # 不写尾部路径，保留原始 URI
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
}
```

> 注意 `proxy_pass` 不带 URI 部分（无 `/` 结尾），确保 `/api/xxx` 原样转发到后端。

### 6.3 WebSocket（WebShell）升级

```nginx
location /api/webshell/ {
    proxy_pass http://<backend>;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";
    proxy_set_header Host $host;
    proxy_read_timeout 3600s;   # 长连接会话，超时放宽到 1 小时
}
```

`Connection: upgrade` 与 `Upgrade` 头缺一不可，否则浏览器 WebSocket 握手失败（101 无法建立）。

### 6.4 静态资源缓存

```nginx
location /assets/ {
    expires 7d;
    add_header Cache-Control "public, immutable";
}
```

Vite 构建产物带内容哈希，可安全长缓存。

---

## 7. HTTPS 配置

> 平台含 SSH 凭据管理与 WebShell 终端，**强烈建议生产启用 HTTPS**。WebSocket 需同时升级为 wss。

### 7.1 申请 Let's Encrypt 证书

需要先有域名并解析到服务器，80 端口可访问（用于验证）：

```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d ops.example.com
```

certbot 会自动改写 nginx 配置：新增 443 server、HTTP→HTTPS 跳转、证书续期（systemd timer 已内置，无需手动 cron）。

### 7.2 自签证书（内网环境）

无公网域名时使用自签证书：

```bash
sudo mkdir -p /etc/nginx/certs
sudo openssl req -x509 -nodes -days 3650 -newkey rsa:2048 \
  -keyout /etc/nginx/certs/ops.key \
  -out /etc/nginx/certs/ops.crt \
  -subj "/CN=ops.local"
```

### 7.3 nginx HTTPS 配置

```nginx
server {
    listen 443 ssl;
    server_name ops.example.com;

    ssl_certificate     /etc/nginx/certs/ops.crt;      # certbot 自动填充 /etc/letsencrypt/live/...
    ssl_certificate_key /etc/nginx/certs/ops.key;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers HIGH:!aNULL:!MD5;

    root /var/www/ops-platform;
    index index.html;

    location / {
        try_files $uri $uri/ /index.html;
    }

    location /api/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    # WebShell WebSocket（自动升级为 wss）
    location /api/webshell/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 3600s;
    }

    location /assets/ {
        expires 7d;
        add_header Cache-Control "public, immutable";
    }
}

# HTTP 强制跳转 HTTPS
server {
    listen 80;
    server_name ops.example.com;
    return 301 https://$host$request_uri;
}
```

验证：

```bash
sudo nginx -t && sudo systemctl reload nginx
curl -k https://localhost/api/health
# 预期: {"status":"ok"}
```

浏览器访问 `https://ops.example.com`，F12 → Network 确认 WebSocket 连接为 `wss://...`。

> **Docker Compose 部署启用 HTTPS 的两种方式**：① 直接编辑 `frontend/nginx.conf` 加入 443 配置并挂载证书目录（`docker compose` 增加 `volumes: - /etc/letsencrypt:/etc/letsencrypt:ro`）；② 更推荐：在宿主机再加一层 nginx 做 TLS 终结，反代到容器的 80 端口，容器内保持纯 HTTP，便于证书统一管理。

---

## 8. 升级 / 回滚 / 备份

### 8.1 数据库备份（mysqldump）

**Docker Compose 部署**：

```bash
# 备份（Docker 内执行 mysqldump，密码在容器内展开）
docker compose exec -T mysql sh -c 'mysqldump -u root -p"$MYSQL_ROOT_PASSWORD" \
  --single-transaction --routines --triggers \
  ops_platform' > ops_platform_$(date +%F).sql
# 恢复
docker compose exec -T mysql sh -c 'mysql -u root -p"$MYSQL_ROOT_PASSWORD" ops_platform' < ops_platform_2026-08-09.sql
```

**裸机部署**：

```bash
# 备份
mysqldump -u root -p --single-transaction --routines --triggers \
  ops_platform > ops_platform_$(date +%F).sql

# 恢复
mysql -u root -p ops_platform < ops_platform_2026-08-09.sql
```

> 建议使用 cron 每日备份并异地存放，保留最近 N 份：

```bash
# crontab -e
0 2 * * * mysqldump -u ops -p'<密码>' --single-transaction ops_platform | gzip > /backup/ops_$(date +\%F).sql.gz
```

### 8.2 升级应用

**Docker Compose**：

```bash
git pull                          # 拉取新代码
docker compose build              # 重建镜像
docker compose up -d              # 滚动替换（mysql 不动，数据保留）
docker compose ps                 # 确认三服务健康
```

**裸机**：

```bash
# 后端
sudo systemctl stop ops-backend
sudo -u opsapp bash -c 'cd /opt/ops-platform/backend && git pull && uv sync --frozen --no-dev'
sudo systemctl start ops-backend
curl http://127.0.0.1:8000/api/health

# 前端
sudo -u opsapp bash -c 'cd /opt/ops-platform/frontend && git pull && npm ci && npm run build'
sudo cp -r /opt/ops-platform/frontend/dist/* /var/www/ops-platform/
sudo systemctl reload nginx
```

### 8.3 回滚

**原则**：先回滚代码/镜像，再视需要回滚数据；回滚后必须验证健康检查与 WebShell。

**Docker Compose（代码/镜像回滚）**：

```bash
# 回滚到上一个发布版本（以代码回滚为主）
git checkout <上一个发布tag或commit>
docker compose build && docker compose up -d
docker compose ps                 # 确认三服务健康
# 若上一个发布版本没有打 tag，可用镜像回滚：
# docker compose images 找到旧镜像 ID，然后 docker tag <旧镜像ID> <服务镜像名:latest> 后再 up -d
```
**裸机（代码回滚）**：

```bash
# 后端
sudo systemctl stop ops-backend
sudo -u opsapp bash -c 'cd /opt/ops-platform/backend && git checkout <上一个发布tag> && uv sync --frozen --no-dev'
sudo systemctl start ops-backend

# 前端：回退到上一份构建产物（升级前先留备份）
sudo cp -r /var/www/ops-platform /var/www/ops-platform.bak   # 升级前备份
sudo rm -rf /var/www/ops-platform/*
sudo cp -r /var/www/ops-platform.bak/* /var/www/ops-platform/
sudo systemctl reload nginx
```

**数据回滚**：仅当新版本写入错误数据时使用，会丢失备份点之后的所有变更：

```bash
mysql -u root -p ops_platform < ops_platform_<备份日期>.sql
```

---

## 9. 生产安全基线

1. **更换所有默认密钥/密码**：`SECRET_KEY`、`FERNET_KEY`、MySQL root/ops 密码、内置管理员密码（登录后立即在「用户管理」中修改）。
2. **FERNET_KEY 必须固定**：一旦丢失或更换，已存的 SSH 凭据全部无法解密；建议连同 `.env` 一起离线备份。
3. **最小化端口暴露**：
   - Docker Compose：backend 的 `8000:8000` 改为仅本机 `127.0.0.1:8000:8000`（mysql 已无端口映射，仅容器网络内可达，保持现状即可）。
   - 裸机：uvicorn 已只监听 `127.0.0.1`；MySQL 确认 `bind-address = 127.0.0.1`。
4. **防火墙**（UFW）：

   ```bash
   sudo ufw allow 22/tcp     # SSH
   sudo ufw allow 80,443/tcp # Web
   sudo ufw enable
   ```

5. **启用 HTTPS**：见第 7 节；禁止明文 HTTP 传输 SSH 凭据相关流量。
6. **依赖安全**：定期执行 `docker compose build`（拉取基础镜像安全更新）与 `uv sync` / `npm audit`。
7. **日志审计**：平台自带命令审计与录屏，生产保留足够磁盘空间，建议把 `docker compose logs` / journalctl 日志定期归档。
8. **备份纪律**：每日数据库备份 + 离线存放（见 8.1）。

---

## 10. 常见故障排查

| 现象 | 可能原因 | 排查/解决 |
|------|----------|-----------|
| 页面 502 Bad Gateway | nginx 连不上后端 | `curl http://127.0.0.1:8000/api/health` 直连测试；Docker 内 `docker compose logs backend`；检查 nginx `proxy_pass` 目标 |
| 页面白屏 / 刷新 404 | SPA fallback 缺失 | 确认 `location / { try_files $uri $uri/ /index.html; }` 存在 |
| WebShell 一直连接中 / 立即断开 | WebSocket 头未转发 | 检查 `Upgrade`/`Connection` 头配置；`proxy_read_timeout` 是否过短；后端日志看 `websocket` 报错 |
| WebShell 连上但很快断线 | `proxy_read_timeout` 默认 60s 触发 | 设为 `3600s` |
| 登录报 401 | JWT 密钥不一致 | `SECRET_KEY` 变更过；确认 `.env` 与上次启动一致 |
| 已存服务器凭据连不上 / 解密失败 | `FERNET_KEY` 变更或为空 | 恢复原 `FERNET_KEY`；生产从第一天就固定该值 |
| 后端启动失败 `Can't connect to MySQL` | MySQL 未就绪 / 账号错误 | Docker 内等 mysql healthy 后自动重试（restart: unless-stopped）；裸机检查 `systemctl status mysql` 与 `.env` 的 `DATABASE_URL` |
| 数据库中文乱码 | 字符集不对 | 建库时指定 `utf8mb4`（见 5.2）；连接串加 `?charset=utf8mb4` |
| 首次登录提示无权限 | 管理员角色未绑定权限 | 用 admin 登录后在「角色管理」给角色绑定权限/资源；种子数据只在首次建表时写入 |
| 端口 80 被占用 | 其他服务占用 | `sudo ss -lntp | grep :80` 定位；Docker 部署时停掉宿主机 nginx/systemd-resolved 等 |
| `docker compose up` 构建很慢 | 首次构建/网络 | 配置 Docker 镜像加速；多阶段构建中间层已缓存，二次构建会快很多 |

---

## 附：关键文件速查

| 文件 | 作用 |
|------|------|
| `docker-compose.yml` | Compose 编排（backend/frontend/mysql） |
| `.env.example` | 环境变量模板（复制为 `.env` 修改） |
| `frontend/nginx.conf` | Docker 内 nginx 配置 |
| `frontend/Dockerfile` | 前端构建镜像（node:24 → nginx:1.27） |
| `backend/Dockerfile` | 后端镜像（python:3.12 + uv） |
| `backend/app/main.py` | 应用入口（lifespan 自动建表+种子） |
| `backend/app/core/config.py` | 全部环境变量定义 |
