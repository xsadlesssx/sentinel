"""Neustart von FFmpeg nach einem Abbruch. FFmpeg selbst wird hier nicht gestartet."""

from __future__ import annotations

from pathlib import Path

import pytest

from sentinel_edge import ffmpeg
from sentinel_edge.segmenter import Segmenter


class _Clock:
    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now


class _FakeProcess:
    def __init__(self) -> None:
        self.returncode: int | None = None
        self.stderr = None

    def poll(self) -> int | None:
        return self.returncode

    def die(self, code: int = 1) -> None:
        self.returncode = code

    def terminate(self) -> None:
        self.returncode = -15

    def wait(self, timeout: float | None = None) -> int | None:
        return self.returncode

    def kill(self) -> None:
        self.returncode = -9


def _write_run(out_dir: Path, run: int, rows: list[tuple[str, float, float]]) -> None:
    """Schreibt die Liste und die Segmentdateien eines Laufs, wie FFmpeg es täte."""
    lines = []
    for name, start, end in rows:
        (out_dir / name).write_bytes(b"x" * 10)
        lines.append(f"{name},{start},{end}")
    (out_dir / f"segments_r{run:03d}.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")


@pytest.fixture
def fake_ffmpeg(monkeypatch: pytest.MonkeyPatch) -> list[_FakeProcess]:
    starts: list[_FakeProcess] = []

    def fake_popen(args: list[str]) -> _FakeProcess:
        process = _FakeProcess()
        starts.append(process)
        return process

    monkeypatch.setattr(ffmpeg, "popen", fake_popen)
    return starts


def test_neustart_behaelt_die_zeitachse(tmp_path: Path, fake_ffmpeg: list[_FakeProcess]) -> None:
    clock = _Clock()
    segmenter = Segmenter(["-i", "x"], tmp_path, segment_seconds=2, clock=clock)
    segmenter.start()
    _write_run(tmp_path, 0, [("seg_r000_000000.ts", 0.0, 2.0), ("seg_r000_000001.ts", 2.0, 4.0)])

    clock.now = 104.0
    fake_ffmpeg[0].die()
    assert segmenter.ensure_running() is True
    assert len(fake_ffmpeg) == 2
    _write_run(tmp_path, 1, [("seg_r001_000000.ts", 0.0, 2.0)])

    spans = [(s.path.name, s.start, s.end) for s in segmenter.segments()]
    assert spans == [
        ("seg_r000_000000.ts", 0.0, 2.0),
        ("seg_r000_000001.ts", 2.0, 4.0),
        ("seg_r001_000000.ts", 4.0, 6.0),
    ]


def test_wartezeit_verlaengert_sich_bei_schnellen_abbruechen(
    tmp_path: Path, fake_ffmpeg: list[_FakeProcess]
) -> None:
    clock = _Clock()
    segmenter = Segmenter(["-i", "x"], tmp_path, clock=clock)
    segmenter.start()

    clock.now = 101.0
    fake_ffmpeg[0].die()
    assert segmenter.ensure_running() is True  # erster Neustart sofort
    assert len(fake_ffmpeg) == 2

    clock.now = 102.0
    fake_ffmpeg[1].die()
    assert segmenter.ensure_running() is False  # 5 Sekunden Wartezeit
    assert len(fake_ffmpeg) == 2

    clock.now = 106.0
    assert segmenter.ensure_running() is True  # nach 5 Sekunden
    assert len(fake_ffmpeg) == 3

    clock.now = 107.0
    fake_ffmpeg[2].die()
    assert segmenter.ensure_running() is False
    clock.now = 115.9
    assert segmenter.ensure_running() is False  # jetzt 10 Sekunden
    clock.now = 116.0
    assert segmenter.ensure_running() is True
    assert len(fake_ffmpeg) == 4


def test_nach_dem_stoppen_gibt_es_keinen_neustart(
    tmp_path: Path, fake_ffmpeg: list[_FakeProcess]
) -> None:
    clock = _Clock()
    segmenter = Segmenter(["-i", "x"], tmp_path, clock=clock)
    segmenter.start()
    segmenter.stop()
    fake_ffmpeg[0].die()
    clock.now = 200.0
    assert segmenter.ensure_running() is False
    assert len(fake_ffmpeg) == 1


def test_is_running_folgt_dem_prozess(tmp_path: Path, fake_ffmpeg: list[_FakeProcess]) -> None:
    clock = _Clock()
    segmenter = Segmenter(["-i", "x"], tmp_path, clock=clock)
    assert segmenter.is_running() is False  # noch nicht gestartet
    segmenter.start()
    assert segmenter.is_running() is True
    fake_ffmpeg[0].die()
    assert segmenter.is_running() is False  # abgebrochen, Neustart folgt
    segmenter.ensure_running()
    assert segmenter.is_running() is True
    segmenter.stop()
    assert segmenter.is_running() is False
