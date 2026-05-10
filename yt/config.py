from __future__ import annotations

import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent

DOWNLOADS_DIR = BASE_DIR / "downloads"
OUTPUT_DIR = BASE_DIR / "output"

INPUT_VIDEO_PATH = DOWNLOADS_DIR / "input.mp4"
FINAL_VIDEO_PATH = OUTPUT_DIR / "final.mp4"

REACTION_VIDEO_PATH = BASE_DIR / os.getenv("REACTION_VIDEO_PATH", "reaction/girl.mp4")
REACTION_VIDEO_FALLBACK_PATH = BASE_DIR / "reactions/girl.mp4"
REACTION_VIDEO_DIR = BASE_DIR / os.getenv("REACTION_VIDEO_DIR", "reactions")
REACTION_VIDEO_EXTENSIONS = (".mp4", ".mov", ".m4v", ".webm", ".mkv")

MAX_SHORT_DURATION_SECONDS = 60.0
SPLIT_VIDEO_THRESHOLD_SECONDS = 90.0
SPLIT_PART_DURATION_SECONDS = 60.0
SOURCE_MIRROR_INTERVAL_SECONDS = 12.0
SOURCE_MIRROR_DURATION_SECONDS = 2.5
SOURCE_ZOOM_INTERVAL_SECONDS = 13.0
SOURCE_ZOOM_DURATION_SECONDS = 2.5
SOURCE_ZOOM_AMOUNT = 0.08
SOURCE_AUDIO_DISTORTION_FILTER = (
    "volume=1.03,asoftclip=type=tanh:threshold=0.96:oversample=2,"
    "acrusher=bits=14:mix=0.04,alimiter=limit=0.97"
)

FINAL_WIDTH = 1080
FINAL_HEIGHT = 1920
FINAL_ASPECT_RATIO = (9, 16)
MAIN_HEIGHT = 1344
REACTION_HEIGHT = 576

FFMPEG_BIN = os.getenv("FFMPEG_BIN", "ffmpeg")
FFPROBE_BIN = os.getenv("FFPROBE_BIN", "ffprobe")
