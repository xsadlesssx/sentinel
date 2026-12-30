"""Integrationstests: Edge-Ingest, Prüfung, Clip-Zugriff, Mandantentrennung, Trainingssperre,
Audit-Export und Aufbewahrung gegen echtes PostgreSQL mit RLS (ADR-0003, ADR-0006, ADR-0007).

Voraussetzungen wie in test_rls.py: Migrationen bis 0002, SENTINEL_TEST_OWNER_URL,
SENTINEL_TEST_DATABASE_URL (Laufzeit-Rolle).
"""

import asyncio
import hashlib
import os
import secrets
import shutil
import subprocess
import uuid
from collections.abc import Coroutine, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app import clips_crypto
from app.auth.models import AuthenticatedUser
from app.auth.verifier import InvalidTokenError, TokenVerifier
from app.config import get_settings
from app.datenschutz.retention import purge_expired
from app.db.engine import create_engine
from app.edge.device import token_hash
from app.main import create_app
from app.storage import MemoryClipStore

APP_URL = os.getenv("SENTINEL_TEST_DATABASE_URL")
OWNER_URL = os.getenv("SENTINEL_TEST_OWNER_URL")
CLIP_KEY = "AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8="
PLAIN_CLIP = b"\x47TESTCLIP" * 16

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not (APP_URL and OWNER_URL),
        reason="SENTINEL_TEST_DATABASE_URL und SENTINEL_TEST_OWNER_URL sind nicht gesetzt",
    ),
]


def run[T](coroutine: Coroutine[Any, Any, T]) -> T:
    return asyncio.run(coroutine)


def _owner() -> AsyncEngine:
    assert OWNER_URL is not None
    return create_async_engine(OWNER_URL)


class _Users(TokenVerifier):
    """Testverifizierer: Bearer-Token → Nutzer. Ersetzt nur die Keycloak-Prüfung."""

    def __init__(self, users: dict[str, AuthenticatedUser]) -> None:  # noqa: D107
        self._users = users

    def verify(self, token: str) -> AuthenticatedUser:
        user = self._users.get(token)
        if user is None:
            raise InvalidTokenError("unbekannt")
        return user


@dataclass
class World:
    tenant_a: uuid.UUID
    tenant_b: uuid.UUID
    camera_id: uuid.UUID
    device_id: uuid.UUID
    device_token: str
    users: dict[str, AuthenticatedUser]
    mitarbeiter_user: uuid.UUID
    admin_user: uuid.UUID
    user_tokens: dict[str, str]


async def _seed() -> World:
    tenant_a, tenant_b = uuid.uuid4(), uuid.uuid4()
    camera_id, device_id = uuid.uuid4(), uuid.uuid4()
    device_token = secrets.token_urlsafe(32)
    engine = _owner()
    subjects = {
        "mitarbeiter": f"sub-m-{uuid.uuid4()}",
        "admin": f"sub-a-{uuid.uuid4()}",
        "auditor": f"sub-u-{uuid.uuid4()}",
        "fremd": f"sub-f-{uuid.uuid4()}",
    }
    ids = {role: uuid.uuid4() for role in subjects}
    try:
        async with engine.begin() as c:
            await c.execute(
                text("INSERT INTO tenants (id, name) VALUES (:a, 'Filiale A'), (:b, 'Filiale B')"),
                {"a": tenant_a, "b": tenant_b},
            )
            for role, subject in subjects.items():
                await c.execute(
                    text("INSERT INTO users (id, oidc_subject) VALUES (:id, :s)"),
                    {"id": ids[role], "s": subject},
                )
            memberships = [
                (tenant_a, ids["mitarbeiter"], "mitarbeiter"),
                (tenant_a, ids["admin"], "admin"),
                (tenant_a, ids["auditor"], "auditor"),
                (tenant_b, ids["fremd"], "mitarbeiter"),
            ]
            for tenant, user, role in memberships:
                await c.execute(
                    text("INSERT INTO memberships (tenant_id, user_id, role) VALUES (:t, :u, :r)"),
                    {"t": tenant, "u": user, "r": role},
                )
            await c.execute(
                text("INSERT INTO cameras (id, tenant_id, name) VALUES (:c, :t, 'Eingang')"),
                {"c": camera_id, "t": tenant_a},
            )
            await c.execute(
                text(
                    "INSERT INTO edge_devices (id, tenant_id, camera_id, name, token_hash) "
                    "VALUES (:d, :t, :c, 'Edge 1', :h)"
                ),
                {"d": device_id, "t": tenant_a, "c": camera_id, "h": token_hash(device_token)},
            )
    finally:
        await engine.dispose()
    # Der Nutzer "fremd" ist Mitarbeiter in Mandant B. Token-Rolle und Mitgliedschaft passen.
    token_roles = {
        "mitarbeiter": "mitarbeiter",
        "admin": "admin",
        "auditor": "auditor",
        "fremd": "mitarbeiter",
    }
    users = {
        f"jwt-{role}": AuthenticatedUser(
            subject=subjects[role], roles=frozenset({token_roles[role]})
        )
        for role in subjects
    }
    return World(
        tenant_a=tenant_a,
        tenant_b=tenant_b,
        camera_id=camera_id,
        device_id=device_id,
        device_token=device_token,
        users=users,
        mitarbeiter_user=ids["mitarbeiter"],
        admin_user=ids["admin"],
        user_tokens={role: f"jwt-{role}" for role in subjects},
    )


@pytest.fixture
def world(monkeypatch: pytest.MonkeyPatch) -> Iterator[World]:
    monkeypatch.setenv("SENTINEL_DATABASE_URL", APP_URL or "")
    monkeypatch.setenv("SENTINEL_CLIP_KEY", CLIP_KEY)
    monkeypatch.setenv("SENTINEL_ENVIRONMENT", "test")
    get_settings.cache_clear()
    yield run(_seed())
    get_settings.cache_clear()


def _client(world: World, store: MemoryClipStore) -> TestClient:
    return TestClient(create_app(token_verifier=_Users(world.users), clip_store=store))


def _device(world: World) -> dict[str, str]:
    return {"Authorization": f"Device {world.device_token}"}


def _staff(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _event(world: World, **overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "id": str(uuid.uuid4()),
        "camera_id": str(world.camera_id),
        "zone_key": "links",
        "hint_type": "auffaellige_bewegung",
        "occurred_at": datetime.now(UTC).replace(microsecond=0).isoformat(),
        "duration_ms": 1200,
        "overlay": [{"x": 0.1, "y": 0.2, "w": 0.1, "h": 0.2}],
    }
    base.update(overrides)
    return base


def _envelope_for(event: dict[str, object], camera_id: str) -> bytes:
    return _envelope_with(PLAIN_CLIP, event, camera_id)


def _envelope_with(plain: bytes, event: dict[str, object], camera_id: str) -> bytes:
    """Verschlüsselt beliebige Klartexte wie der Edge-Agent (ADR-0007)."""
    """Verschlüsselt wie der Edge-Agent (Format ADR-0007), damit der Clip-Pfad echt geprüft wird."""
    key = clips_crypto.parse_key(CLIP_KEY)
    aad = clips_crypto.associated_data(str(event["id"]), camera_id, str(event["occurred_at"]))
    nonce = os.urandom(clips_crypto.NONCE_BYTES)
    ciphertext = AESGCM(key).encrypt(nonce, plain, aad)
    return clips_crypto.MAGIC + bytes([clips_crypto.VERSION]) + nonce + ciphertext


def _count(sql: str, params: dict[str, Any]) -> Any:
    async def query() -> Any:
        engine = _owner()
        try:
            async with engine.connect() as c:
                return (await c.execute(text(sql), params)).scalar_one()
        finally:
            await engine.dispose()

    return run(query())


def test_ingest_is_idempotent_and_bound_to_camera_and_token(world: World) -> None:
    store = MemoryClipStore()
    event = _event(world)
    with _client(world, store) as client:
        assert (
            client.post("/api/v1/edge/events", json=event, headers=_device(world)).status_code
            == 201
        )
        again = client.post("/api/v1/edge/events", json=event, headers=_device(world))
        assert again.status_code == 200
        other_camera = _event(world, camera_id=str(uuid.uuid4()))
        assert (
            client.post(
                "/api/v1/edge/events", json=other_camera, headers=_device(world)
            ).status_code
            == 403
        )
        with_person = _event(world, kleidung="rot")
        assert (
            client.post("/api/v1/edge/events", json=with_person, headers=_device(world)).status_code
            == 422
        )
        assert (
            client.post(
                "/api/v1/edge/events",
                json=_event(world),
                headers={"Authorization": "Device " + "x" * 40},
            ).status_code
            == 401
        )
        assert client.post("/api/v1/edge/events", json=_event(world)).status_code == 401
    assert (
        _count("SELECT count(*) FROM hints WHERE id = :id", {"id": uuid.UUID(str(event["id"]))})
        == 1
    )


def test_clip_upload_checks_checksum_format_and_idempotency(world: World) -> None:
    store = MemoryClipStore()
    event = _event(world)
    envelope = _envelope_for(event, str(world.camera_id))
    digest = hashlib.sha256(envelope).hexdigest()
    with _client(world, store) as client:
        assert (
            client.post("/api/v1/edge/events", json=event, headers=_device(world)).status_code
            == 201
        )
        url = f"/api/v1/edge/events/{event['id']}/clip"
        base = {**_device(world), "Content-Type": "application/octet-stream"}
        assert (
            client.put(
                url, content=envelope, headers={**base, "X-Clip-SHA256": "0" * 64}
            ).status_code
            == 422
        )
        junk = b"kein clip" * 20
        junk_digest = hashlib.sha256(junk).hexdigest()
        assert (
            client.put(
                url, content=junk, headers={**base, "X-Clip-SHA256": junk_digest}
            ).status_code
            == 422
        )
        assert (
            client.put(url, content=envelope, headers={**base, "X-Clip-SHA256": digest}).status_code
            == 204
        )
        assert (
            client.put(url, content=envelope, headers={**base, "X-Clip-SHA256": digest}).status_code
            == 204
        )
        changed = _envelope_for(event, str(world.camera_id))
        changed_digest = hashlib.sha256(changed).hexdigest()
        assert (
            client.put(
                url, content=changed, headers={**base, "X-Clip-SHA256": changed_digest}
            ).status_code
            == 409
        )
    assert store.keys() == [f"{world.tenant_a}/{event['id']}.snt"]


def test_review_clip_access_and_audit_trail(world: World) -> None:
    store = MemoryClipStore()
    event = _event(world)
    envelope = _envelope_for(event, str(world.camera_id))
    digest = hashlib.sha256(envelope).hexdigest()
    with _client(world, store) as client:
        client.post("/api/v1/edge/events", json=event, headers=_device(world))
        client.put(
            f"/api/v1/edge/events/{event['id']}/clip",
            content=envelope,
            headers={**_device(world), "X-Clip-SHA256": digest},
        )
        listing = client.get("/api/v1/hints", headers=_staff(world.user_tokens["mitarbeiter"]))
        assert listing.status_code == 200
        item = next(h for h in listing.json() if h["id"] == event["id"])
        assert item["has_clip"] is True and item["status"] == "offen"

        assert (
            client.post(
                f"/api/v1/hints/{event['id']}/review",
                json={"decision": "bestaetigt"},
                headers=_staff(world.user_tokens["auditor"]),
            ).status_code
            == 403
        )

        reviewed = client.post(
            f"/api/v1/hints/{event['id']}/review",
            json={"decision": "bestaetigt", "note": "Sichtprüfung erledigt"},
            headers=_staff(world.user_tokens["mitarbeiter"]),
        )
        assert reviewed.status_code == 200
        assert reviewed.json()["status"] == "bestaetigt"
        assert (
            client.post(
                f"/api/v1/hints/{event['id']}/review",
                json={"decision": "verworfen"},
                headers=_staff(world.user_tokens["mitarbeiter"]),
            ).status_code
            == 409
        )

        clip = client.get(
            f"/api/v1/hints/{event['id']}/clip", headers=_staff(world.user_tokens["mitarbeiter"])
        )
        assert clip.status_code == 200
        assert clip.content == PLAIN_CLIP
        assert clip.headers["Cache-Control"] == "no-store"

    actions = _count(
        "SELECT count(*) FROM audit_log WHERE tenant_id = :t AND target_id = :id "
        "AND action IN ('hint.reviewed', 'clip.accessed')",
        {"t": world.tenant_a, "id": str(event["id"])},
    )
    assert actions == 2


def test_other_tenant_cannot_see_or_open_hints(world: World) -> None:
    store = MemoryClipStore()
    event = _event(world)
    with _client(world, store) as client:
        client.post("/api/v1/edge/events", json=event, headers=_device(world))
        foreign = _staff(world.user_tokens["mitarbeiter"])
        assert client.get(f"/api/v1/hints/{event['id']}", headers=foreign).status_code == 200

        stranger = {"Authorization": "Bearer jwt-fremd"}
        assert client.get(f"/api/v1/hints/{event['id']}", headers=stranger).status_code == 404
        assert client.get("/api/v1/hints?status=alle", headers=stranger).json() == []


def test_training_samples_only_when_allowed_and_without_clip(world: World) -> None:
    store = MemoryClipStore()
    first, second = _event(world), _event(world)
    with _client(world, store) as client:
        client.post("/api/v1/edge/events", json=first, headers=_device(world))
        client.post("/api/v1/edge/events", json=second, headers=_device(world))
        admin = _staff(world.user_tokens["admin"])
        mitarbeiter = _staff(world.user_tokens["mitarbeiter"])

        client.post(
            f"/api/v1/hints/{first['id']}/review",
            json={"decision": "verworfen"},
            headers=mitarbeiter,
        )
        assert (
            _count(
                "SELECT count(*) FROM training_samples WHERE hint_id = :h",
                {"h": uuid.UUID(str(first["id"]))},
            )
            == 0
        )

        assert (
            client.put(
                "/api/v1/datenschutz/einstellungen",
                json={"retention_days": 30, "training_allowed": True},
                headers=mitarbeiter,
            ).status_code
            == 403
        )
        assert (
            client.put(
                "/api/v1/datenschutz/einstellungen",
                json={"retention_days": 30, "training_allowed": True, "clip": "ja"},
                headers=admin,
            ).status_code
            == 422
        )
        saved = client.put(
            "/api/v1/datenschutz/einstellungen",
            json={"retention_days": 30, "training_allowed": True},
            headers=admin,
        )
        assert saved.status_code == 200
        client.post(
            f"/api/v1/hints/{second['id']}/review",
            json={"decision": "bestaetigt"},
            headers=mitarbeiter,
        )

    assert (
        _count(
            "SELECT count(*) FROM training_samples WHERE hint_id = :h",
            {"h": uuid.UUID(str(second["id"]))},
        )
        == 1
    )
    assert (
        _count(
            "SELECT count(*) FROM information_schema.columns WHERE table_name = 'training_samples' "
            "AND column_name IN ('clip_key', 'occurred_at', 'camera_id')",
            {},
        )
        == 0
    )


def test_auditor_exports_csv_and_export_is_logged(world: World) -> None:
    store = MemoryClipStore()
    event = _event(world)
    with _client(world, store) as client:
        client.post("/api/v1/edge/events", json=event, headers=_device(world))
        client.post(
            f"/api/v1/hints/{event['id']}/review",
            json={"decision": "verworfen"},
            headers=_staff(world.user_tokens["mitarbeiter"]),
        )
        export = client.get(
            "/api/v1/audit/export?limit=500", headers=_staff(world.user_tokens["auditor"])
        )
        assert export.status_code == 200
        assert export.headers["content-type"].startswith("text/csv")
        assert "hint.reviewed" in export.text
        forbidden = client.get(
            "/api/v1/audit/export", headers=_staff(world.user_tokens["mitarbeiter"])
        )
        assert forbidden.status_code == 403
    assert (
        _count(
            "SELECT count(*) FROM audit_log WHERE tenant_id = :t AND action = 'audit.exportiert'",
            {"t": world.tenant_a},
        )
        >= 1
    )
    assert (
        _count(
            "SELECT count(*) FROM audit_log WHERE tenant_id = :t AND action = 'zugriff.abgelehnt'",
            {"t": world.tenant_a},
        )
        >= 1
    )


def test_revoked_device_is_refused(world: World) -> None:
    async def revoke() -> None:
        engine = _owner()
        try:
            async with engine.begin() as c:
                await c.execute(
                    text("UPDATE edge_devices SET revoked_at = now() WHERE id = :d"),
                    {"d": world.device_id},
                )
        finally:
            await engine.dispose()

    run(revoke())
    with _client(world, MemoryClipStore()) as client:
        assert (
            client.post(
                "/api/v1/edge/events", json=_event(world), headers=_device(world)
            ).status_code
            == 401
        )


def test_clip_routes_are_closed_without_key(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SENTINEL_CLIP_KEY", raising=False)
    get_settings.cache_clear()
    event = _event(world)
    with TestClient(
        create_app(token_verifier=_Users(world.users), clip_store=MemoryClipStore())
    ) as client:
        client.post("/api/v1/edge/events", json=event, headers=_device(world))
        response = client.get(
            f"/api/v1/hints/{event['id']}/clip", headers=_staff(world.user_tokens["mitarbeiter"])
        )
        assert response.status_code == 503


def test_retention_deletes_expired_hints_and_clips(world: World) -> None:
    store = MemoryClipStore()
    old_id = uuid.uuid4()
    key = f"{world.tenant_a}/{old_id}.snt"

    async def scenario() -> tuple[int, int]:
        owner = _owner()
        try:
            async with owner.begin() as c:
                await c.execute(
                    text(
                        "INSERT INTO hints (id, tenant_id, camera_id, device_id, zone_key, "
                        "hint_type, "
                        "occurred_at, duration_ms, clip_key, clip_sha256, clip_bytes) VALUES "
                        "(:id, :t, :c, :d, 'links', 'auffaellige_bewegung', :old, 500, :key, "
                        ":sha, 10)"
                    ),
                    {
                        "id": old_id,
                        "t": world.tenant_a,
                        "c": world.camera_id,
                        "d": world.device_id,
                        "old": datetime.now(UTC) - timedelta(days=60),
                        "key": key,
                        "sha": "a" * 64,
                    },
                )
        finally:
            await owner.dispose()
        await store.put(key, b"verschluesselt")
        app_engine = create_engine(APP_URL or "")
        try:
            result = await purge_expired(app_engine, store, world.tenant_a, datetime.now(UTC))
        finally:
            await app_engine.dispose()
        return result.hints_deleted, result.clips_deleted

    deleted_hints, deleted_clips = run(scenario())
    assert deleted_hints >= 1
    assert deleted_clips >= 1
    assert key not in store
    assert (
        _count(
            "SELECT count(*) FROM audit_log WHERE tenant_id = :t "
            "AND action = 'retention.bereinigt'",
            {"t": world.tenant_a},
        )
        >= 1
    )


def test_wissenskatalog_ist_fuer_mitglieder_lesbar_und_ohne_anmeldung_geschlossen(
    world: World,
) -> None:
    with _client(world, MemoryClipStore()) as client:
        allowed = client.get("/api/v1/wissenskatalog", headers=_staff(world.user_tokens["auditor"]))
        assert allowed.status_code == 200
        body = allowed.json()
        assert body["version"] == "1"
        assert body["typen"][0]["schluessel"] == "auffaellige_bewegung"
        assert client.get("/api/v1/wissenskatalog").status_code == 401


def _ts_clip(ffmpeg: str, folder: Path) -> bytes:
    out = folder / "clip.ts"
    subprocess.run(
        [
            ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "testsrc=size=160x90:rate=5",
            "-t",
            "2",
            "-c:v",
            "mpeg2video",
            "-f",
            "mpegts",
            str(out),
        ],
        check=True,
    )
    return out.read_bytes()


def test_vorschau_liefert_mp4_und_wird_protokolliert(
    world: World, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        pytest.skip("ffmpeg nicht installiert")
    monkeypatch.setenv("SENTINEL_FFMPEG_BIN", ffmpeg)
    get_settings.cache_clear()
    store = MemoryClipStore()
    event = _event(world)
    plain = _ts_clip(ffmpeg, tmp_path)
    envelope = _envelope_with(plain, event, str(world.camera_id))
    digest = hashlib.sha256(envelope).hexdigest()
    with _client(world, store) as client:
        assert (
            client.post("/api/v1/edge/events", json=event, headers=_device(world)).status_code
            == 201
        )
        upload = client.put(
            f"/api/v1/edge/events/{event['id']}/clip",
            content=envelope,
            headers={
                **_device(world),
                "Content-Type": "application/octet-stream",
                "X-Clip-SHA256": digest,
            },
        )
        assert upload.status_code == 204
        staff = _staff(world.user_tokens["mitarbeiter"])
        preview = client.get(f"/api/v1/hints/{event['id']}/clip?format=mp4", headers=staff)
        assert preview.status_code == 200
        assert preview.headers["content-type"] == "video/mp4"
        assert preview.content[4:8] == b"ftyp"
        original = client.get(f"/api/v1/hints/{event['id']}/clip", headers=staff)
        assert original.status_code == 200
        assert original.content == plain
    assert (
        _count(
            "SELECT count(*) FROM audit_log WHERE tenant_id = :t AND action = 'clip.accessed' "
            "AND payload->>'format' = 'mp4'",
            {"t": world.tenant_a},
        )
        >= 1
    )


def test_vorschau_ohne_konfiguration_ist_geschlossen(world: World) -> None:
    with _client(world, MemoryClipStore()) as client:
        response = client.get(
            f"/api/v1/hints/{uuid.uuid4()}/clip?format=mp4",
            headers=_staff(world.user_tokens["mitarbeiter"]),
        )
        assert response.status_code == 503
