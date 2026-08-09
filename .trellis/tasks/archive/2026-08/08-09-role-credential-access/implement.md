# 角色级 SSH 账号授权 — 实施计划

## 前置条件

- 任务状态 `in_progress`（`task.py start` 后）
- 工作区干净；代码已保存（index 已修复）

## 实施清单（有序）

### 阶段 1：数据模型与迁移

- [ ] 1.1 `backend/app/models/user.py`：新增 `RoleCredentialBinding` 模型（role_id/server_id/credential_id 外键 + CASCADE，UNIQUE 约束）；`Role.credential_bindings` relationship。
- [ ] 1.2 `backend/app/models/__init__.py` 确认模型被 import（init_db 建表依赖）。
- [ ] 1.3 新增 alembic 迁移 `backend/alembic/versions/xxx_add_role_credential_bindings.py`（参照 `57519a723b4e` 风格：upgrade 建表+索引，downgrade drop）。
- [ ] 1.4 验证：启动后端（`uv run uvicorn app.main:app`）→ `init_db` 自动建表；或 `alembic upgrade head`。

### 阶段 2：后端授权与 API

- [ ] 2.1 `backend/app/core/deps.py`：新增 `allowed_credential_ids(user, server_id)`（admin 全放行 + 普通用户并集，需 db 查询——签名带 db 参数）。
- [ ] 2.2 `backend/app/api/webshell.py /connect`：`has_resource` 后校验 credential_id（0=主账号恒放行；非 0 必须在允许集合），否则 `close(4403, "无权使用该账号")`。
- [ ] 2.3 `backend/app/api/servers.py`：`list_credentials` 与 `_server_out.credentials` 对非管理员按 `allowed_credential_ids` 过滤。
- [ ] 2.4 `backend/app/api/roles.py`：
  - 新增 `PUT /api/roles/{role_id}/credentials`（重建式；校验 server/credential 存在且归属正确；权限 `role:bind-credential`）。
  - `_role_out` 附带 `credential_bindings`。
- [ ] 2.5 `backend/app/db/init_db.py`：`BUILTIN_PERMISSIONS` 新增 `("role:bind-credential", "绑定账号权限", "button")`；确认 admin 种子角色拥有全部权限（检查现有 seed 逻辑）。
- [ ] 2.6 `backend/app/schemas/user.py`：新增绑定请求/输出 schema（`RoleBindCredentials`、binding 条目）。

### 阶段 3：后端测试

- [ ] 3.1 `backend/tests/` 新增用例：
  - 绑定 API 正常创建/重建/清空
  - 无效 server_id / credential_id / credential 归属错误 → 400
  - 无 `role:bind-credential` 权限 → 403
  - admin 全放行；普通用户主账号（0）可用、绑定账号可用、未绑定账号拒绝（WebSocket close）
  - 账号列表过滤 + 多角色并集
- [ ] 3.2 `uv run pytest` 全绿。

### 阶段 4：前端

- [ ] 4.1 `frontend/src/api/role.ts`（或现有 api 文件）：新增 `bindCredentials(roleId, bindings)` 与角色详情带 bindings 的类型。
- [ ] 4.2 `frontend/src/views/role/index.vue`：
  - 资源绑定弹窗：server 类型下，已选服务器逐台展开「可用 SSH 账号」多选（数据源 = 服务器列表的 credentials，管理员全量）。
  - 加载角色详情时回填 bindings；保存组装 body 调新接口。
- [ ] 4.3 `frontend/src/views/server/index.vue` WebShell 账号选择：数据源改为过滤后的 credentials；仅主账号可用时直接连接不弹窗。
- [ ] 4.4 `npm run build` 通过（vue-tsc 类型检查）。

### 阶段 5：文档与收尾

- [ ] 5.1 迁移/升级说明写入 README.md 或部署手册（升级后非主账号需按角色补配置）。
- [ ] 5.2 `task.py validate` 通过；进入 Phase 3.3 spec 更新评估与 3.4 提交。

## 验证命令

```bash
cd backend && uv run pytest                          # 后端测试
cd frontend && npm run build                          # 前端类型检查+构建
uv run uvicorn app.main:app --reload                 # 手动冒烟（可选）
```

## 风险点 / 回滚点

- **1.3 迁移文件**：down_revision 必须正确指向当前 head（`57519a723b4e`），否则 alembic 链断裂。
- **2.2 WebShell 校验**：改在 `has_resource` 之后、`connect_server` 之前，顺序错误会先建立 SSH 连接再拒绝（浪费+泄漏）。
- **2.5 权限种子**：admin 内置角色绑定逻辑若为"仅内置权限"，需确认新增权限码自动生效；若为显式清单需补录。
- **回滚**：删除模型+迁移文件即可（表未上线无数据损失）；已上线环境用 alembic downgrade。

## 完成标准（对照 prd AC）

- AC 全部达成；后端 pytest 全绿；前端 build 通过；迁移说明已文档化。
