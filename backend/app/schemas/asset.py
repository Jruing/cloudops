"""资产（服务器/业务服务）与云账号 Pydantic 模型。"""
from pydantic import BaseModel, Field


class ServerCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    ip: str = Field(min_length=1, max_length=64)
    region: str = Field(default="", max_length=64)
    cloud_provider: str = Field(default="manual", pattern=r"^(aliyun|tencent|aws|manual)$")
    ssh_port: int = Field(default=22, ge=1, le=65535)
    ssh_username: str = Field(default="root", max_length=64)
    ssh_password: str | None = Field(default=None, max_length=4096)  # 明文，入库前加密
    ssh_private_key: str | None = Field(default=None, max_length=32768)
    os: str = Field(default="", max_length=64)
    status: str = Field(default="unknown", max_length=32)
    remark: str = Field(default="", max_length=512)
    service_ids: list[int] = []


class ServerUpdate(BaseModel):
    name: str | None = None
    ip: str | None = None
    region: str | None = None
    ssh_port: int | None = Field(default=None, ge=1, le=65535)
    ssh_username: str | None = None
    ssh_password: str | None = None
    ssh_private_key: str | None = None
    os: str | None = None
    status: str | None = None
    remark: str | None = None
    service_ids: list[int] | None = None


class ServerOut(BaseModel):
    id: int
    name: str
    ip: str
    region: str
    cloud_provider: str
    instance_id: str
    source: str
    ssh_port: int
    ssh_username: str
    has_credential: bool = False
    credential_type: str = "password"
    os: str
    status: str
    remark: str
    created_at: str | None = None
    services: list[dict] = []
    credentials: list[dict] = []


class CredentialCreate(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str | None = Field(default=None, max_length=4096)
    private_key: str | None = Field(default=None, max_length=32768)
    is_default: bool = False


class CredentialUpdate(BaseModel):
    username: str | None = None
    password: str | None = None
    private_key: str | None = None
    is_default: bool | None = None


class CredentialOut(BaseModel):
    id: int
    username: str
    credential_type: str
    has_credential: bool
    is_default: bool
    created_at: str | None = None

class ServiceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    code: str = Field(min_length=1, max_length=64, pattern=r"^[a-zA-Z0-9_-]+$")
    description: str = Field(default="", max_length=512)
    port: int = Field(default=0, ge=0, le=65535)
    status: str = Field(default="active", max_length=32)


class ServiceUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    port: int | None = Field(default=None, ge=0, le=65535)
    status: str | None = None


class ServiceOut(BaseModel):
    id: int
    name: str
    code: str
    description: str
    port: int
    status: str
    created_at: str | None = None
    servers: list[dict] = []


class CloudAccountCreate(BaseModel):
    provider: str = Field(pattern=r"^(aliyun|tencent|aws)$")
    name: str = Field(min_length=1, max_length=128)
    access_key: str = Field(min_length=1, max_length=512)
    secret_key: str = Field(min_length=1, max_length=512)
    regions: str = Field(default="", max_length=512)
class CloudAccountUpdate(BaseModel):
    name: str | None = None
    access_key: str | None = None
    secret_key: str | None = None
    regions: str | None = None
    enabled: bool | None = None


class SyncRequest(BaseModel):
    instance_ids: list[str] = []  # 空 = 全量同步


class CloudAccountOut(BaseModel):
    id: int
    provider: str
    name: str
    regions: str
    enabled: bool
    last_sync_at: str | None = None
    created_at: str | None = None
