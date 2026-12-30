"""Schreibt den Stream in kurze Segmente und führt eine Liste mit Zeiten (Ringpuffer-Basis)."""

from __future__ import annotations

import csv
import subprocess
from dataclasses import dataclass
from pathlib import Path

from sentinel_edge import ffmpeg


@dataclass(frozen=True)
class Segment:
    path: Path
    start: float
    end: float


class Segmenter:
    """Startet FFmpeg, das den Eingang in Segmente schreibt.

    Die Zeiten in der CSV-Liste sind Sekunden seit Beginn des Streams.
    """

    def __init__(
        self,
        input_args: list[str],
        out_dir: Path,
        segment_seconds: int = 2,
        output_args: list[str] | None = None,
    ) -> None:
        self._input_args = input_args
        self._out_dir = out_dir
        self._segment_seconds = segment_seconds
        self._output_args = output_args if output_args is not None else ["-c", "copy"]
        self._list_path = out_dir / "segments.csv"
        self._process: subprocess.Popen[bytes] | None = None

    @property
    def list_path(self) -> Path:
        return self._list_path

    def build_args(self) -> list[str]:
        """Argumente für FFmpeg. Kein Audio, Segmente als MPEG-TS."""
        return [
            *self._input_args,
            *self._output_args,
            "-an",
            "-f",
            "segment",
            "-segment_time",
            str(self._segment_seconds),
            "-segment_format",
            "mpegts",
            "-reset_timestamps",
            "1",
            "-segment_list",
            str(self._list_path),
            "-segment_list_type",
            "csv",
            str(self._out_dir / "seg_%06d.ts"),
        ]

    def start(self) -> None:
        self._out_dir.mkdir(parents=True, exist_ok=True)
        self._clear_stale()
        self._process = ffmpeg.popen(self.build_args())

    def _clear_stale(self) -> None:
        """Entfernt Reste eines früheren Laufs, damit Liste und Dateien zusammenpassen."""
        for old in self._out_dir.glob("seg_*.ts"):
            old.unlink(missing_ok=True)
        self._list_path.unlink(missing_ok=True)

    def wait(self, timeout: float | None = None) -> int:
        """Wartet bis FFmpeg endet (zum Beispiel bei einem endlichen Testeingang)."""
        return self._require_process().wait(timeout=timeout)

    def stop(self) -> None:
        process = self._require_process()
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=10)

    def segments(self) -> list[Segment]:
        """Alle bisher vollständig geschriebenen Segmente, sortiert nach Startzeit."""
        if not self._list_path.exists():
            return []
        result: list[Segment] = []
        with self._list_path.open(newline="", encoding="utf-8") as handle:
            for row in csv.reader(handle):
                if len(row) < 3:
                    continue
                name, start, end = row[0], float(row[1]), float(row[2])
                path = self._out_dir / name
                # Leere Dateien werden gerade noch geschrieben und sind nicht lesbar.
                if path.exists() and path.stat().st_size > 0:
                    result.append(Segment(path=path, start=start, end=end))
        return sorted(result, key=lambda s: s.start)

    def _require_process(self) -> subprocess.Popen[bytes]:
        if self._process is None:
            raise RuntimeError("Segmenter wurde nicht gestartet")
        return self._process
