# SFTP 文件管理 — 实施计划

## 实施清单（按序）

### 后端

- [x] 1. `backend/app/core/config.py`：新增 `SFTP_MAX_UPLOAD_SIZE`(500MB) / `SFTP_OP_TIMEOUT`(300.0) / `SFTP_CHUNK_SIZE`(1MB)
- [x] 2. `backend/app/models/sftp.py`：`FileTransferLog` 模型（字段见 design §2）；`app/models/__init__.py` 注册；检查 `webshell.py` 模型时间戳约定保持一致
- [x] 3. Alembic 迁移：`uv run alembic revision --autogenerate -m "add file_transfer_logs"` → 审阅 → `uv run alembic upgrade head`
- [x] 4. `backend/app/schemas/sftp.py`：`FileEntry`、`LogEntry`（视图）
- [x] 5. `backend/app/services/sftp_service.py`：
  - `normalize_path()`（去 NUL/控制字符、折叠 `//`、`/` 开头）
  - `_acquire_conn(server, credential_id, db)` → (conn, sftp)，finally 关闭 + release_slot
  - `list_dir()` / `upload_file()` / `download_file()`（流式分块、`wait_for` 超时、路径 realpath）
  - `_log_transfer()`（成功/失败都写，容错不阻断）
  - **禁止**：全量读入内存、修改 `ssh_proxy.py`
- [x] 6. `backend/app/api/sftp.py`：4 个端点（list/upload/download/logs），校验顺序按 design §2；upload 413、下载 StreamingResponse + RFC 5987；`main.py` 注册 router
- [x] 7. `backend/tests/test_sftp.py`：
  - asyncssh 进程内 SSH+SFTP 服务器 fixture（tmp_path，测试期生成 host key）
  - 服务层：list 往返 / upload 往返（内容一致）/ download 往返 / 超限
  - API 层（TestClient + monkeypatch 连接）：401 / 无资源 403 / 未授权账号 403 / 服务器 404 / 目标不存在 / 413 / 审计落库
- [x] 8. `uv run pytest` 全绿（现有 + 新增）

### 前端

- [x] 9. `frontend/src/api/index.ts`：新增 `sftp` 对象（`list` / `upload`(FormData+onUploadProgress) / `download`(blob) / `logs`）
- [x] 10. `frontend/src/views/sftp/index.vue`：文件管理页（服务器/账号选择、面包屑、文件表格、上传进度条、下载、`..` 返回、刷新）
- [x] 11. `frontend/src/router/index.ts`：`sftp/:serverId` 子路由（无 menu 权限，同 terminal）
- [x] 12. `frontend/src/views/server/index.vue`：WebShell 旁加「文件」按钮（`v-permission="'webshell:connect'"`）→ 复用账号弹窗 → push `/sftp/:id?credential_id=`
- [x] 13. `frontend/src/views/audit/index.vue`：`el-tabs` 拆「会话审计」/「文件传输」+ 表格/分页
- [x] 14. `frontend/nginx.conf`：`client_max_body_size 500m;` + `/api/` 代理 `proxy_read/send_timeout 3600s;`
- [x] 15. `npm run build`（vue-tsc 类型检查）通过

## 验证命令

```bash
cd backend && uv run pytest                      # 后端全量（含新用例）
cd backend && uv run alembic upgrade head        # 迁移应用
cd frontend && npm run build                     # 类型检查 + 构建
```

## 风险文件 / 回滚点

- `frontend/nginx.conf`（漏改则上传全挂 — 高优先）
- `backend/app/services/sftp_service.py`（核心，单元测覆盖再联调）
- `backend/tests/test_sftp.py`（SSH 服务器 fixture 最易卡；若 asyncssh server 端 API 不顺手 → 退化为 mock `connect_server` 测 API 层 + 服务层单独 mock sftp 客户端）
- 回滚：git revert 前端入口/路由/标签 + 后端 router/模型/服务；表可保留无害

## task.py start 前检查

- [x] prd/design/implement 三件套齐全且已评审
- [x] implement.jsonl / check.jsonl 已有真实条目
- [x] 用户已确认最终规划摘要
