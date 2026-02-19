import os
from pathlib import Path

# Root of the mounted data volume
DATA_ROOT = Path(os.getenv("DATA_ROOT", "/data"))

# YouTube Takeout paths (Google Takeout → YouTube and YouTube Music)
YOUTUBE_ROOT = DATA_ROOT / os.getenv("YOUTUBE_SUBDIR", "Takeout/YouTube and YouTube Music")

# Spotify export paths
SPOTIFY_ROOT = DATA_ROOT / os.getenv("SPOTIFY_SUBDIR", "Spotify")
