from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Iterable, Optional, Sequence

from .core import CoverImage, TrackInfo


@dataclass(frozen=True)
class EncodeSettings:
    bitrate: str = "128k"
    sample_rate: int = 44100
    channels: int = 2


def ensure_ffmpeg() -> str:
    ffmpeg_path = shutil.which("ffmpeg")
    if not ffmpeg_path:
        raise RuntimeError("ffmpeg not found in PATH. Install ffmpeg to build m4b.")
    return ffmpeg_path


def run_ffmpeg(args: Sequence[str]) -> None:
    subprocess.run(list(args), check=True)


def transcode_tracks(
    tracks: Sequence[TrackInfo],
    temp_dir: Path,
    settings: EncodeSettings,
    ffmpeg_path: str,
    workers: int,
) -> list[Path]:
    outputs: list[Path] = []
    max_workers = max(1, workers)
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {}
        for index, track in enumerate(tracks, start=1):
            output_path = temp_dir / f"track_{index:04d}.m4a"
            outputs.append(output_path)
            future = executor.submit(
                transcode_track, track.path, output_path, settings, ffmpeg_path
            )
            futures[future] = track.path
        for future in as_completed(futures):
            future.result()
    return outputs


def transcode_track(
    input_path: Path,
    output_path: Path,
    settings: EncodeSettings,
    ffmpeg_path: str,
) -> None:
    cmd = [
        ffmpeg_path,
        "-y",
        "-i",
        str(input_path),
        "-vn",
        "-c:a",
        "aac",
        "-b:a",
        settings.bitrate,
        "-ar",
        str(settings.sample_rate),
        "-ac",
        str(settings.channels),
        str(output_path),
    ]
    run_ffmpeg(cmd)


def create_silence(
    duration_seconds: float,
    temp_dir: Path,
    settings: EncodeSettings,
    ffmpeg_path: str,
) -> Path:
    output_path = temp_dir / "gap.m4a"
    cmd = [
        ffmpeg_path,
        "-y",
        "-f",
        "lavfi",
        "-i",
        f"anullsrc=channel_layout=stereo:sample_rate={settings.sample_rate}",
        "-t",
        str(duration_seconds),
        "-c:a",
        "aac",
        "-b:a",
        settings.bitrate,
        "-ar",
        str(settings.sample_rate),
        "-ac",
        str(settings.channels),
        str(output_path),
    ]
    run_ffmpeg(cmd)
    return output_path


def build_concat_list(paths: Iterable[Path], list_path: Path) -> None:
    lines = [f"file '{escape_concat_path(path)}'" for path in paths]
    list_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def escape_concat_path(path: Path) -> str:
    return path.as_posix().replace("'", "'\\''")


def concat_audio(
    list_path: Path,
    output_path: Path,
    ffmpeg_path: str,
) -> None:
    cmd = [
        ffmpeg_path,
        "-y",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(list_path),
        "-c",
        "copy",
    ]
    cmd.append(str(output_path))
    run_ffmpeg(cmd)


def apply_metadata(
    input_path: Path,
    metadata_path: Path,
    output_path: Path,
    ffmpeg_path: str,
) -> None:
    cmd = [
        ffmpeg_path,
        "-y",
        "-i",
        str(input_path),
        "-i",
        str(metadata_path),
        "-map_metadata",
        "1",
        "-map_chapters",
        "1",
        "-c",
        "copy",
        str(output_path),
    ]
    run_ffmpeg(cmd)


def attach_cover(
    audio_path: Path,
    cover_path: Path,
    output_path: Path,
    ffmpeg_path: str,
    metadata_path: Optional[Path] = None,
) -> None:
    cmd = [
        ffmpeg_path,
        "-y",
        "-i",
        str(audio_path),
        "-i",
        str(cover_path),
    ]
    if metadata_path:
        cmd.extend(["-i", str(metadata_path)])
    cmd.extend(
        [
            "-map",
            "0:a",
            "-map",
            "1:v",
            "-c:a",
            "copy",
            "-c:v",
            "mjpeg",
            "-disposition:v",
            "attached_pic",
        ]
    )
    if metadata_path:
        cmd.extend(["-map_metadata", "2", "-map_chapters", "2"])
    cmd.append(str(output_path))
    run_ffmpeg(cmd)


def materialize_cover(cover: CoverImage, temp_dir: Path) -> Path:
    if cover.path:
        return cover.path
    if not cover.data:
        raise ValueError("Cover image data missing.")
    extension = guess_cover_extension(cover.mime)
    output_path = temp_dir / f"cover{extension}"
    output_path.write_bytes(cover.data)
    return output_path


def guess_cover_extension(mime_type: Optional[str]) -> str:
    if not mime_type:
        return ".jpg"
    lower = mime_type.lower()
    if "png" in lower:
        return ".png"
    if "jpeg" in lower or "jpg" in lower:
        return ".jpg"
    return ".jpg"
