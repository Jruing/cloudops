"""腾讯云同步实现：CVM（cvm 接口）+ 轻量应用服务器（lighthouse 接口）。"""
from app.services.sync.base import CloudSyncProvider


class TencentProvider(CloudSyncProvider):
    provider = "tencent"

    def fetch_instances(self) -> list[dict]:
        access_key, secret_key = self._decrypt_keys()
        regions = self._regions() or ["ap-guangzhou"]
        results: list[dict] = []
        for region in regions:
            results.extend(self._fetch_cvm(access_key, secret_key, region))
            results.extend(self._fetch_lighthouse(access_key, secret_key, region))
        return results

    # ── CVM ──────────────────────────────────────────────────────────────

    def _fetch_cvm(self, access_key: str, secret_key: str, region: str) -> list[dict]:
        from tencentcloud.cvm.v20170312 import models

        client = self._make_client(access_key, secret_key, region)
        results: list[dict] = []
        offset, limit = 0, 100
        while True:
            req = models.DescribeInstancesRequest()
            req.Offset = offset
            req.Limit = limit
            resp = client.DescribeInstances(req)
            for inst in resp.InstanceSet or []:
                results.append(self._normalize_cvm(inst, region))
            if offset + limit >= (resp.TotalCount or 0):
                break
            offset += limit
        return results

    # ── 轻量应用服务器（Lighthouse）────────────────────────────────────

    def _fetch_lighthouse(self, access_key: str, secret_key: str, region: str) -> list[dict]:
        from tencentcloud.lighthouse.v20200324 import models

        client = self._make_lighthouse_client(access_key, secret_key, region)
        results: list[dict] = []
        offset, limit = 0, 100
        while True:
            req = models.DescribeInstancesRequest()
            req.Offset = offset
            req.Limit = limit
            resp = client.DescribeInstances(req)
            for inst in resp.InstanceSet or []:
                results.append(self._normalize_lighthouse(inst, region))
            if offset + limit >= (resp.TotalCount or 0):
                break
            offset += limit
        return results

    # ── 客户端工厂 ───────────────────────────────────────────────────────

    def _make_client(self, access_key: str, secret_key: str, region: str):
        from tencentcloud.common import credential
        from tencentcloud.common.profile.client_profile import ClientProfile
        from tencentcloud.common.profile.http_profile import HttpProfile
        from tencentcloud.cvm.v20170312 import cvm_client

        cred = credential.Credential(access_key, secret_key)
        http_profile = HttpProfile()
        http_profile.endpoint = "cvm.tencentcloudapi.com"
        client_profile = ClientProfile()
        client_profile.httpProfile = http_profile
        return cvm_client.CvmClient(cred, region, client_profile)

    def _make_lighthouse_client(self, access_key: str, secret_key: str, region: str):
        from tencentcloud.common import credential
        from tencentcloud.common.profile.client_profile import ClientProfile
        from tencentcloud.common.profile.http_profile import HttpProfile
        from tencentcloud.lighthouse.v20200324 import lighthouse_client

        cred = credential.Credential(access_key, secret_key)
        http_profile = HttpProfile()
        http_profile.endpoint = "lighthouse.tencentcloudapi.com"
        client_profile = ClientProfile()
        client_profile.httpProfile = http_profile
        return lighthouse_client.LighthouseClient(cred, region, client_profile)

    # ── 标准化 ───────────────────────────────────────────────────────────

    def _normalize_cvm(self, inst, region: str) -> dict:
        ips = list(inst.PrivateIpAddresses or [])
        public_ip = list(inst.PublicIpAddresses or [])
        ip = (public_ip or ips or [""])[0]
        return {
            "instance_id": inst.InstanceId,
            "name": inst.InstanceName or inst.InstanceId,
            "ip": ip,
            "region": region,
            "status": inst.InstanceState or "unknown",
            "os": inst.OsName or "",
        }

    def _normalize_lighthouse(self, inst, region: str) -> dict:
        ips = list(inst.PrivateAddresses or [])
        public_ip = list(inst.PublicAddresses or [])
        ip = (public_ip or ips or [""])[0]
        return {
            "instance_id": inst.InstanceId,  # lhins-xxx
            "name": inst.InstanceName or inst.InstanceId,
            "ip": ip,
            "region": region,
            "status": inst.InstanceState or "unknown",
            "os": inst.OsName or "",
        }
