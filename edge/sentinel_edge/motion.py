"""Bewegung in Zonen (ADR-0008). Erkennt Veränderung, keine Personen und keine Handlungen.

Eingabe sind Graustufen-Frames mit fester Größe. Eine Zone ist ein Rechteck in Anteilen (0..1).
Ein Treffer heißt: Der Pixelwert weicht vom langsam angepassten Hintergrund ab. Ein Ereignis
beginnt nach `debounce_frames` aufeinanderfolgenden Treffern und endet nach `quiet_frames` ohne
Treffer. Zwischen zwei Ereignissen derselben Zone liegt eine Sperrzeit.

Der Hintergrund wird mit `adaptation_frames` gemittelt. Ein einzelner heller Frame (Flackern)
wird so nur einmal erkannt und nicht als Bewegung gezählt.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Zone:
    key: str
    x: float
    y: float
    w: float
    h: float

    def __post_init__(self) -> None:
        if not self.key or len(self.key) > 40:
            raise ValueError("Zonen-Schlüssel muss 1 bis 40 Zeichen haben")
        for value in (self.x, self.y, self.w, self.h):
            if not 0.0 <= value <= 1.0:
                raise ValueError("Zonenwerte liegen zwischen 0 und 1")
        if self.w <= 0 or self.h <= 0 or self.x + self.w > 1.0001 or self.y + self.h > 1.0001:
            raise ValueError("Zone liegt außerhalb des Bildes")


@dataclass(frozen=True)
class MotionConfig:
    pixel_threshold: int = 25
    min_changed_ratio: float = 0.02
    debounce_frames: int = 3
    quiet_frames: int = 5
    cooldown_seconds: float = 30.0
    daily_cap: int = 50
    window_seconds: float = 86400.0
    adaptation_frames: float = 32.0


@dataclass(frozen=True)
class Box:
    x: float
    y: float
    w: float
    h: float

    def as_dict(self) -> dict[str, float]:
        return {
            "x": round(self.x, 4),
            "y": round(self.y, 4),
            "w": round(self.w, 4),
            "h": round(self.h, 4),
        }


@dataclass
class MotionEvent:
    zone_key: str
    start: float
    end: float
    boxes: list[Box] = field(default_factory=list)


@dataclass
class _ZoneState:
    active_frames: int = 0
    quiet_frames: int = 0
    open_event: MotionEvent | None = None
    last_end: float = float("-inf")
    union: tuple[float, float, float, float] | None = None


class MotionDetector:
    def __init__(
        self, width: int, height: int, zones: list[Zone], config: MotionConfig | None = None
    ) -> None:
        if width <= 0 or height <= 0:
            raise ValueError("Bildgröße muss positiv sein")
        keys = [zone.key for zone in zones]
        if len(keys) != len(set(keys)):
            raise ValueError("Zonen-Schlüssel müssen eindeutig sein")
        self._width = width
        self._height = height
        self._zones = zones
        self._config = config or MotionConfig()
        self._background: list[float] | None = None
        self._states: dict[str, _ZoneState] = {zone.key: _ZoneState() for zone in zones}
        self._starts: list[float] = []

    def _zone_pixels(self, zone: Zone) -> tuple[int, int, int, int]:
        x0 = int(zone.x * self._width)
        y0 = int(zone.y * self._height)
        x1 = min(self._width, max(x0 + 1, int((zone.x + zone.w) * self._width)))
        y1 = min(self._height, max(y0 + 1, int((zone.y + zone.h) * self._height)))
        return x0, y0, x1, y1

    def process(self, frame: bytes, timestamp: float) -> list[MotionEvent]:
        """Verarbeitet einen Frame. Gibt abgeschlossene Ereignisse zurück."""
        expected = self._width * self._height
        if len(frame) != expected:
            raise ValueError("Frame-Größe passt nicht zur Konfiguration")
        if self._background is None:
            self._background = [float(value) for value in frame]
            return []
        background = self._background
        finished: list[MotionEvent] = []
        for zone in self._zones:
            hit, box = self._compare(zone, background, frame)
            state = self._states[zone.key]
            if hit:
                state.quiet_frames = 0
                state.active_frames += 1
                if box is not None:
                    state.union = _merge(state.union, box)
                debounced = state.active_frames >= self._config.debounce_frames
                if state.open_event is None and debounced and self._may_open(zone.key, timestamp):
                    state.open_event = MotionEvent(zone.key, timestamp, timestamp)
                    self._starts.append(timestamp)
                if state.open_event is not None:
                    state.open_event.end = timestamp
            else:
                state.active_frames = 0
                if state.open_event is None:
                    state.union = None
                else:
                    state.quiet_frames += 1
                    if state.quiet_frames >= self._config.quiet_frames:
                        finished.append(self._close(zone.key))
        self._adapt(background, frame)
        return finished

    def _adapt(self, background: list[float], frame: bytes) -> None:
        rate = 1.0 / self._config.adaptation_frames
        for index, value in enumerate(frame):
            background[index] += (value - background[index]) * rate

    def flush(self) -> list[MotionEvent]:
        """Schließt offene Ereignisse am Ende des Materials."""
        return [self._close(zone.key) for zone in self._zones if self._states[zone.key].open_event]

    def _may_open(self, key: str, timestamp: float) -> bool:
        state = self._states[key]
        if timestamp - state.last_end < self._config.cooldown_seconds:
            return False
        recent = [t for t in self._starts if timestamp - t < self._config.window_seconds]
        self._starts = recent
        return len(recent) < self._config.daily_cap

    def _close(self, key: str) -> MotionEvent:
        state = self._states[key]
        event = state.open_event
        if event is None:
            raise RuntimeError("Kein offenes Ereignis")
        if state.union is not None:
            x0, y0, x1, y1 = state.union
            event.boxes = [Box(x0, y0, x1 - x0, y1 - y0)]
        state.open_event = None
        state.last_end = event.end
        state.quiet_frames = 0
        state.active_frames = 0
        state.union = None
        return event

    def _compare(
        self, zone: Zone, background: list[float], current: bytes
    ) -> tuple[bool, tuple[float, float, float, float] | None]:
        x0, y0, x1, y1 = self._zone_pixels(zone)
        threshold = self._config.pixel_threshold
        total = (x1 - x0) * (y1 - y0)
        changed = 0
        min_x, min_y, max_x, max_y = self._width, self._height, -1, -1
        for row in range(y0, y1):
            base = row * self._width
            for col in range(x0, x1):
                diff = current[base + col] - background[base + col]
                if diff > threshold or -diff > threshold:
                    changed += 1
                    if col < min_x:
                        min_x = col
                    if col > max_x:
                        max_x = col
                    if row < min_y:
                        min_y = row
                    if row > max_y:
                        max_y = row
        if total == 0 or changed / total < self._config.min_changed_ratio or changed == 0:
            return False, None
        box = (
            min_x / self._width,
            min_y / self._height,
            (max_x + 1) / self._width,
            (max_y + 1) / self._height,
        )
        return True, box


def _merge(
    current: tuple[float, float, float, float] | None,
    new: tuple[float, float, float, float],
) -> tuple[float, float, float, float]:
    if current is None:
        return new
    return (
        min(current[0], new[0]),
        min(current[1], new[1]),
        max(current[2], new[2]),
        max(current[3], new[3]),
    )
