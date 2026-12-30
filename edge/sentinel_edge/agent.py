"""Edge-Agent: Segmente analysieren, Ereignisse mit Clip verschlüsseln, in die Outbox legen.

Ablauf je `tick()`:
1. Neue, vollständige Segmente dekodieren und an den Bewegungsdetektor geben.
2. Abgeschlossene Ereignisse merken, bis das Clip-Fenster (inkl. Nachlauf) im Puffer liegt.
3. Clip schneiden, mit AES-GCM verschlüsseln (ADR-0007), Ereignis in die Outbox legen.
4. Puffer kürzen, soweit kein Clip mehr darauf wartet.
"""

from __future__ import annotations

import logging
import shutil
from dataclasses import dataclass
from datetime import datetime

from sentinel_edge import clip, crypto, frames
from sentinel_edge.config import EdgeConfig
from sentinel_edge.events import to_edge_event
from sentinel_edge.ffmpeg import FfmpegError
from sentinel_edge.motion import MotionDetector, MotionEvent
from sentinel_edge.outbox import Outbox
from sentinel_edge.segmenter import Segment, Segmenter

BUFFER_KEEP_SECONDS = 60.0


@dataclass
class _PendingClip:
    event: MotionEvent
    window_start: float
    window_end: float


_LOG = logging.getLogger(__name__)


class EdgeAgent:
    def __init__(
        self,
        config: EdgeConfig,
        input_args: list[str],
        outbox: Outbox,
        stream_started_at: datetime,
        output_args: list[str] | None = None,
    ) -> None:
        self._config = config
        self._outbox = outbox
        self._stream_started_at = stream_started_at
        self._buffer_dir = config.data_dir / "buffer"
        self._clip_dir = config.data_dir / "clips"
        self._work_dir = config.data_dir / "work"
        self._segmenter = Segmenter(
            input_args,
            self._buffer_dir,
            segment_seconds=config.segment_seconds,
            output_args=output_args,
        )
        self._detector = MotionDetector(config.width, config.height, config.zones, config.motion)
        self._analyzed: set[str] = set()
        self._pending: list[_PendingClip] = []
        self._segments: list[Segment] = []
        self._started = False

    @property
    def segmenter(self) -> Segmenter:
        return self._segmenter

    def start(self) -> None:
        self._segmenter.start()
        self._started = True

    def stop(self) -> None:
        if self._started:
            self._segmenter.stop()
        self._drain_events(final=True)

    def is_running(self) -> bool:
        """Ob der Segmenter läuft. Grundlage für den Heartbeat."""
        return self._started and self._segmenter.is_running()

    def tick(self) -> int:
        """Verarbeitet neue Segmente. Gibt die Zahl neu gespeicherter Ereignisse zurück."""
        if self._started:
            self._segmenter.ensure_running()
        self._segments = self._segmenter.segments()
        for segment in self._segments:
            if segment.path.name in self._analyzed:
                continue
            try:
                self._analyze(segment)
            except FfmpegError:
                _LOG.warning("Segment nicht lesbar, übersprungen: %s", segment.path.name)
            self._analyzed.add(segment.path.name)
        stored = self._drain_events(final=False)
        self._prune()
        return stored

    def _analyze(self, segment: Segment) -> None:
        config = self._config
        for index, frame in enumerate(
            frames.decode_gray(segment.path, config.width, config.height, config.fps)
        ):
            timestamp = segment.start + index / config.fps
            for event in self._detector.process(frame, timestamp):
                self._queue(event)

    def _queue(self, event: MotionEvent) -> None:
        self._pending.append(
            _PendingClip(
                event=event,
                window_start=max(0.0, event.start - self._config.pre_seconds),
                window_end=event.end + self._config.post_seconds,
            )
        )

    def _covered_until(self) -> float:
        return max((s.end for s in self._segments), default=0.0)

    def _drain_events(self, final: bool) -> int:
        if final:
            for event in self._detector.flush():
                self._queue(event)
        covered = self._covered_until()
        stored = 0
        remaining: list[_PendingClip] = []
        for pending in self._pending:
            if not final and covered < pending.window_end:
                remaining.append(pending)
                continue
            self._store(pending)
            stored += 1
        self._pending = remaining
        return stored

    def _store(self, pending: _PendingClip) -> None:
        edge_event = to_edge_event(pending.event, self._config.camera_id, self._stream_started_at)
        self._work_dir.mkdir(parents=True, exist_ok=True)
        self._clip_dir.mkdir(parents=True, exist_ok=True)
        plain = self._work_dir / f"{edge_event.event_id}.ts"
        encrypted = self._clip_dir / f"{edge_event.event_id}.snt"
        selected = clip.select(self._segments, pending.window_start, pending.window_end)
        if selected:
            clip.cut(self._segments, pending.window_start, pending.window_end, plain)
            aad = crypto.associated_data(
                edge_event.event_id,
                edge_event.camera_id,
                edge_event.occurred_at.isoformat(),
            )
            envelope = crypto.encrypt(plain.read_bytes(), self._config.clip_key, aad)
            encrypted.write_bytes(envelope)
            plain.unlink(missing_ok=True)
            self._outbox.enqueue(edge_event.event_id, edge_event.payload(), encrypted)
        else:
            self._outbox.enqueue(edge_event.event_id, edge_event.payload(), None)

    def _prune(self) -> None:
        keep_after = self._covered_until() - BUFFER_KEEP_SECONDS
        if self._pending:
            keep_after = min(keep_after, min(p.window_start for p in self._pending))
        removed = clip.prune(self._segments, keep_after=keep_after)
        # Gelöschte Segmente werden nicht mehr gelistet. Ihre Namen braucht die Menge nicht mehr.
        self._analyzed -= {segment.path.name for segment in removed}

    def clean_work_dir(self) -> None:
        shutil.rmtree(self._work_dir, ignore_errors=True)
