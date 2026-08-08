"""云同步抽象基类：三家云厂商统一实现 fetch_instances() -> list[dict]。

标准化字段：instance_id / name / ip / region / status / os
"""
from abc import ABC, abstractmethod

from app.models.cloud import CloudAccount


class CloudSyncProvider(ABC):
    """云厂商同步提供者基类。"""

    provider: str = ""

    def __init__(self, account: CloudAccount):
        self.account = account

    @abstractmethod
    def fetch_instances(self) -> list[dict]:
        """拉取实例列表并标准化。"""

    def _decrypt_keys(self) -> tuple[str, str]:
        from app.core.security import decrypt_credential

        access = decrypt_credential(self.account.access_key_encrypted)
        secret = decrypt_credential(self.account.secret_key_encrypted)
        return access, secret

    def _regions(self) -> list[str]:
        return [r.strip() for r in self.account.regions.split(",") if r.strip()]


def get_provider(account: CloudAccount) -> CloudSyncProvider:
    """按账号 provider 返回对应实现。"""
    if account.provider == "aliyun":
        from app.services.sync.aliyun import AliyunProvider

        return AliyunProvider(account)
    if account.provider == "tencent":
        from app.services.sync.tencent import TencentProvider

        return TencentProvider(account)
    if account.provider == "aws":
        from app.services.sync.aws import AWSProvider

        return AWSProvider(account)
    raise ValueError(f"不支持的云厂商: {account.provider}")
