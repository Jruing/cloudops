# SFTP 文件管理 — 技术设计

## 1. 架构与边界

```
浏览器 (Vue3 文件管理页 /sftp/:serverId)
   │  axios (JWT header, onUploadProgress)
   ▼
nginx (frontend:80, 反代 /api/ → backend:8000)
   │  client_max_body_size 500m; proxy_read/send_timeout 3600s
   ▼
FastAPI (/api/sftp/*)
   │  Depends(get_current_user) + has_resource + allowed_credential_ids
   ▼
sftp_service (asyncssh SFTP over 复用 connect_server() 的 SSH 连接)
   │  流式分块读写、SFTP_OP_TIMEOUT 超时、并发名额 acquire/release
   ▼
被管主机 (OpenSSH sftp-server, 零安装)
```

**边界**：新增后端 `api/sftp.py` + `services/sftp_service.py` + `models/sftp.py` + `schemas/sftp.py`；前端新增 `views/sftp/index.vue`、`api/index.ts` 增加 `sftp` 对象、路由、服务器页入口、审计页标签。不修改 `ssh_proxy.py` 核心连接逻辑（直接 import 复用）。

## 2. 数据流与契约

### API 契约（统一信封 `{code:0, message, data}`，错误走 HTTPException 矩阵）

| 方法/路径 | 参数 | 成功返回 data | 错误 |
|---|---|---|---|
| `GET /api/sftp/list` | query: `server_id`, `credential_id`(0=主账号), `path`(默认 `/`) | `{path: realpath, items: [{name, is_dir, size, mtime}]}` | 401/403(无资源/无账号)/404(服务器不存在)/400(路径非法)/502(SFTP 失败) |
| `POST /api/sftp/upload` | query: `server_id`, `credential_id`, `path`; multipart `file` | `{filename, size, path}` | 401/403/404/400(路径非法)/413(超 `SFTP_MAX_UPLOAD_SIZE`)/502 |
| `GET /api/sftp/download` | query: `server_id`, `credential_id`, `path`(含文件名) | StreamingResponse（`Content-Disposition: attachment` + `Content-Length`） | 401/403/404/400/502 |
| `GET /api/sftp/logs` | query: `page`,`size`; 需 `audit:view` | `{items: [...FileTransferLog 视图], total}` | 401/403 |

- 校验顺序：鉴权 → `has_resource(user,'server',server_id)` → 服务器存在 → `allowed_credential_ids`（credential_id≠0 时必须 ∈ 集合；=0 恒可用）→ 路径规范化 → SFTP 操作。与 `webshell.py` WebSocket 入口一致。
- `logs` 视图镜像 `webshell/sessions` 列表响应：`{id, username(平台用户), ssh_username, server_name, server_ip, direction, path, filename, size, status, error, created_at}`。

### FileTransferLog 模型（新表 `file_transfer_logs`）

字段：`id` / `user_id`(FK users) / `server_id`(FK servers) / `credential_id`(nullable) / `ssh_username` / `direction`('upload'|'download') / `path`(远端完整路径含文件名, ≤2048) / `filename` / `size`(BigInteger, 0=未知) / `status`('success'|'failed') / `error`(nullable, ≤500) / `created_at`。遵循 `CommandLog` 的时间戳/命名约定；`app/models/__init__.py` 注册；Alembic 迁移。

### 配置新增（config.py Settings）

```python
SFTP_MAX_UPLOAD_SIZE: int = 500 * 1024 * 1024   # 500MB
SFTP_OP_TIMEOUT: float = 300.0                   # 单操作超时（秒），可配置支持 2G 场景放宽
SFTP_CHUNK_SIZE: int = 1024 * 1024               # 流式分块 1MB
```

## 3. 关键实现要点

### sftp_service（核心，`backend/app/services/sftp_service.py`）

- 统一入口模式（list/upload/download 共用）：
  1. `connect_server(server, credential_id or None, db)` 建立 SSH 连接（复用现有函数，**不改其内部**）
  2. `sftp = await conn.start_sftp_client()`
  3. `asyncio.wait_for(操作, SFTP_OP_TIMEOUT)` 包住每个远端操作
  4. `finally: sftp.close(); conn.close(); release_slot()`
  5. 每次操作经 `acquire_slot()` 获取名额（与 WebShell 同一上限，2G 场景可后续独立计）
- **路径规范化** `normalize_path(p)`：去 NUL/控制字符、折叠 `//`、确保 `/` 开头、空串→`/`；不拦 `..`（Q2 决策，无 jail）；展示用 `sftp.realpath(path)` 解析后的规范路径。
- **list**：`sftp.listdir(path)` 拿名字 → 逐项 `sftp.stat()`（N+1 可接受；asyncssh 无批量 listdir_attr）→ 组装 `{name, is_dir: stat.is_dir(), size: stat.size, mtime}`；目录排序在前。
- **upload**：`remote = await sftp.open(join(dir, filename), 'wb')`；循环 `chunk = await file.read(SFTP_CHUNK_SIZE)`；累计大小 > 上限 → 删除已写远端文件并抛 413；`await remote.write(chunk)`；finally 关闭远端与 UploadFile。**禁止 `await file.read()` 全量读**（内存恒定原则）。
- **download**：`sftp.stat(path)` 取大小 + `sftp.open(path,'rb')` → `StreamingResponse`（async 生成器分块 yield），`Content-Length`=stat.size，`Content-Disposition` 用 RFC 5987 编码文件名；文件不存在/无权限 → 404/403 中文提示。
- **审计** `_log_transfer(db, user, server, ssh_username, direction, path, filename, size, status, error)`：成功与失败都写；失败时 error 截断 500 字符；写失败仅 log 不阻断传输（同 `CommandAuditor` 容错风格）。

### api/sftp.py

- `router = APIRouter(prefix="/api/sftp")`；`GET /list`、`POST /upload`、`GET /download` 用 `Depends(get_current_user)` + 服务内 `has_resource`/`allowed_credential_ids` 校验；`GET /logs` 加 `Depends(require_permission("audit:view"))`。
- upload 的 413：`HTTPException(413, "文件大小超过限制 ...")`；nginx 层超限会先返回 413（前端统一处理为明确提示）。
- `main.py` 注册 router。

### 前端

- `views/sftp/index.vue`：
  - 读 `route.params.serverId` + `route.query.credential_id`（默认 0）；页面内可切换账号（拉 `servers.credentials(id)`，同终端页模式）；无权限/无凭据给引导提示。
  - 面包屑（`el-breadcrumb`）展示并支持点击跳转；表格列：名称/类型/大小/修改时间/操作（文件可下载、目录可进入）；首行「..」返回上级；双击目录进入。
  - 上传：`el-upload` `http-request` 自定义 → axios FormData + `onUploadProgress` → `el-progress`；完成后刷新列表。
  - 下载：axios `responseType:'blob'` → objectURL + `<a download>` 触发；错误时读 blob 内 JSON 提示。
  - 全部走 `@/api/index.ts` 新增 `sftp` 对象（`list/upload/download/logs`），view 不直接 axios。
- 路由：`{ path: 'sftp/:serverId', name: 'sftp', meta: { title: '文件管理' } }`（子页无 menu 权限，同 terminal）。
- 服务器页：WebShell 按钮旁加「文件」按钮（`v-permission="'webshell:connect'"`）→ 复用账号选择弹窗 → `router.push('/sftp/'+id+'?credential_id='+credId)`。
- 审计页：`el-tabs` 拆「会话审计」/「文件传输」；文件传输 tab 表格 + 分页（`sftp.logs`）。

### nginx（`frontend/nginx.conf`，必须项）

- server 级：`client_max_body_size 500m;`
- `/api/` location：`proxy_read_timeout 3600s; proxy_send_timeout 3600s;`

## 4. 测试方案

- **SFTP 集成测试**（`tests/test_sftp.py`）：用 asyncssh **进程内 SSH 服务器** fixture —— `asyncssh.create_server`（本机随机端口、测试期生成的 host key）+ `SFTPServer` 指向 tmp_path，服务层直连做 list/upload/download 往返断言（内容一致、大小一致、目录/文件类型正确）。
- **API 层测试**：TestClient + monkeypatch `sftp_service` 的连接函数（或直连内存 SSH 服务器）覆盖：未登录 401、无资源 403、未授权账号 403、服务器 404、超限 413、目标不存在 404、审计日志落库断言。
- 现有 `conftest.py` 的 SQLite fixture 直接复用（`FileTransferLog` 表随 `Base.metadata.create_all` 建立）。
- pytest-asyncio 已入 dev 依赖；服务层用例用 `@pytest.mark.asyncio`。
- 回归：`uv run pytest`（后端）、`npm run build`（前端类型检查）。

## 5. 兼容性与迁移

- 纯增量：新表 + 新路由 + 新页面，不改既有表/接口；`ssh_proxy.py` 不动。
- 迁移：`uv run alembic revision --autogenerate -m "add file_transfer_logs"` → 审阅生成文件 → `uv run alembic upgrade head`。
- 回滚：前端移除路由/按钮/标签、后端移除 router/模型/服务 + `alembic downgrade`（或保留表无害）；nginx 改回即恢复。无数据迁移风险。

## 6. 风险与权衡

| 风险 | 影响 | 缓解 |
|---|---|---|
| nginx 未放开 body 限制 → 上传全挂 | 高 | 本任务必须同步改 nginx.conf（进验收项） |
| 大文件长传占用并发名额 | 低-中 | 接受（运维并发低）；文档注明后续可独立计数 |
| asyncssh 进程内 SSH 测试 fixture 复杂 | 中 | asyncssh 官方支持 server 端；失败则退化为 mock `connect_server` 测 API 层 + 服务层单测 |
| listdir+stat N+1 慢（超大目录） | 低 | 运维目录规模可接受；超时保护兜底 |
| 下载文件名中文/特殊字符 | 低 | Content-Disposition RFC 5987 编码 |
