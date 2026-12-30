import shutil

import pytest

from sentinel_edge import ffmpeg


def _has_ffmpeg() -> bool:
    try:
        ffmpeg.ffmpeg_binary()
    except ffmpeg.FfmpegNotFoundError:
        return False
    return shutil.which("ffprobe") is not None


requires_ffmpeg = pytest.mark.skipif(not _has_ffmpeg(), reason="FFmpeg/ffprobe nicht installiert")


@pytest.fixture
def synthetic_input() -> list[str]:
    """Synthetischer Testeingang (ADR-0007 und CLAUDE.md Regel 6: keine echten Videos im Repo)."""
    return [
        "-f",
        "lavfi",
        "-t",
        "8",
        "-i",
        "testsrc=size=160x90:rate=10",
    ]
