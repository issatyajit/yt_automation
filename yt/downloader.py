from __future__ import annotations

from pathlib import Path


class DownloadFailedError(RuntimeError):
    """Raised when yt-dlp cannot download the requested video."""


def download_video(url: str, output_path: Path) -> Path:
    """Download a short-form video from any yt-dlp supported site to MP4."""
    try:
        from yt_dlp import YoutubeDL
        from yt_dlp.utils import DownloadError
    except ImportError as exc:
        raise DownloadFailedError(
            "yt-dlp is not installed. Install project dependencies with Poetry or pip."
        ) from exc

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.unlink(missing_ok=True)

    options = {
        "format": "bv*+ba/best",
        "merge_output_format": "mp4",
        "recodevideo": "mp4",
        "outtmpl": str(output_path.with_suffix(".%(ext)s")),
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "overwrites": True,
    }

    print(f"[download] Downloading video URL: {url}")
    try:
        with YoutubeDL(options) as ydl:
            ydl.download([url])
    except DownloadError as exc:
        raise DownloadFailedError(f"yt-dlp failed to download the video: {exc}") from exc
    except Exception as exc:
        raise DownloadFailedError(f"Unexpected download error: {exc}") from exc

    if not output_path.exists():
        raise DownloadFailedError(f"Download finished, but {output_path} was not created.")

    print(f"[download] Saved source video to {output_path}")
    return output_path


def download_short(url: str, output_path: Path) -> Path:
    """Backward-compatible wrapper for the generic video downloader."""
    return download_video(url, output_path)
