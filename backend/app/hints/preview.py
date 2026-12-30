"""Vorschau: MPEG-TS-Clip für den Browser in fragmentiertes MP4 umwandeln.

Die Umwandlung kopiert nur die Datenströme (`-c copy`). Es findet keine Neucodierung statt.
Die Zentrale ruft dafür das FFmpeg-Programm aus SENTINEL_FFMPEG_BIN auf. Clips verlassen den
Prozess nur über den Speicher im Arbeitsspeicher. Es entstehen keine Dateien auf dem Datenträger.
"""

import asyncio


class PreviewError(Exception):
    """Der Clip konnte nicht umgewandelt werden. Die Meldung ist für Menschen bestimmt."""


async def to_preview_mp4(ts_bytes: bytes, ffmpeg_bin: str, timeout: float = 60.0) -> bytes:
    process = await asyncio.create_subprocess_exec(
        ffmpeg_bin,
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "mpegts",
        "-i",
        "pipe:0",
        "-c",
        "copy",
        "-movflags",
        "frag_keyframe+empty_moov+default_base_moof",
        "-f",
        "mp4",
        "pipe:1",
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        stdout, _stderr = await asyncio.wait_for(process.communicate(ts_bytes), timeout)
    except TimeoutError as exc:
        process.kill()
        await process.wait()
        raise PreviewError("Die Vorschau hat zu lange gedauert.") from exc
    if process.returncode != 0 or not stdout:
        raise PreviewError("Die Vorschau konnte für diesen Clip nicht erzeugt werden.")
    return stdout
