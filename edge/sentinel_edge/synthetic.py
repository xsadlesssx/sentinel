"""Synthetischer Testeingang: ein weißes Quadrat wandert über einen schwarzen Hintergrund.

Dient dem Test ohne echte Kamera. Es entsteht kein Material aus der Realität (CLAUDE.md Regel 6).
"""

SYNTHETIC_URL = "synthetisch"
MOVING_BLOCK = (
    "color=c=black:s=160x90:r=10[bg];color=c=white:s=24x24:r=10[fg];"
    "[bg][fg]overlay=x='mod(t*40\\,160)':y=30:eval=frame"
)
SYNTHETIC_OUTPUT = ["-c:v", "mpeg2video", "-q:v", "5"]
