# 角色级 SSH 账号授权 — 技术设计

## 1. 背景与目标

现有 RBAC 只控制「角色 → 可访问的服务器」（`RoleResource`），不控制「在这台服务器上能用哪些 SSH 账号」。本设计在角色-服务器绑定之上增加账号维度授权，语义为：

> **允许账号 = {服务器主账号 ssh_username} ∪ {角色显式绑定的 ServerCredential 用户名}**
> - admin 角色全放行
> - 多角色用户取并集
> - 未配置任何凭据绑定 = 仅主账号可用（严格默认）

## 2. 数据模型

新增 `RoleCredentialBinding`（`backend/app/models/user.py`）：

```
role_credential_bindings
├── id            PK
├── role_id       FK roles.id ON DELETE CASCADE
├── server_id     FK servers.id ON DELETE CASCADE
├── credential_id FK server_credentials.id ON DELETE CASCADE
├── created_at
└── UNIQUE(role_id, server_id, credential_id)
```

要点：
- credential_id 关联 `ServerCredential`（不含主账号——主账号是 `Server.ssh_username`，恒可用，无需绑定行）。
- 三表级联删除，避免孤儿数据。
- 建表：`init_db()` 的 `create_all` 幂等自动建表（新模型 import 即注册）；同时新增 alembic 迁移文件保持历史一致。

## 3. 授权判定（后端核心）

新增 `backend/app/core/deps.py` 辅助函数：

```python
def allowed_credential_ids(user: User, server_id: int) -> set[int]:
    """返回用户在该服务器上可用的 ServerCredential.id 集合。
    admin → 全部凭据；普通用户 → 各角色绑定并集。
    主账号不在此集合（主账号用 credential_id=0 表示，恒允许）。"""
    if any(r.code == "admin" for r in user.roles):
        return {c.id for c in db.query(ServerCredential).filter(server_id=...)}
    ids = set()
    for role in user.roles:
        for b in role.credential_bindings:
            if b.server_id == server_id:
                ids.add(b.credential_id)
    return ids
```

调用点：
1. **WebShell 连接**（`webshell.py /connect`）：`has_resource` 之后：
   - `credential_id == 0`（主账号）→ 放行
   - `credential_id != 0` → 必须在 `allowed_credential_ids` 内，否则 `close(4403, "无权使用该账号")`
2. **账号列表过滤**（`servers.py list_credentials` + `_server_out.credentials`）：非管理员只返回 `allowed_credential_ids` 内的凭据。
3. **服务器列表**：`_server_out` 的 credentials 数组同样过滤（前端弹窗数据源）。

## 4. 角色绑定 API

新增 `PUT /api/roles/{role_id}/credentials`（重建式，与 resources 一致）：

```json
// 请求体
{
  "bindings": [
    { "server_id": 1, "credential_ids": [10, 11] },
    { "server_id": 2, "credential_ids": [20] }
  ]
}
```

- 事务内先删该角色全部绑定，再按入参重建；校验 server_id / credential_id 存在且 credential 属于对应 server。
- 权限：新增权限码 `role:bind-credential`（button 类型），种子数据加入 `BUILTIN_PERMISSIONS`；admin 内置角色自动拥有（seed 逻辑需覆盖——检查 admin 是否绑定全部权限的现有逻辑）。
- 读取：`_role_out` 附带 `credential_bindings: [{server_id, credential_id}]`；前端在角色弹窗加载。

## 5. 前端

### 5.1 角色管理弹窗（`role/index.vue`）

- 现有「资源绑定」弹窗：radio 切换 server/business_service。改为：选 server 类型时，已选服务器列表下方逐台展开「可用 SSH 账号」多选。
- 数据流：加载角色详情（含 bindings）→ 每台已绑定服务器拉取 `GET /api/servers/{id}/credentials`（管理员视角全量，供勾选）→ 勾选保存调用新接口。
- 保存逻辑：把「已勾选服务器 + 每台的 credential_ids」组装成新接口 body。

### 5.2 WebShell 账号选择

- 现有账号选择弹窗数据源改为**过滤后**的 `_server_out.credentials`（普通用户只拿到可用账号）。
- 若过滤后无额外账号（仅主账号可用）：直接以主账号连接，不弹窗。
- 主账号恒可用，`credential_id=0` 逻辑不变。

## 6. 兼容性与迁移

- **存量数据**：升级后非主账号默认不可用（严格模式）。不自动绑定（避免越权）。
- **迁移建议**：提供一次性脚本（可选、默认不执行）把指定角色的现有全部凭据绑定到其已绑定的服务器，供管理员显式选择执行；或由管理员在 UI 逐角色补配置。
- **回滚**：`role_credential_bindings` 表可安全 drop（`init_db` 不删表；alembic downgrade 提供）。

## 7. 风险与权衡

| 风险 | 缓解 |
|------|------|
| 严格模式升级后用户账号突然变少 | prd R8 已声明，管理员按角色补配置；迁移说明文档化 |
| 主账号兜底导致"禁 root"只能靠改主账号 | 已确认接受（备选方案）；文档说明操作方式 |
| 绑定校验性能（连接时逐角色查） | 集合查询量小（单服务器绑定数），无需缓存 |
| 前端弹窗逐台拉账号 API 次数多 | 服务器列表已返回 credentials，复用该数据，无需额外请求 |

## 8. 测试计划

后端（`tests/`）：
- 绑定 API：创建/重建/校验无效 server/credential/越权
- 授权判定：admin 全放行；普通用户主账号可用、已绑定账号可用、未绑定被拒
- 账号列表过滤：非管理员只见可用账号；多角色并集

前端：`npm run build` 通过（vue-tsc 类型检查）。
