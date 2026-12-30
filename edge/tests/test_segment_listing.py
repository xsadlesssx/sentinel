"""Segmentliste: leere Dateien werden nicht gelistet, Reste eines Laufs werden entfernt."""

from pathlib import Path

from sentinel_edge.segmenter import Segmenter


def test_leere_segmente_werden_nicht_gelistet(tmp_path: Path) -> None:
    (tmp_path / "seg_000000.ts").write_bytes(b"x" * 10)
    (tmp_path / "seg_000001.ts").write_bytes(b"")
    (tmp_path / "segments.csv").write_text(
        "seg_000000.ts,0.0,2.0\nseg_000001.ts,2.0,4.0\n", encoding="utf-8"
    )
    segmenter = Segmenter(["-i", "x"], tmp_path, 2, None)
    assert [s.path.name for s in segmenter.segments()] == ["seg_000000.ts"]
