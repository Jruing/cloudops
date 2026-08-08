"""阿里云 ECS 同步实现（alibabacloud_ecs20140526 SDK）。"""
from typing import Any

from app.services.sync.base import CloudSyncProvider


class AliyunProvider(CloudSyncProvider):
    provider = "aliyun"

    def fetch_instances(self) -> list[dict]:
        access_key, secret_key = self._decrypt_keys()
        regions = self._regions() or ["cn-hangzhou"]
        results: list[dict] = []
        for region in regions:
            client = self._make_client(access_key, secret_key, region)
            page_number = 1
            while True:
                resp = client.describe_instances(
                    alibabacloud_ecs20140526_models.DescribeInstancesRequest(
                        region_id=region, page_number=page_number, page_size=50
                    )
                )
                instances = resp.body.instances.instance or []
                for inst in instances:
                    results.append(self._normalize(inst, region))
                if page_number * 50 >= (resp.body.total_count or 0):
                    break
                page_number += 1
        return results

    def _make_client(self, access_key: str, secret_key: str, region: str) -> Any:
        import alibabacloud_ecs20140526 as ecs
        import alibabacloud_ecs20140526_models
        from alibabacloud_tea_openapi import models as open_api_models

        config = open_api_models.Config(access_key_id=access_key, access_key_secret=secret_key)
        config.endpoint = f"ecs.{region}.aliyuncs.com"
        return ecs.Client(config)

    def _normalize(self, inst: Any, region: str) -> dict:
        # 取第一个内网/公网 IP
        ips = []
        if inst.vpc_attributes and inst.vpc_attributes.private_ip_address:
            ips = inst.vpc_attributes.private_ip_address.ip_address or []
        public_ip = (inst.public_ip_address.ip_address or []) if inst.public_ip_address else []
        ip = (public_ip or ips or [""])[0]
        return {
            "instance_id": inst.instance_id,
            "name": inst.instance_name or inst.instance_id,
            "ip": ip,
            "region": region,
            "status": inst.status or "unknown",
            "os": inst.os_name or "",
        }
