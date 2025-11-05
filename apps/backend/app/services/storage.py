from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import BinaryIO, Protocol
from urllib.parse import urlparse

import boto3
from botocore.exceptions import ClientError
import tempfile


@dataclass
class StoredObject:
    name: str
    uri: str
    size_bytes: int | None = None
    modified_at: datetime | None = None


class DocumentStorage(Protocol):
    async def store(
        self,
        fileobj: BinaryIO,
        *,
        object_name: str,
        content_type: str | None = None,
        metadata: dict[str, str] | None = None,
    ) -> str:
        """Persist a file-like object and return its canonical URI."""

    async def list(self) -> list[StoredObject]:
        """List staged objects available for ingestion."""

    def get_local_path(self, uri: str) -> Path:
        """Resolve a URI to a local filesystem path, downloading if necessary."""


class S3DocumentStorage:
    """Stores documents in an S3-compatible object store (e.g. AWS S3 or MinIO)."""

    def __init__(
        self,
        bucket: str,
        *,
        endpoint_url: str | None = None,
        access_key_id: str | None = None,
        secret_access_key: str | None = None,
        region: str | None = None,
        prefix: str = "documents",
        ensure_bucket: bool = True,
        cache_dir: Path | None = None,
    ) -> None:
        client_kwargs: dict[str, str] = {}
        if endpoint_url:
            client_kwargs["endpoint_url"] = endpoint_url
        if access_key_id and secret_access_key:
            client_kwargs["aws_access_key_id"] = access_key_id
            client_kwargs["aws_secret_access_key"] = secret_access_key
        if region:
            client_kwargs["region_name"] = region

        self._client = boto3.client("s3", **client_kwargs)
        self._bucket = bucket
        self._prefix = prefix.strip("/")
        self._region = region
        self._endpoint_url = endpoint_url
        self._cache_dir = Path(cache_dir or Path(tempfile.gettempdir()) / "ai_extractor_cache")
        self._cache_dir.mkdir(parents=True, exist_ok=True)

        if ensure_bucket:
            self._ensure_bucket()

    async def store(
        self,
        fileobj: BinaryIO,
        *,
        object_name: str,
        content_type: str | None = None,
        metadata: dict[str, str] | None = None,
    ) -> str:
        extra_args: dict[str, dict[str, str] | str] = {}
        if content_type:
            extra_args["ContentType"] = content_type
        if metadata:
            extra_args["Metadata"] = metadata

        key = self._build_key(object_name)
        loop = asyncio.get_running_loop()

        def _upload() -> None:
            fileobj.seek(0)
            upload_kwargs: dict[str, object] = {}
            if extra_args:
                upload_kwargs["ExtraArgs"] = extra_args
            self._client.upload_fileobj(fileobj, self._bucket, key, **upload_kwargs)

        await loop.run_in_executor(None, _upload)
        return f"s3://{self._bucket}/{key}"

    async def list(self) -> list[StoredObject]:
        loop = asyncio.get_running_loop()

        def _list() -> list[StoredObject]:
            paginator = self._client.get_paginator("list_objects_v2")
            prefix = f"{self._prefix}/" if self._prefix else ""
            objects: list[StoredObject] = []
            for page in paginator.paginate(Bucket=self._bucket, Prefix=prefix):
                for entry in page.get("Contents", []):
                    key = entry["Key"]
                    if key.endswith("/"):
                        continue
                    name = key[len(prefix) :] if prefix and key.startswith(prefix) else key
                    objects.append(
                        StoredObject(
                            name=name,
                            uri=f"s3://{self._bucket}/{key}",
                            size_bytes=entry.get("Size"),
                            modified_at=entry.get("LastModified"),
                        )
                    )
            return sorted(objects, key=lambda item: item.name.lower())

        return await loop.run_in_executor(None, _list)

    def _build_key(self, object_name: str) -> str:
        object_name = object_name.lstrip("/")
        if not self._prefix:
            return object_name
        return f"{self._prefix}/{object_name}"

    def _ensure_bucket(self) -> None:
        try:
            self._client.head_bucket(Bucket=self._bucket)
        except ClientError as exc:
            error_code = exc.response.get("Error", {}).get("Code", "")
            if error_code not in {"404", "NoSuchBucket", "NotFound"}:
                raise
            create_kwargs: dict[str, object] = {"Bucket": self._bucket}
            use_location = self._endpoint_url is None and self._region and self._region != "us-east-1"
            if use_location:
                create_kwargs["CreateBucketConfiguration"] = {"LocationConstraint": self._region}
            self._client.create_bucket(**create_kwargs)

    def get_local_path(self, uri: str) -> Path:
        parsed = urlparse(uri)
        if parsed.scheme != "s3":
            raise ValueError(f"Unsupported URI for S3 storage: {uri}")
        bucket = parsed.netloc or self._bucket
        if bucket != self._bucket:
            raise ValueError(f"URI bucket {bucket} does not match configured bucket {self._bucket}")
        key = parsed.path.lstrip("/")
        if not key:
            raise ValueError(f"Invalid S3 key for URI: {uri}")
        cache_path = self._cache_dir / key
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        if not cache_path.exists():
            self._client.download_file(bucket, key, str(cache_path))
        return cache_path.resolve()


class LocalDocumentStorage:
    """Stores documents on the local filesystem, primarily for tests or fallback."""

    def __init__(self, base_directory: Path) -> None:
        self._base_directory = base_directory
        self._base_directory.mkdir(parents=True, exist_ok=True)

    async def store(
        self,
        fileobj: BinaryIO,
        *,
        object_name: str,
        content_type: str | None = None,
        metadata: dict[str, str] | None = None,
    ) -> str:
        del content_type, metadata  # Unused for local storage
        destination = self._base_directory / object_name
        destination.parent.mkdir(parents=True, exist_ok=True)

        loop = asyncio.get_running_loop()

        def _write() -> None:
            fileobj.seek(0)
            with destination.open("wb") as handle:
                while chunk := fileobj.read(8192):
                    handle.write(chunk)

        await loop.run_in_executor(None, _write)
        return str(destination.resolve())

    async def list(self) -> list[StoredObject]:
        loop = asyncio.get_running_loop()

        def _collect() -> list[StoredObject]:
            if not self._base_directory.exists():
                return []
            objects: list[StoredObject] = []
            for path in sorted(self._base_directory.glob("*")):
                if not path.is_file():
                    continue
                stat = path.stat()
                objects.append(
                    StoredObject(
                        name=path.name,
                        uri=str(path.resolve()),
                        size_bytes=stat.st_size,
                        modified_at=datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc),
                    )
                )
            return objects

        return await loop.run_in_executor(None, _collect)

    def get_local_path(self, uri: str) -> Path:
        path = Path(uri)
        if not path.is_absolute():
            path = (self._base_directory / uri).resolve()
        return path
