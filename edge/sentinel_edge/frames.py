"""Dekodiert Segmente zu Graustufen-Frames für die Bewegungserkennung (P2)."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from sentinel_edge import ffmpeg


def decode_gray(path: Path, width: int, height: int, fps: int) -> Iterator[bytes]:
    """Liefert Frames als Bytes (width * height, ein Byte je Pixel, Graustufen)."""
    frame_size = width * height
    raw = ffmpeg.capture(
        [
            "-i",
            str(path),
            "-vf",
            f"scale={width}:{height},fps={fps}",
            "-pix_fmt",
            "gray",
            "-f",
            "rawvideo",
            "-",
        ]
    )
    for offset in range(0, len(raw) - frame_size + 1, frame_size):
        yield raw[offset : offset + frame_size]
