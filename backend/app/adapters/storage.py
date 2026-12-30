import hashlib
import os
import uuid
from pathlib import Path
from typing import Protocol

from app.core.config import settings


class StorageAdapter(Protocol):
    def put_object(self, organization_id: uuid.UUID, file_name: str, data: bytes) -> tuple[str, str]: ...
    def verify_checksum(self, storage_key: str, expected_checksum: str) -> bool: ...


class LocalDevStorageAdapter:
    """Development-only local filesystem adapter.

    Not for production use; replace with S3StorageAdapter when APP_ENV=production.
    """

    def __init__(self, base_dir: str = "local_storage") -> None:
        self.base_path = Path(base_dir)
        if os.getenv("VERCEL") != "1":
            self.base_path.mkdir(parents=True, exist_ok=True)

    def put_object(self, organization_id: uuid.UUID, file_name: str, data: bytes) -> tuple[str, str]:
        checksum = hashlib.sha256(data).hexdigest()
        safe_name = os.path.basename(file_name) or "evidence.bin"
        key = f"{organization_id}/{uuid.uuid4()}_{safe_name}"
        target = self.base_path / key
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return key, checksum

    def verify_checksum(self, storage_key: str, expected_checksum: str) -> bool:
        target = self.base_path / storage_key
        if not target.exists():
            return False
        actual = hashlib.sha256(target.read_bytes()).hexdigest()
        return actual == expected_checksum


class S3StorageAdapter:
    """Production S3-compatible private object storage adapter."""

    def __init__(self) -> None:
        import boto3

        self.bucket = settings.s3_bucket_name or ""
        self.client = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint_url or None,
            aws_access_key_id=settings.s3_access_key_id,
            aws_secret_access_key=settings.s3_secret_access_key,
        )

    def put_object(self, organization_id: uuid.UUID, file_name: str, data: bytes) -> tuple[str, str]:
        checksum = hashlib.sha256(data).hexdigest()
        safe_name = os.path.basename(file_name) or "evidence.bin"
        key = f"{organization_id}/{uuid.uuid4()}_{safe_name}"
        self.client.put_object(Bucket=self.bucket, Key=key, Body=data)
        return key, checksum

    def verify_checksum(self, storage_key: str, expected_checksum: str) -> bool:
        obj = self.client.get_object(Bucket=self.bucket, Key=storage_key)
        actual = hashlib.sha256(obj["Body"].read()).hexdigest()
        return actual == expected_checksum


def get_storage_adapter() -> StorageAdapter:
    if settings.app_env == "production":
        return S3StorageAdapter()
    return LocalDevStorageAdapter()


storage_adapter: StorageAdapter = get_storage_adapter()
