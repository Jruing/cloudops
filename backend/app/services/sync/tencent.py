"""腾讯云 CVM 同步实现（tencentcloud-sdk-python）。"""
from app.services.sync.base import CloudSyncProvider


class TencentProvider(CloudSyncProvider):
    provider = "tencent"

    def fetch_instances(self) -> list[dict]:
        access_key, secret_key = self._decrypt_keys()
        regions = self._regions() or ["ap-guangzhou"]
        results: list[dict] = []
        for region in regions:
            client = self._make_client(access_key, secret_key, region)
            offset, limit = 0, 100
            while True:
                req = self._models().DescribeInstancesRequest()
                req.Offset = offset
                req.Limit = limit
                resp = client.DescribeInstances(req)
                for inst in resp.InstanceSet or []:
                    results.append(self._normalize(inst, region))
                if offset + limit >= (resp.TotalCount or 0):
                    break
                offset += limit
        return results

    def _models(self):
        from tencentcloud.cvm.v20170312 import models

        return models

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

    def _normalize(self, inst, region: str) -> dict:
        ips = []
        if inst.PrivateIpAddresses:
            ips = list(inst.PrivateIpAddresses)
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
