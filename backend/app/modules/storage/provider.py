import asyncio
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Literal, Protocol
from urllib.parse import quote

import aioboto3
from botocore.config import Config
from botocore.exceptions import ClientError

from app.core.config import get_settings
from app.core.errors import NotConfigured


@dataclass(frozen=True)
class ObjectInfo:
    size: int


class ObjectMissing(Exception):
    pass


CHUNK_BYTES = 1024 * 1024


class StorageProvider(Protocol):
    async def presign_put(self, key: str, content_type: str, size: int, expires: int) -> str: ...

    async def presign_get(self, key: str, filename: str, expires: int) -> str: ...

    async def presign_view(self, key: str, content_type: str, expires: int) -> str:
        """A URL that renders in the page: only for objects this app made itself."""
        ...

    def iter_chunks(self, key: str) -> AsyncIterator[bytes]:
        """The object's bytes; raises ObjectMissing when there is no such object."""
        ...

    async def head(self, key: str) -> ObjectInfo | None: ...

    async def put_bytes(self, key: str, data: bytes, content_type: str) -> None: ...

    async def delete(self, key: str) -> None: ...

    async def close(self) -> None: ...


def attachment_disposition(filename: str) -> str:
    """Always download, never render: an uploaded HTML or SVG must not run."""
    fallback = "".join(c if c.isascii() and c.isprintable() else "_" for c in filename)
    fallback = fallback.replace("\\", "_").replace('"', "_")
    return f"attachment; filename=\"{fallback}\"; filename*=UTF-8''{quote(filename, safe='')}"


class S3StorageProvider:
    def __init__(
        self,
        *,
        endpoint_url: str,
        public_endpoint_url: str,
        region: str,
        bucket: str,
        access_key: str,
        secret_key: str,
        addressing_style: Literal["path", "virtual", "auto"],
    ) -> None:
        self._bucket = bucket
        self._endpoint = endpoint_url or None
        self._public_endpoint = public_endpoint_url or self._endpoint
        self._session = aioboto3.Session(
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            region_name=region,
        )
        self._config = Config(
            signature_version="s3v4",
            s3={"addressing_style": addressing_style},
            # Default checksums would be signed into upload URLs, which browsers cannot satisfy.
            request_checksum_calculation="when_required",
            response_checksum_validation="when_required",
            connect_timeout=3,
            read_timeout=10,
            retries={"max_attempts": 2},
        )
        self._clients: dict[str | None, Any] = {}
        self._stack = AsyncExitStack()
        self._lock = asyncio.Lock()

    async def _client(self, endpoint: str | None) -> Any:
        async with self._lock:
            if endpoint not in self._clients:
                self._clients[endpoint] = await self._stack.enter_async_context(
                    self._session.client("s3", endpoint_url=endpoint, config=self._config)
                )
            return self._clients[endpoint]

    async def presign_put(self, key: str, content_type: str, size: int, expires: int) -> str:
        client = await self._client(self._public_endpoint)
        # ContentLength is signed, so the store rejects a body of any other size.
        url: str = await client.generate_presigned_url(
            "put_object",
            Params={
                "Bucket": self._bucket,
                "Key": key,
                "ContentType": content_type,
                "ContentLength": size,
            },
            ExpiresIn=expires,
        )
        return url

    async def presign_get(self, key: str, filename: str, expires: int) -> str:
        client = await self._client(self._public_endpoint)
        url: str = await client.generate_presigned_url(
            "get_object",
            Params={
                "Bucket": self._bucket,
                "Key": key,
                "ResponseContentDisposition": attachment_disposition(filename),
            },
            ExpiresIn=expires,
        )
        return url

    async def presign_view(self, key: str, content_type: str, expires: int) -> str:
        client = await self._client(self._public_endpoint)
        url: str = await client.generate_presigned_url(
            "get_object",
            Params={
                "Bucket": self._bucket,
                "Key": key,
                "ResponseContentType": content_type,
                "ResponseContentDisposition": "inline",
                "ResponseCacheControl": f"private, max-age={expires}",
            },
            ExpiresIn=expires,
        )
        return url

    async def iter_chunks(self, key: str) -> AsyncIterator[bytes]:
        client = await self._client(self._endpoint)
        try:
            response = await client.get_object(Bucket=self._bucket, Key=key)
        except ClientError as exc:
            if exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode") == 404:
                raise ObjectMissing(key) from None
            raise
        body = response["Body"]
        try:
            while chunk := await body.read(CHUNK_BYTES):
                yield chunk
        finally:
            body.close()

    async def head(self, key: str) -> ObjectInfo | None:
        client = await self._client(self._endpoint)
        try:
            response = await client.head_object(Bucket=self._bucket, Key=key)
        except ClientError as exc:
            if exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode") == 404:
                return None
            raise
        return ObjectInfo(size=response["ContentLength"])

    async def put_bytes(self, key: str, data: bytes, content_type: str) -> None:
        client = await self._client(self._endpoint)
        await client.put_object(Bucket=self._bucket, Key=key, Body=data, ContentType=content_type)

    async def delete(self, key: str) -> None:
        client = await self._client(self._endpoint)
        try:
            await client.delete_object(Bucket=self._bucket, Key=key)
        except ClientError as exc:
            # The bundled store has no bucket until the first upload: nothing to delete.
            if exc.response.get("Error", {}).get("Code") != "NoSuchBucket":
                raise

    async def close(self) -> None:
        self._clients.clear()
        await self._stack.aclose()


class InMemoryStorageProvider:
    """Stands in for S3 in tests; an "upload" is a call to put_bytes."""

    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}

    async def presign_put(self, key: str, content_type: str, size: int, expires: int) -> str:
        return f"memory://put/{key}"

    async def presign_get(self, key: str, filename: str, expires: int) -> str:
        return f"memory://get/{key}?filename={quote(filename)}"

    async def presign_view(self, key: str, content_type: str, expires: int) -> str:
        return f"memory://view/{key}"

    async def iter_chunks(self, key: str) -> AsyncIterator[bytes]:
        if key not in self.objects:
            raise ObjectMissing(key)
        data = self.objects[key]
        for start in range(0, len(data), CHUNK_BYTES):
            yield data[start : start + CHUNK_BYTES]

    async def head(self, key: str) -> ObjectInfo | None:
        data = self.objects.get(key)
        return None if data is None else ObjectInfo(size=len(data))

    async def put_bytes(self, key: str, data: bytes, content_type: str) -> None:
        self.objects[key] = data

    async def delete(self, key: str) -> None:
        self.objects.pop(key, None)

    async def close(self) -> None:
        return None


@lru_cache
def get_storage() -> StorageProvider:
    settings = get_settings()
    if not (settings.s3_access_key and settings.s3_secret_key):
        raise NotConfigured("File storage is not configured")
    return S3StorageProvider(
        endpoint_url=settings.s3_endpoint_url,
        public_endpoint_url=settings.s3_public_endpoint_url,
        region=settings.s3_region,
        bucket=settings.s3_bucket,
        access_key=settings.s3_access_key,
        secret_key=settings.s3_secret_key,
        addressing_style=settings.s3_addressing_style,
    )


def get_optional_storage() -> StorageProvider | None:
    """For reads that still work, without previews, when no store is configured."""
    try:
        return get_storage()
    except NotConfigured:
        return None


async def close_storage() -> None:
    if get_storage.cache_info().currsize:
        await get_storage().close()
        get_storage.cache_clear()
