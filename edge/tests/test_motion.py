from datetime import UTC, datetime

import pytest

from sentinel_edge.events import HINT_TYPE, to_edge_event
from sentinel_edge.motion import MotionConfig, MotionDetector, MotionEvent, Zone

W, H = 40, 20
FORBIDDEN_KEYS = {
    "kleidung",
    "aussehen",
    "alter",
    "geschlecht",
    "herkunft",
    "gesicht",
    "person",
    "clothing",
    "appearance",
    "age",
    "gender",
    "face",
}


def frame(bright: list[tuple[int, int, int, int]] | None = None, base: int = 40) -> bytes:
    data = bytearray([base]) * (W * H)
    for x0, y0, x1, y1 in bright or []:
        for y in range(y0, y1):
            for x in range(x0, x1):
                data[y * W + x] = 230
    return bytes(data)


def moving_frames(count: int, zone_left: bool = True) -> list[bytes]:
    """Ein heller Block wandert von links nach rechts. Der Block landet in der linken Hälfte."""
    frames: list[bytes] = []
    for step in range(count):
        x = 2 + step * 2
        frames.append(frame([(x, 4, min(W, x + 6), 12)]))
    return frames


ZONES = [Zone("links", 0.0, 0.0, 0.5, 1.0), Zone("rechts", 0.5, 0.0, 0.5, 1.0)]
FAST = MotionConfig(debounce_frames=2, quiet_frames=3, cooldown_seconds=5.0, daily_cap=50)


def run(detector: MotionDetector, frames: list[bytes], step: float = 0.2) -> list[MotionEvent]:
    events: list[MotionEvent] = []
    for index, data in enumerate(frames):
        events.extend(detector.process(data, index * step))
    events.extend(detector.flush())
    return events


def test_static_scene_produces_no_events() -> None:
    detector = MotionDetector(W, H, ZONES, FAST)
    assert run(detector, [frame() for _ in range(40)]) == []


def test_moving_block_in_zone_creates_event_with_box() -> None:
    detector = MotionDetector(W, H, ZONES, FAST)
    events = run(detector, moving_frames(12) + [frame() for _ in range(10)])
    links = [e for e in events if e.zone_key == "links"]
    assert len(links) >= 1
    box = links[0].boxes[0]
    assert 0.0 <= box.x < 0.5 and box.w > 0
    assert box.x + box.w <= 0.5 + 1e-9
    assert all(e.zone_key != "rechts" or e.start >= 0 for e in events)


def test_single_frame_flicker_is_debounced() -> None:
    detector = MotionDetector(W, H, ZONES, FAST)
    frames = [frame(), frame([(4, 4, 10, 12)]), frame()] + [frame() for _ in range(10)]
    assert run(detector, frames) == []


def test_cooldown_blocks_second_event_in_same_zone() -> None:
    detector = MotionDetector(
        W,
        H,
        ZONES,
        MotionConfig(debounce_frames=2, quiet_frames=2, cooldown_seconds=100.0, daily_cap=50),
    )
    first = moving_frames(8)
    gap = [frame() for _ in range(6)]
    again = moving_frames(8)
    events = run(detector, first + gap + again)
    assert len([e for e in events if e.zone_key == "links"]) == 1


def test_daily_cap_limits_events_per_camera() -> None:
    detector = MotionDetector(
        W,
        H,
        ZONES,
        MotionConfig(debounce_frames=2, quiet_frames=2, cooldown_seconds=0.0, daily_cap=1),
    )
    cycle = moving_frames(6) + [frame() for _ in range(4)]
    events = run(detector, cycle * 4)
    assert len(events) == 1


def test_zone_validation_and_frame_size() -> None:
    with pytest.raises(ValueError):
        Zone("kaputt", 0.9, 0.0, 0.5, 1.0)
    with pytest.raises(ValueError):
        Zone("", 0.0, 0.0, 0.5, 0.5)
    with pytest.raises(ValueError):
        MotionDetector(W, H, [Zone("a", 0, 0, 1, 1), Zone("a", 0, 0, 1, 1)])
    detector = MotionDetector(W, H, ZONES, FAST)
    with pytest.raises(ValueError):
        detector.process(b"zu kurz", 0.0)


def test_event_payload_contains_only_technical_fields() -> None:
    event = MotionEvent("links", 3.0, 4.5, [])
    edge_event = to_edge_event(event, "cam-1", datetime(2026, 12, 30, 9, 0, tzinfo=UTC))
    payload = edge_event.payload()
    assert payload["hint_type"] == HINT_TYPE
    assert payload["occurred_at"].startswith("2026-12-30T09:00:03")
    assert payload["duration_ms"] == 1500
    assert payload["zone_key"] == "links"
    keys = {key.lower() for key in payload}
    assert not keys & FORBIDDEN_KEYS
    text = str(payload).lower()
    for word in ("kleidung", "aussehen", "gesicht", "täter", "dieb", "überführung"):
        assert word not in text


def test_naive_stream_start_is_rejected() -> None:
    with pytest.raises(ValueError):
        to_edge_event(MotionEvent("links", 0.0, 1.0, []), "cam", datetime(2026, 1, 1))
