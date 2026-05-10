from __future__ import annotations

import json
import math
import random
import subprocess
from pathlib import Path

try:
    from . import config
except ImportError:  # Allows `python yt/main.py`.
    import config  # type: ignore


class VideoProcessingError(RuntimeError):
    """Raised when ffprobe or ffmpeg cannot process a video."""


def ensure_required_file(path: Path, label: str) -> None:
    if not path.exists():
        raise FileNotFoundError(f"Missing {label}: {path}")
    if not path.is_file():
        raise FileNotFoundError(f"{label} is not a file: {path}")


def list_reaction_video_paths() -> list[Path]:
    """Return available reaction videos from the configured reactions folder."""
    if not config.REACTION_VIDEO_DIR.exists():
        return []

    return sorted(
        path
        for path in config.REACTION_VIDEO_DIR.iterdir()
        if path.is_file()
        and path.suffix.lower() in config.REACTION_VIDEO_EXTENSIONS
    )


def resolve_reaction_video_path() -> Path:
    """Return a random reaction video path, with local legacy fallbacks."""
    reaction_video_paths = list_reaction_video_paths()
    if reaction_video_paths:
        return random.choice(reaction_video_paths)

    if config.REACTION_VIDEO_PATH.exists():
        return config.REACTION_VIDEO_PATH

    if config.REACTION_VIDEO_FALLBACK_PATH.exists():
        print(
            "[processing] reaction/girl.mp4 was not found; "
            f"using {config.REACTION_VIDEO_FALLBACK_PATH}"
        )
        return config.REACTION_VIDEO_FALLBACK_PATH

    return config.REACTION_VIDEO_PATH


def run_command(command: list[str], step: str) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            command,
            check=True,
            capture_output=True,
            text=True,
        )
    except FileNotFoundError as exc:
        raise VideoProcessingError(
            f"{step} failed because the command was not found: {command[0]}"
        ) from exc
    except subprocess.CalledProcessError as exc:
        error_text = (exc.stderr or exc.stdout or "").strip()
        raise VideoProcessingError(f"{step} failed: {error_text}") from exc


def get_video_duration(path: Path) -> float:
    """Read video duration in seconds with ffprobe."""
    ensure_required_file(path, "video")
    command = [
        config.FFPROBE_BIN,
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "json",
        str(path),
    ]

    result = run_command(command, "ffprobe")
    try:
        metadata = json.loads(result.stdout)
        duration = float(metadata["format"]["duration"])
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise VideoProcessingError(f"Could not read duration for {path}") from exc

    if duration <= 0:
        raise VideoProcessingError(f"Video has invalid duration: {path}")

    return duration


def build_filter_complex(
    source_start: float,
    final_duration: float,
    reaction_start: float,
) -> str:
    aspect_width, aspect_height = config.FINAL_ASPECT_RATIO
    if config.FINAL_WIDTH * aspect_height != config.FINAL_HEIGHT * aspect_width:
        raise VideoProcessingError(
            "Final video dimensions must use a 9:16 aspect ratio: "
            f"{config.FINAL_WIDTH}x{config.FINAL_HEIGHT}"
        )

    mirror_window = (
        f"lt(mod(t\\,{config.SOURCE_MIRROR_INTERVAL_SECONDS:.3f})\\,"
        f"{config.SOURCE_MIRROR_DURATION_SECONDS:.3f})"
    )
    zoom_progress = (
        f"mod(t\\,{config.SOURCE_ZOOM_INTERVAL_SECONDS:.3f})/"
        f"{config.SOURCE_ZOOM_DURATION_SECONDS:.3f}"
    )
    zoom_active = (
        f"lt(mod(t\\,{config.SOURCE_ZOOM_INTERVAL_SECONDS:.3f})\\,"
        f"{config.SOURCE_ZOOM_DURATION_SECONDS:.3f})"
    )
    zoom_factor = (
        f"1+{config.SOURCE_ZOOM_AMOUNT:.3f}*{zoom_active}*"
        f"sin(PI*{zoom_progress})"
    )

    return (
        f"[0:v]trim=start={source_start:.3f}:duration={final_duration:.3f},"
        "setpts=PTS-STARTPTS,"
        f"scale={config.FINAL_WIDTH}:{config.MAIN_HEIGHT}:"
        "force_original_aspect_ratio=increase,"
        f"crop={config.FINAL_WIDTH}:{config.MAIN_HEIGHT},setsar=1,"
        f"hflip=enable='{mirror_window}',"
        f"scale=w='trunc({config.FINAL_WIDTH}*({zoom_factor})/2)*2':"
        f"h='trunc({config.MAIN_HEIGHT}*({zoom_factor})/2)*2':eval=frame,"
        f"crop={config.FINAL_WIDTH}:{config.MAIN_HEIGHT}:"
        f"x='(iw-{config.FINAL_WIDTH})/2':y='(ih-{config.MAIN_HEIGHT})/2'[top];"
        f"[1:v]trim=start={reaction_start:.3f}:duration={final_duration:.3f},"
        "setpts=PTS-STARTPTS,"
        f"scale={config.FINAL_WIDTH}:{config.REACTION_HEIGHT}:"
        "force_original_aspect_ratio=increase,"
        f"crop={config.FINAL_WIDTH}:{config.REACTION_HEIGHT},setsar=1[bottom];"
        "[top][bottom]vstack=inputs=2[stacked];"
        f"[stacked]scale={config.FINAL_WIDTH}:{config.FINAL_HEIGHT}:"
        "force_original_aspect_ratio=decrease,"
        f"pad={config.FINAL_WIDTH}:{config.FINAL_HEIGHT}:"
        "(ow-iw)/2:(oh-ih)/2,"
        f"crop={config.FINAL_WIDTH}:{config.FINAL_HEIGHT},setsar=1[vout]"
    )


def compose_shorts_video(
    source_video_path: Path,
    reaction_video_path: Path,
    output_path: Path,
    source_start: float = 0.0,
    duration: float | None = None,
) -> Path:
    """Create a 1080x1920 stacked Shorts video with source audio only."""
    ensure_required_file(source_video_path, "downloaded video")
    ensure_required_file(reaction_video_path, "reaction video")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path = _next_available_output_path(output_path)

    print("[processing] Reading source and reaction video durations")
    source_duration = get_video_duration(source_video_path)
    reaction_duration = get_video_duration(reaction_video_path)
    remaining_source_duration = max(0.0, source_duration - source_start)
    requested_duration = duration if duration is not None else config.MAX_SHORT_DURATION_SECONDS
    final_duration = min(remaining_source_duration, requested_duration)

    if final_duration <= 0:
        raise VideoProcessingError(
            "Source segment has invalid duration: "
            f"start {source_start:.2f}s in a {source_duration:.2f}s video."
        )

    # The reaction input is looped, so any random timestamp can be used even
    # when the selected reaction clip is shorter than the source segment.
    reaction_start = random.uniform(0.0, max(0.0, reaction_duration - 0.1))

    print(
        "[processing] Composing final video "
        f"({final_duration:.2f}s, source starts at {source_start:.2f}s, "
        f"reaction starts at {reaction_start:.2f}s)"
    )

    filter_complex = build_filter_complex(source_start, final_duration, reaction_start)

    command = [
        config.FFMPEG_BIN,
        "-n",
        "-i",
        str(source_video_path),
        "-stream_loop",
        "-1",
        "-i",
        str(reaction_video_path),
    ]

    command.extend(
        [
            "-filter_complex",
            filter_complex,
            "-map",
            "[vout]",
            "-map",
            "0:a?",
            "-af",
            (
                f"atrim=start={source_start:.3f}:duration={final_duration:.3f},"
                f"asetpts=PTS-STARTPTS,{config.SOURCE_AUDIO_DISTORTION_FILTER}"
            ),
            "-t",
            f"{final_duration:.3f}",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "20",
            "-c:a",
            "aac",
            "-b:a",
            "160k",
            "-movflags",
            "+faststart",
            "-shortest",
            str(output_path),
        ]
    )

    run_command(command, "ffmpeg export")

    if not output_path.exists():
        raise VideoProcessingError(f"ffmpeg finished, but {output_path} was not created.")

    print(f"[export] Final video saved to {output_path}")
    return output_path


def compose_shorts_videos(
    source_video_path: Path,
    output_path: Path,
) -> list[Path]:
    """Create one or more stacked Shorts videos from a downloaded source video."""
    ensure_required_file(source_video_path, "downloaded video")
    source_duration = get_video_duration(source_video_path)

    if source_duration > config.SPLIT_VIDEO_THRESHOLD_SECONDS:
        part_duration = config.SPLIT_PART_DURATION_SECONDS
        part_count = math.ceil(source_duration / part_duration)
        print(
            "[processing] Source is longer than "
            f"{config.SPLIT_VIDEO_THRESHOLD_SECONDS:.0f}s; "
            f"splitting into {part_count} part(s)."
        )
    else:
        part_duration = min(source_duration, config.MAX_SHORT_DURATION_SECONDS)
        part_count = 1

    output_paths: list[Path] = []
    for part_index in range(part_count):
        source_start = part_index * part_duration
        duration = min(part_duration, source_duration - source_start)
        if duration <= 0:
            continue

        reaction_video_path = resolve_reaction_video_path()
        print(f"[processing] Using reaction video: {reaction_video_path}")

        part_output_path = (
            _part_output_path(output_path, part_index + 1)
            if part_count > 1
            else output_path
        )
        output_paths.append(
            compose_shorts_video(
                source_video_path=source_video_path,
                reaction_video_path=reaction_video_path,
                output_path=part_output_path,
                source_start=source_start,
                duration=duration,
            )
        )

    return output_paths


def _part_output_path(output_path: Path, part_number: int) -> Path:
    return output_path.with_name(
        f"{output_path.stem}_part_{part_number:02d}{output_path.suffix}"
    )


def _next_available_output_path(output_path: Path) -> Path:
    """Return output_path or a numbered sibling that does not exist yet."""
    if not output_path.exists():
        return output_path

    counter = 1
    while True:
        candidate = output_path.with_name(
            f"{output_path.stem}_{counter:02d}{output_path.suffix}"
        )
        if not candidate.exists():
            return candidate
        counter += 1
