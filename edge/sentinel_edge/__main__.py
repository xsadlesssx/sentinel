"""Startet den Edge-Agenten: `uv run python -m sentinel_edge [--sekunden N]`.

Konfiguration über SENTINEL_EDGE_* und SENTINEL_CLIP_KEY (siehe docs/demo.md).
Ohne --sekunden läuft der Agent, bis er beendet wird.
"""

from __future__ import annotations

import argparse
import time
from datetime import UTC, datetime

from sentinel_edge import ffmpeg
from sentinel_edge.agent import EdgeAgent
from sentinel_edge.config import ConfigError, EdgeConfig, load_config
from sentinel_edge.heartbeat import HEARTBEAT_SECONDS, Heartbeat
from sentinel_edge.outbox import Outbox
from sentinel_edge.synthetic import MOVING_BLOCK, SYNTHETIC_OUTPUT, SYNTHETIC_URL
from sentinel_edge.uploader import Uploader


def _stream_args(config: EdgeConfig) -> tuple[list[str], list[str] | None]:
    """Eingabe und Ausgabe für den Segmenter. Kamera-Streams werden unverändert kopiert."""
    if config.input_url == SYNTHETIC_URL:
        return ["-re", "-f", "lavfi", "-t", "86400", "-i", MOVING_BLOCK], SYNTHETIC_OUTPUT
    if config.input_url.startswith("rtsp://"):
        return ["-rtsp_transport", "tcp", "-i", config.input_url], None
    return ["-i", config.input_url], None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="sentinel-edge")
    parser.add_argument("--sekunden", type=float, default=0.0, help="0 = ohne Ende")
    args = parser.parse_args(argv)

    try:
        config = load_config()
    except ConfigError as exc:
        print(f"Konfiguration: {exc}")
        return 2
    try:
        ffmpeg.ffmpeg_binary()
    except ffmpeg.FfmpegNotFoundError as exc:
        print(str(exc))
        return 2

    outbox = Outbox(config.data_dir / "outbox.db")
    uploader = Uploader(config.central_url, config.device_token, outbox)
    heartbeat = Heartbeat(config.central_url, config.device_token)
    input_args, output_args = _stream_args(config)
    agent = EdgeAgent(config, input_args, outbox, datetime.now(UTC), output_args=output_args)
    agent.start()
    deadline = time.monotonic() + args.sekunden if args.sekunden > 0 else None
    next_heartbeat = 0.0
    try:
        while deadline is None or time.monotonic() < deadline:
            agent.tick()
            uploader.flush()
            now = time.monotonic()
            if now >= next_heartbeat:
                heartbeat.send("laeuft" if agent.is_running() else "stoerung")
                next_heartbeat = now + HEARTBEAT_SECONDS
            time.sleep(1.0)
    except KeyboardInterrupt:
        pass
    finally:
        agent.stop()
        uploader.flush()
        print(f"Gesendet: {outbox.sent_count()}, wartend: {outbox.pending_count()}")
        uploader.close()
        heartbeat.close()
        outbox.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
