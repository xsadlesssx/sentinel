"""Schneidet Ereignis-Clips aus den Segmenten (verlustfrei, ohne Neukodierung).

Der Schnitt rundet auf Segmentgrenzen. Bei 2-Sekunden-Segmenten liegt die Genauigkeit bei ±2 s.
"""

from __future__ import annotations

from pathlib import Path

from sentinel_edge import ffmpeg
from sentinel_edge.segmenter import Segment


class NoSegmentsError(RuntimeError):
    """Im gewünschten Zeitfenster liegen keine Segmente."""


def select(segments: list[Segment], start: float, end: float) -> list[Segment]:
    """Segmente, die das Zeitfenster [start, end) berühren."""
    if end <= start:
        raise ValueError("Ende muss nach dem Start liegen")
    return [s for s in segments if s.end > start and s.start < end]


def _concat_line(path: Path) -> str:
    # Pfade mit Schrägstrichen und einfachen Anführungszeichen für das concat-Format.
    escaped = path.as_posix().replace("'", "'\\''")
    return f"file '{escaped}'"


def cut(segments: list[Segment], start: float, end: float, out_path: Path) -> Path:
    """Fügt alle Segmente im Fenster zu einer MPEG-TS-Datei zusammen."""
    chosen = select(segments, start, end)
    if not chosen:
        raise NoSegmentsError("Kein Segment im Zeitfenster")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    list_path = out_path.with_suffix(".concat.txt")
    list_path.write_text("\n".join(_concat_line(s.path) for s in chosen) + "\n", encoding="utf-8")
    try:
        ffmpeg.run(
            [
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(list_path),
                "-c",
                "copy",
                "-f",
                "mpegts",
                str(out_path),
            ]
        )
    finally:
        list_path.unlink(missing_ok=True)
    return out_path


def prune(segments: list[Segment], keep_after: float) -> list[Segment]:
    """Löscht Segmente, die vollständig vor `keep_after` liegen. Gibt die gelöschten zurück."""
    removed: list[Segment] = []
    for segment in segments:
        if segment.end < keep_after:
            segment.path.unlink(missing_ok=True)
            removed.append(segment)
    return removed
