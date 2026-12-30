"""Aufruf des FFmpeg-Binaries als Subprozess (CLAUDE.md, Stack).

FFmpeg ist ein externes Laufzeitwerkzeug. Ausgeliefert wird nur ein Build ohne GPL-Komponenten.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path


class FfmpegNotFoundError(RuntimeError):
    """FFmpeg ist nicht installiert oder nicht im PATH."""


class FfmpegError(RuntimeError):
    """FFmpeg ist mit einem Fehler beendet worden."""


def ffmpeg_binary() -> str:
    """Liefert den Pfad zu FFmpeg. Über SENTINEL_FFMPEG_BIN überschreibbar."""
    configured = os.environ.get("SENTINEL_FFMPEG_BIN", "ffmpeg")
    resolved = shutil.which(configured)
    if resolved is None:
        raise FfmpegNotFoundError(f"FFmpeg nicht gefunden: {configured}")
    return resolved


def run(args: list[str], timeout: float = 120.0) -> None:
    """Führt FFmpeg mit Argumenten aus. Bei Fehlern wird stderr ohne Nutzdaten gemeldet."""
    command = [ffmpeg_binary(), "-hide_banner", "-loglevel", "error", "-y", *args]
    result = subprocess.run(
        command,
        capture_output=True,
        timeout=timeout,
        check=False,
    )
    if result.returncode != 0:
        tail = result.stderr.decode("utf-8", "replace").strip().splitlines()[-1:] or ["?"]
        raise FfmpegError(f"FFmpeg endete mit Code {result.returncode}: {tail[0][:200]}")


def popen(args: list[str]) -> subprocess.Popen[bytes]:
    """Startet FFmpeg im Hintergrund. Der Aufrufer beendet den Prozess."""
    command = [ffmpeg_binary(), "-hide_banner", "-loglevel", "error", *args]
    return subprocess.Popen(  # noqa: S603
        command,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )


def probe_duration(path: Path) -> float:
    """Dauer einer Mediendatei in Sekunden über ffprobe."""
    probe = shutil.which("ffprobe")
    if probe is None:
        raise FfmpegNotFoundError("ffprobe nicht gefunden")
    result = subprocess.run(
        [
            probe,
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        capture_output=True,
        timeout=60,
        check=True,
    )
    return float(result.stdout.decode().strip())


def capture(args: list[str], timeout: float = 120.0) -> bytes:
    """Führt FFmpeg aus und gibt die Standardausgabe (z. B. rohe Frames) zurück."""
    command = [ffmpeg_binary(), "-hide_banner", "-loglevel", "error", *args]
    result = subprocess.run(
        command,
        capture_output=True,
        timeout=timeout,
        check=False,
    )
    if result.returncode != 0:
        tail = result.stderr.decode("utf-8", "replace").strip().splitlines()[-1:] or ["?"]
        raise FfmpegError(f"FFmpeg endete mit Code {result.returncode}: {tail[0][:200]}")
    return result.stdout
