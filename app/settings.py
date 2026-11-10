"""Application-wide defaults, kept in one place.

Paths are relative to the working directory: the repository root when run with
`uv run fastapi dev app/main.py`, and /app inside the Docker container.
"""

from pathlib import Path

# Starter data from the course package (images and videos for demos and tests).
SAMPLES_DIR = Path("data/samples")

# Default directory for saved results; created at startup.
OUTPUT_DIR = Path("output")

# Default directory for saved parameter files (JSON); created at startup.
CONFIG_DIR = Path("config")

# Default camera: index 0 is the first video device (/dev/video0 on Linux).
CAMERA_INDEX = 0

# Where the SYGNAL / 08 game listens for marker positions (UDP). Both values are
# the ones built into the game; it binds to localhost only, so the game and
# this application must run on the same computer.
GAME_HOST = "127.0.0.1"
GAME_PORT = 5055

# Limits for the size of a computed result, checked before the operation runs.
# 8192 px per side: a common maximum texture/canvas size in browsers and GPUs.
MAX_OUTPUT_SIDE = 8192
# 25 Mpx: about 75 MB for a 3-channel 8-bit image; a few such images (input,
# result, PNG encoding) still fit comfortably in memory.
MAX_OUTPUT_PIXELS = 25_000_000
