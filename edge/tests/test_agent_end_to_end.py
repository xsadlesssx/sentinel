"""Ende-zu-Ende mit echtem FFmpeg und synthetischem Video.

Kein echtes Material (CLAUDE.md Regel 6).
"""

from datetime import UTC, datetime
from pathlib import Path

import pytest

from sentinel_edge import clip, crypto
from sentinel_edge.agent import EdgeAgent
from sentinel_edge.config import EdgeConfig
from sentinel_edge.motion import MotionConfig, Zone
from sentinel_edge.outbox import Outbox
from tests.conftest import requires_ffmpeg

KEY = bytes(range(32))
# Ein weißes Quadrat wandert mit 40 Pixel/s über einen schwarzen Hintergrund.
# eval=frame ist nötig, sonst wertet FFmpeg den Ausdruck nur einmal aus.
MOVING_BLOCK = (
    "color=c=black:s=160x90:r=10[bg];color=c=white:s=24x24:r=10[fg];"
    "[bg][fg]overlay=x='mod(t*40\\,160)':y=30:eval=frame"
)
MPEG2 = ["-c:v", "mpeg2video", "-q:v", "5"]


def _config(data_dir: Path) -> EdgeConfig:
    return EdgeConfig(
        camera_id="cam-1",
        input_url="synthetisch",
        central_url="https://zentrale.test",
        device_token="geheim",
        clip_key=KEY,
        data_dir=data_dir,
        zones=[Zone("links", 0.0, 0.0, 0.5, 1.0)],
        motion=MotionConfig(),
        pre_seconds=1.0,
        post_seconds=1.0,
    )


@requires_ffmpeg
def test_moving_block_produces_encrypted_clip_bound_to_event(tmp_path: Path) -> None:
    config = _config(tmp_path / "edge")
    outbox = Outbox(tmp_path / "edge" / "outbox.db")
    started = datetime(2026, 12, 30, 9, 0, tzinfo=UTC)
    input_args = ["-f", "lavfi", "-t", "12", "-i", MOVING_BLOCK]
    agent = EdgeAgent(config, input_args, outbox, started, output_args=MPEG2)

    agent.start()
    assert agent.segmenter.wait(timeout=180) == 0
    agent.tick()
    agent.stop()

    entries = outbox.entries()
    assert entries, "Der Agent muss mindestens ein Ereignis speichern"
    event_id, status, clip_path = entries[0]
    assert status == "pending"
    assert clip_path is not None and clip_path.exists()

    payload = outbox.payload_of(event_id)
    assert payload is not None
    assert payload["zone_key"] == "links"
    assert payload["hint_type"] == "auffaellige_bewegung"
    assert payload["overlay"], "Die Box-Geometrie gehört zum Ereignis"

    aad = crypto.associated_data(event_id, payload["camera_id"], payload["occurred_at"])
    envelope = clip_path.read_bytes()
    plain = crypto.decrypt(envelope, KEY, aad)
    assert plain[0] == 0x47, "Der Klartext ist ein MPEG-TS-Strom (Sync-Byte 0x47)"

    other_aad = crypto.associated_data("andere-id", "cam-1", payload["occurred_at"])
    with pytest.raises(crypto.ClipDecryptionError):
        crypto.decrypt(envelope, KEY, other_aad)
    outbox.close()


@requires_ffmpeg
def test_static_scene_stores_no_events(tmp_path: Path) -> None:
    config = _config(tmp_path / "edge")
    outbox = Outbox(tmp_path / "edge" / "outbox.db")
    static = "color=c=black:s=160x90:r=10"
    agent = EdgeAgent(
        config,
        ["-f", "lavfi", "-t", "8", "-i", static],
        outbox,
        datetime(2026, 12, 30, 9, 0, tzinfo=UTC),
        output_args=MPEG2,
    )
    agent.start()
    agent.segmenter.wait(timeout=180)
    agent.tick()
    agent.stop()
    assert outbox.entries() == []
    outbox.close()


def test_clip_window_selection_uses_overlap(tmp_path: Path) -> None:
    from sentinel_edge.segmenter import Segment

    segments = [Segment(tmp_path / f"s{i}.ts", i * 2.0, i * 2.0 + 2.0) for i in range(4)]
    chosen = clip.select(segments, 3.0, 4.0)
    assert [s.start for s in chosen] == [2.0]
