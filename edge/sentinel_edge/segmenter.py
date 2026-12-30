"""Schreibt den Stream in kurze Segmente und führt eine Liste mit Zeiten (Ringpuffer-Basis).

Bricht FFmpeg ab (zum Beispiel bei einem Kamera-Ausfall), startet der Segmenter es neu. Jeder
Lauf schreibt eigene Dateien und eine eigene Liste. Die Zeiten werden mit dem Startzeitpunkt des
Laufs verschoben, damit alle Segmente auf derselben Zeitachse liegen wie vor dem Abbruch.
"""

from __future__ import annotations

import csv
import logging
import subprocess
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from sentinel_edge import ffmpeg

_LOG = logging.getLogger(__name__)

RESTART_MIN_SECONDS = 5.0
RESTART_MAX_SECONDS = 60.0
# Ein Lauf, der so lange ohne Abbruch lief, setzt die Wartezeit zurück.
STABLE_AFTER_SECONDS = 30.0


@dataclass(frozen=True)
class Segment:
    path: Path
    start: float
    end: float


class Segmenter:
    """Startet FFmpeg, das den Eingang in Segmente schreibt.

    Die Zeiten in der CSV-Liste sind Sekunden seit Beginn des Streams (über alle Läufe hinweg).
    """

    def __init__(
        self,
        input_args: list[str],
        out_dir: Path,
        segment_seconds: int = 2,
        output_args: list[str] | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._input_args = input_args
        self._out_dir = out_dir
        self._segment_seconds = segment_seconds
        self._output_args = output_args if output_args is not None else ["-c", "copy"]
        self._clock = clock
        self._process: subprocess.Popen[bytes] | None = None
        self._run = -1
        self._run_started = 0.0
        self._first_started: float | None = None
        self._offsets: dict[Path, float] = {}
        self._failures = 0
        self._next_attempt = 0.0
        self._stopped = False

    def list_path_for(self, run: int) -> Path:
        return self._out_dir / f"segments_r{run:03d}.csv"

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
            str(self.list_path_for(self._run)),
            "-segment_list_type",
            "csv",
            str(self._out_dir / f"seg_r{self._run:03d}_%06d.ts"),
        ]

    def start(self) -> None:
        """Startet den ersten Lauf. Reste eines früheren Starts werden entfernt."""
        if self._first_started is None:
            self._out_dir.mkdir(parents=True, exist_ok=True)
            self._clear_stale()
            self._first_started = self._clock()
        self._start_run()

    def ensure_running(self) -> bool:
        """Startet FFmpeg neu, wenn es beendet wurde. Gibt zurück, ob es jetzt läuft."""
        if self._stopped or self._first_started is None or self._process is None:
            return False
        now = self._clock()
        if self._process.poll() is None:
            if self._failures and now - self._run_started >= STABLE_AFTER_SECONDS:
                self._failures = 0
            return True
        if now < self._next_attempt:
            return False
        # Weder Ausgabetext noch Eingabe-URL protokollieren: die URL kann Zugangsdaten tragen.
        _LOG.warning("FFmpeg beendet (Code %s), Neustart.", self._process.returncode)
        self._failures += 1
        delay = min(RESTART_MAX_SECONDS, RESTART_MIN_SECONDS * 2 ** (self._failures - 1))
        self._next_attempt = now + delay
        self._start_run()
        return True

    def _start_run(self) -> None:
        if self._process is not None:
            self._release(self._process)
        now = self._clock()
        self._run += 1
        base = self._first_started if self._first_started is not None else now
        self._offsets[self.list_path_for(self._run)] = now - base
        self._run_started = now
        self._process = ffmpeg.popen(self.build_args())

    def _clear_stale(self) -> None:
        """Entfernt Reste eines früheren Laufs, damit Liste und Dateien zusammenpassen."""
        for old in self._out_dir.glob("seg_*.ts"):
            old.unlink(missing_ok=True)
        for old_list in self._out_dir.glob("segments*.csv"):
            old_list.unlink(missing_ok=True)

    def wait(self, timeout: float | None = None) -> int:
        """Wartet bis FFmpeg endet (zum Beispiel bei einem endlichen Testeingang)."""
        return self._require_process().wait(timeout=timeout)

    def stop(self) -> None:
        self._stopped = True
        process = self._require_process()
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=10)
        self._release(process)

    def is_running(self) -> bool:
        """Ob FFmpeg gerade läuft. Nach einem Abbruch ist es False, bis der Neustart greift."""
        if self._stopped or self._process is None:
            return False
        return self._process.poll() is None

    def segments(self) -> list[Segment]:
        """Alle bisher vollständig geschriebenen Segmente, sortiert nach Startzeit."""
        result: list[Segment] = []
        for list_path in sorted(self._out_dir.glob("segments*.csv")):
            offset = self._offsets.get(list_path, 0.0)
            with list_path.open(newline="", encoding="utf-8") as handle:
                for row in csv.reader(handle):
                    if len(row) < 3:
                        continue
                    name = row[0]
                    start = float(row[1]) + offset
                    end = float(row[2]) + offset
                    path = self._out_dir / name
                    # Leere Dateien werden gerade noch geschrieben und sind nicht lesbar.
                    if path.exists() and path.stat().st_size > 0:
                        result.append(Segment(path=path, start=start, end=end))
        return sorted(result, key=lambda s: s.start)

    @staticmethod
    def _release(process: subprocess.Popen[bytes]) -> None:
        if process.stderr is not None:
            process.stderr.close()

    def _require_process(self) -> subprocess.Popen[bytes]:
        if self._process is None:
            raise RuntimeError("Segmenter wurde nicht gestartet")
        return self._process
