from __future__ import annotations

import os
import uuid
from pathlib import Path

from app.core.config import settings


class StorageProvider:
    name = "base"

    def save_bytes(self, *, key: str, data: bytes, content_type: str) -> str:
        raise NotImplementedError


class LocalStorageProvider(StorageProvider):
    name = "local"

    def __init__(self) -> None:
        self.root = Path(settings.storage_local_dir).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def save_bytes(self, *, key: str, data: bytes, content_type: str) -> str:
        safe_key = key.strip("/").replace("..", "_")
        target = self.root / safe_key
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return f"/storage/{safe_key}"


class S3StorageProvider(StorageProvider):
    name = "s3"

    def __init__(self) -> None:
        try:
            import boto3  # type: ignore
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError("boto3 is required for S3 storage; add it to requirements") from exc
        if not settings.s3_bucket:
            raise RuntimeError("S3_BUCKET is not configured")
        self._client = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint_url,
            aws_access_key_id=settings.s3_access_key,
            aws_secret_access_key=settings.s3_secret_key,
            region_name=settings.s3_region,
        )
        self._bucket = settings.s3_bucket

    def save_bytes(self, *, key: str, data: bytes, content_type: str) -> str:
        key = key.strip("/")
        self._client.put_object(Bucket=self._bucket, Key=key, Body=data, ContentType=content_type)
        return f"{settings.s3_endpoint_url or ''}/{self._bucket}/{key}"


_storage: StorageProvider | None = None


def get_storage() -> StorageProvider:
    global _storage
    if _storage is None:
        _storage = S3StorageProvider() if settings.storage_provider == "s3" else LocalStorageProvider()
    return _storage


def new_object_key(prefix: str, filename: str) -> str:
    suffix = Path(filename).suffix.lower()[:10]
    return f"{prefix}/{uuid.uuid4().hex}{suffix}"
