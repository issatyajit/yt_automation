from __future__ import annotations

import argparse
import sys
from urllib.parse import urlparse

try:
    from . import config
    from .downloader import DownloadFailedError, download_video
    from .video_utils import (
        VideoProcessingError,
        compose_shorts_videos,
    )
except ImportError:  # Allows `python yt/main.py`.
    import config  # type: ignore
    from downloader import DownloadFailedError, download_video  # type: ignore
    from video_utils import (  # type: ignore
        VideoProcessingError,
        compose_shorts_videos,
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create a stacked short-form reaction video."
    )
    parser.add_argument(
        "url",
        nargs="?",
        help="Video URL to download and process.",
    )
    return parser.parse_args()


def read_url_from_user() -> str:
    return input("Enter a video URL: ").strip()


def validate_url(url: str) -> str:
    if not url:
        raise ValueError("A video URL is required.")

    parsed_url = urlparse(url)
    if parsed_url.scheme not in {"http", "https"} or not parsed_url.netloc:
        raise ValueError("Please provide a valid http or https video URL.")

    return url


def run(url: str) -> None:
    url = validate_url(url)

    print("[start] Short-form reaction video bot")
    source_path = download_video(url, config.INPUT_VIDEO_PATH)

    output_paths = compose_shorts_videos(
        source_video_path=source_path,
        output_path=config.FINAL_VIDEO_PATH,
    )
    print(f"[done] Pipeline completed successfully ({len(output_paths)} file(s))")


def main() -> int:
    args = parse_args()
    url = args.url or read_url_from_user()

    try:
        run(url)
    except (ValueError, FileNotFoundError, DownloadFailedError, VideoProcessingError) as exc:
        print(f"[error] {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\n[error] Interrupted by user", file=sys.stderr)
        return 130

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
