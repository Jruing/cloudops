"""用户与角色相关 Pydantic 模型。"""
from pydantic import BaseModel, Field


class UserCreate(BaseModel):
    username: str = Field(min_length=1, max_length=64, pattern=r"^[a-zA-Z0-9_.-]+$")
    password: str = Field(min_length=6, max_length=128)
    display_name: str = Field(default="", max_length=128)
    email: str = Field(default="", max_length=128)
    role_ids: list[int] = []


class UserUpdate(BaseModel):
    display_name: str | None = Field(default=None, max_length=128)
    email: str | None = Field(default=None, max_length=128)
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=6, max_length=128)
    role_ids: list[int] | None = None


class UserOut(BaseModel):
    id: int
    username: str
    display_name: str
    email: str
    is_active: bool
    must_change_password: bool
    created_at: str | None = None
    roles: list[dict] = []


class RoleCreate(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    code: str = Field(min_length=1, max_length=64, pattern=r"^[a-z0-9_-]+$")
    description: str = Field(default="", max_length=255)


class RoleUpdate(BaseModel):
    name: str | None = None
    description: str | None = None


class RoleBindPermissions(BaseModel):
    permission_ids: list[int]


class RoleBindResources(BaseModel):
    resource_type: str  # server | business_service
    resource_ids: list[int]


class RoleCredentialBindingItem(BaseModel):
    server_id: int
    credential_ids: list[int]


class RoleBindCredentials(BaseModel):
    bindings: list[RoleCredentialBindingItem] = []


class RoleOut(BaseModel):
    id: int
    name: str
    code: str
    description: str
    is_builtin: bool
    permissions: list[dict] = []
    resources: list[dict] = []
    credential_bindings: list[dict] = []
