"""Edge-Konfiguration aus Umgebungsvariablen (Präfix SENTINEL_EDGE_). Secrets nie ausgeben."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from uuid import UUID

from sentinel_edge.crypto import parse_key
from sentinel_edge.motion import MotionConfig, Zone


class ConfigError(ValueError):
    pass


@dataclass(frozen=True)
class EdgeConfig:
    camera_id: str
    input_url: str
    central_url: str
    device_token: str = field(repr=False)
    clip_key: bytes = field(repr=False)
    data_dir: Path
    zones: list[Zone]
    motion: MotionConfig
    width: int = 160
    height: int = 90
    fps: int = 5
    segment_seconds: int = 2
    pre_seconds: float = 5.0
    post_seconds: float = 5.0


def load_zones(path: Path) -> list[Zone]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ConfigError("Zonen-Datei ist nicht lesbar oder kein gültiges JSON") from exc
    if not isinstance(raw, list) or not raw:
        raise ConfigError("Zonen-Datei braucht mindestens eine Zone")
    try:
        return [Zone(**item) for item in raw]
    except (TypeError, ValueError) as exc:
        raise ConfigError(f"Ungültige Zone: {exc}") from exc


def load_config(env: dict[str, str] | None = None) -> EdgeConfig:
    source = dict(os.environ if env is None else env)

    def require(name: str) -> str:
        value = source.get(name, "").strip()
        if not value:
            raise ConfigError(f"{name} fehlt")
        return value

    zones_path = Path(require("SENTINEL_EDGE_ZONES_FILE"))
    return EdgeConfig(
        camera_id=str(UUID(require("SENTINEL_EDGE_CAMERA_ID"))),
        input_url=require("SENTINEL_EDGE_INPUT_URL"),
        central_url=require("SENTINEL_EDGE_CENTRAL_URL"),
        device_token=require("SENTINEL_EDGE_DEVICE_TOKEN"),
        clip_key=parse_key(require("SENTINEL_CLIP_KEY")),
        data_dir=Path(source.get("SENTINEL_EDGE_DATA_DIR", "edge-data")),
        zones=load_zones(zones_path),
        motion=MotionConfig(),
    )
