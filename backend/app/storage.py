"""Objektspeicher für verschlüsselte Clips (ADR-0001: SeaweedFS über die S3-API).

Die Clips sind schon vor dem Hochladen verschlüsselt (ADR-0007). Serverseitige Verschlüsselung
(SSE-S3) braucht eine SeaweedFS-Konfiguration und ist nicht aktiv.
"""

import asyncio
from typing import Any, Protocol

from app.config import Settings


class ClipStore(Protocol):
    async def put(self, key: str, data: bytes) -> None: ...

    async def get(self, key: str) -> bytes: ...

    async def delete(self, key: str) -> None: ...


class ClipNotFoundError(LookupError):
    """Der Clip fehlt im Speicher, obwohl der Hinweis darauf zeigt."""


class MemoryClipStore:
    """Speicher im Arbeitsspeicher. Für Tests und lokale Läufe ohne Objektspeicher."""

    def __init__(self) -> None:
        self._objects: dict[str, bytes] = {}

    async def put(self, key: str, data: bytes) -> None:
        self._objects[key] = data

    async def get(self, key: str) -> bytes:
        try:
            return self._objects[key]
        except KeyError as exc:
            raise ClipNotFoundError("Clip nicht gefunden") from exc

    async def delete(self, key: str) -> None:
        self._objects.pop(key, None)

    def __contains__(self, key: object) -> bool:
        return key in self._objects

    def keys(self) -> list[str]:
        return sorted(self._objects)


class S3ClipStore:
    def __init__(self, client: Any, bucket: str) -> None:
        self._client = client
        self._bucket = bucket

    @classmethod
    def from_settings(cls, settings: Settings) -> "S3ClipStore":
        import boto3
        from botocore.config import Config

        if settings.s3_endpoint_url is None or settings.s3_access_key is None:
            raise RuntimeError("Objektspeicher ist nicht konfiguriert")
        secret = settings.s3_secret_key.get_secret_value() if settings.s3_secret_key else None
        client = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint_url,
            aws_access_key_id=settings.s3_access_key.get_secret_value(),
            aws_secret_access_key=secret,
            region_name=settings.s3_region,
            config=Config(signature_version="s3v4"),
        )
        return cls(client, settings.s3_bucket)

    async def put(self, key: str, data: bytes) -> None:
        await asyncio.to_thread(
            self._client.put_object,
            Bucket=self._bucket,
            Key=key,
            Body=data,
            ContentType="application/octet-stream",
        )

    async def get(self, key: str) -> bytes:
        response = await asyncio.to_thread(self._client.get_object, Bucket=self._bucket, Key=key)
        body = response["Body"]
        data: bytes = await asyncio.to_thread(body.read)
        return data

    async def delete(self, key: str) -> None:
        await asyncio.to_thread(self._client.delete_object, Bucket=self._bucket, Key=key)


def build_clip_store(settings: Settings) -> ClipStore | None:
    if settings.s3_endpoint_url is None or settings.s3_access_key is None:
        return None
    return S3ClipStore.from_settings(settings)
