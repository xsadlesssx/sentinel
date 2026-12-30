"""Vorschau-Umwandlung mit echtem FFmpeg. Ohne FFmpeg werden die Tests übersprungen."""

import asyncio
import shutil
import subprocess
from pathlib import Path

import pytest

from app.hints.preview import PreviewError, to_preview_mp4

FFMPEG = shutil.which("ffmpeg")
pytestmark = pytest.mark.skipif(FFMPEG is None, reason="ffmpeg nicht installiert")


def _ts_clip(folder: Path) -> bytes:
    """Erzeugt einen synthetischen MPEG-TS-Clip. Kein Material aus der Wirklichkeit."""
    out = folder / "clip.ts"
    subprocess.run(
        [
            str(FFMPEG),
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


def test_clip_wird_zu_fragmentiertem_mp4(tmp_path: Path) -> None:
    mp4 = asyncio.run(to_preview_mp4(_ts_clip(tmp_path), str(FFMPEG)))
    assert mp4[4:8] == b"ftyp"
    assert b"moof" in mp4


def test_kaputter_clip_ergibt_einen_klaren_fehler() -> None:
    with pytest.raises(PreviewError):
        asyncio.run(to_preview_mp4(b"kein video" * 10, str(FFMPEG)))
