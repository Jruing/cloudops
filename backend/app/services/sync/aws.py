"""AWS EC2 同步实现（boto3）。"""
from app.services.sync.base import CloudSyncProvider


class AWSProvider(CloudSyncProvider):
    provider = "aws"

    def fetch_instances(self) -> list[dict]:
        access_key, secret_key = self._decrypt_keys()
        regions = self._regions() or ["us-east-1"]
        results: list[dict] = []
        for region in regions:
            ec2 = self._make_client(access_key, secret_key, region)
            paginator = ec2.get_paginator("describe_instances")
            for page in paginator.paginate():
                for reservation in page.get("Reservations", []):
                    for inst in reservation.get("Instances", []):
                        results.append(self._normalize(inst, region))
        return results

    def _make_client(self, access_key: str, secret_key: str, region: str):
        import boto3

        return boto3.client(
            "ec2",
            region_name=region,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
        )

    def _normalize(self, inst: dict, region: str) -> dict:
        ip = inst.get("PublicIpAddress") or inst.get("PrivateIpAddress") or ""
        name = ""
        for tag in inst.get("Tags") or []:
            if tag.get("Key") == "Name":
                name = tag.get("Value", "")
        return {
            "instance_id": inst.get("InstanceId", ""),
            "name": name or inst.get("InstanceId", ""),
            "ip": ip,
            "region": region,
            "status": inst.get("State", {}).get("Name", "unknown"),
            "os": "",
        }
