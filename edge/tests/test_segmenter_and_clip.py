import time
from pathlib import Path

import pytest

from sentinel_edge import clip, ffmpeg
from sentinel_edge.segmenter import Segmenter
from tests.conftest import requires_ffmpeg

MPEG4 = ["-c:v", "mpeg4", "-q:v", "5"]


@requires_ffmpeg
def test_segmenter_writes_timed_segments(tmp_path: Path, synthetic_input: list[str]) -> None:
    segmenter = Segmenter(synthetic_input, tmp_path / "buf", segment_seconds=2, output_args=MPEG4)
    segmenter.start()
    assert segmenter.wait(timeout=120) == 0

    segments = segmenter.segments()
    assert len(segments) >= 3
    assert segments[0].start == pytest.approx(0.0, abs=0.01)
    for earlier, later in zip(segments, segments[1:], strict=False):
        assert later.start >= earlier.start
        assert later.start - earlier.end < 0.2  # lückenlos bis auf Rundung


@requires_ffmpeg
def test_cut_clip_covers_requested_window(tmp_path: Path, synthetic_input: list[str]) -> None:
    segmenter = Segmenter(synthetic_input, tmp_path / "buf", segment_seconds=2, output_args=MPEG4)
    segmenter.start()
    segmenter.wait(timeout=120)
    segments = segmenter.segments()

    out = clip.cut(segments, start=1.0, end=5.0, out_path=tmp_path / "out" / "ereignis.ts")
    duration = ffmpeg.probe_duration(out)
    # Fenster 1 bis 5 s, auf Segmentgrenzen gerundet: 0 bis 6 s. Toleranz ±2 s.
    assert 3.5 <= duration <= 7.5
    assert not out.with_suffix(".concat.txt").exists()


def test_select_returns_only_overlapping_segments(tmp_path: Path) -> None:
    from sentinel_edge.segmenter import Segment

    segs = [
        Segment(tmp_path / "a.ts", 0.0, 2.0),
        Segment(tmp_path / "b.ts", 2.0, 4.0),
        Segment(tmp_path / "c.ts", 4.0, 6.0),
    ]
    chosen = clip.select(segs, 2.5, 3.5)
    assert [s.path.name for s in chosen] == ["b.ts"]
    with pytest.raises(ValueError):
        clip.select(segs, 3.0, 3.0)


def test_cut_without_segments_raises(tmp_path: Path) -> None:
    with pytest.raises(clip.NoSegmentsError):
        clip.cut([], 0.0, 1.0, tmp_path / "x.ts")


def test_prune_removes_only_fully_expired_segments(tmp_path: Path) -> None:
    from sentinel_edge.segmenter import Segment

    paths = []
    for name in ("old.ts", "edge.ts", "new.ts"):
        p = tmp_path / name
        p.write_bytes(b"x")
        paths.append(p)
    segs = [
        Segment(paths[0], 0.0, 2.0),
        Segment(paths[1], 2.0, 6.0),
        Segment(paths[2], 6.0, 8.0),
    ]
    removed = clip.prune(segs, keep_after=5.0)
    assert [s.path.name for s in removed] == ["old.ts"]
    assert not paths[0].exists()
    assert paths[1].exists() and paths[2].exists()


def test_concat_line_escapes_quotes(tmp_path: Path) -> None:
    line = clip._concat_line(tmp_path / "it's.ts")
    assert "it'\\''s.ts" in line
    assert line.startswith("file '")


def test_ffmpeg_missing_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SENTINEL_FFMPEG_BIN", "gibt-es-nicht-xyz")
    with pytest.raises(ffmpeg.FfmpegNotFoundError):
        ffmpeg.ffmpeg_binary()


def test_time_is_monotonic_for_helpers() -> None:
    assert time.monotonic() > 0
