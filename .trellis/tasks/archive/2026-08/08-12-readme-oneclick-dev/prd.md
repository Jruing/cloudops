# README 完善：源码环境一键安装与启动

## Goal

完善根目录 `README.md`，并新增「源码环境一键安装与启动」能力（脚本 + README 说明），让新开发者能一条命令装好依赖并同时启动前后端本地开发环境。

## Background（已核实的代码事实）

- 后端：`backend/`，uv 管理（`backend/pyproject.toml`，requires-python >=3.12，`.python-version` = 3.12）。启动：`uv run uvicorn app.main:app --reload`，默认 SQLite `dev.db`，lifespan 自动 `init_db()` + `seed_data()`（幂等）。配置经 `.env`/环境变量注入（`backend/app/core/config.py`）。测试：`uv run pytest`。
- 前端：`frontend/`，npm 管理（Vite 8 + Vue3 + TS，Node >=22.12）。开发启动：`npm run dev` → http://localhost:8001，`/api` 代理到 :8000（`frontend/vite.config.ts`，含 ws 代理）。构建：`npm run build`。
- 部署文档 `docs/deployment.md` 已很完善（Docker Compose / 裸机），根 README 的「生产部署」小节与之一致但较简。
- 仓库目前没有 `scripts/` 目录，也没有 `.sh` / `.ps1` 脚本。
- 后端开发默认无需 `.env`（SECRET_KEY 有默认值、FERNET_KEY 为空时自动生成本地 `.dev_fernet.key`）。
- 用户当前开发机为 Windows（win32），部署文档面向 Ubuntu/Linux。

## Requirements

- 在根 `README.md` 中加入「源码一键安装与启动」章节：脚本用法 + 前置条件（uv、Node.js >=22.12）、启动后访问地址、默认账号、停止方式。
- 提供一键脚本（Windows PowerShell 与 Linux/macOS bash 各一份，放 `scripts/` 目录），支持：
  - **自动安装工具链**：uv、Node.js、npm 缺失时脚本自动安装（uv 官方脚本；Node.js 用平台包管理器：Linux 官方源 / macOS brew / Windows winget），装完自动刷新 PATH。**uv 安装后还需 `uv python install 3.12` 安装 Python 3.12**（按 `backend/.python-version`，供 `uv sync` 建虚拟环境用）。
  - 安装依赖：后端 `uv sync` + 前端 `npm install`。
  - 同时启动前后端开发服务：**后端 uvicorn 监听 `0.0.0.0:8000`（`--host 0.0.0.0`），前端 vite 监听 `0.0.0.0:8001`**（局域网/被管主机可访问）。
  - 脚本可重复运行；依赖已就绪时跳过安装直接启动。
- 前端开发端口由 5173 调整为 **8001**（`frontend/vite.config.ts` 的 `server.port`），vite `server.host: true` 监听所有网卡。
- 脚本需与 README 描述一致，脚本本身可直接运行。
- 完善 README 中与源码开发相关的现有内容（本地开发小节），保持与部署文档（docs/deployment.md）不冲突、不过度重复。

## Acceptance Criteria

- [ ] `scripts/dev.sh` 与 `scripts/dev.ps1` 存在且可直接运行：缺失 uv/Node.js/npm 时自动安装，安装依赖并同时启动前后端开发服务。
- [ ] 后端 uvicorn 监听 `0.0.0.0:8000`，前端 vite 监听 `0.0.0.0:8001`（vite.config.ts `port: 8001, host: true`）。
- [ ] README 新增章节完整说明脚本用法、工具链自动安装、启动后访问地址、默认账号。
- [ ] 现有「本地开发」「生产部署」小节与一键脚本说明不矛盾（README 中 5173 引用全部更新为 8001）。

## Out of Scope

- 不改动后端/前端业务逻辑代码（仅 `frontend/vite.config.ts` 开发端口/host 属本任务范围）。
- 不修改 `docs/deployment.md` 生产部署内容。
- 不引入新的 CI/自动化。

## 关键决策

- 脚本平台：Windows PowerShell（`.ps1`）与 Linux/macOS bash（`.sh`）两者都要（用户确认）。
- 脚本目录：`scripts/`（仓库目前无此目录，需新建）。
- 服务地址：后端 http://localhost:8000（含 `/docs` Swagger），前端 http://localhost:8001；两者均监听 0.0.0.0（用户确认）。
- 工具链安装：脚本自动安装 uv / Node.js / npm（用户确认），不依赖用户手动预装。
- 默认登录账号：`admin / admin123`（后端种子数据，首次登录建议改密）。
