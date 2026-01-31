from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import tempfile
from typing import Optional, Sequence

from . import core
from .ffmpeg_pipeline import (
    EncodeSettings,
    apply_metadata,
    attach_cover,
    build_concat_list,
    concat_audio,
    create_silence,
    ensure_ffmpeg,
    materialize_cover,
    transcode_tracks,
)


@dataclass(frozen=True)
class BuildResult:
    output_path: Path
    warnings: list[str]
    track_count: int


def build_audiobook(
    root: Path,
    output_path: Path,
    cover_path: Optional[Path],
    gap_seconds: float,
    workers: int,
    settings: Optional[EncodeSettings] = None,
) -> BuildResult:
    ffmpeg_path = ensure_ffmpeg()
    settings = settings or EncodeSettings()

    input_files, playlist = core.collect_input_files(root)
    if not input_files:
        raise ValueError("No MP3 files found in the provided directory.")

    if playlist:
        tracks = [core.read_track_info(path) for path in input_files]
    else:
        tracks = core.scan_tracks(input_files)

    metadata, warnings = core.derive_book_metadata(tracks)

    cover = resolve_cover(tracks, root, cover_path)
    if not cover:
        raise ValueError(
            "No cover image found. Provide --cover PATH or add cover.jpg in the book folder."
        )
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="abook_binder_") as temp_root:
        temp_dir = Path(temp_root)
        transcodes = transcode_tracks(tracks, temp_dir, settings, ffmpeg_path, workers)

        concat_paths: list[Path] = []
        if gap_seconds > 0:
            gap_file = create_silence(gap_seconds, temp_dir, settings, ffmpeg_path)
            for index, track_path in enumerate(transcodes):
                concat_paths.append(track_path)
                if index != len(transcodes) - 1:
                    concat_paths.append(gap_file)
        else:
            concat_paths = transcodes

        list_path = temp_dir / "concat.txt"
        audio_only = temp_dir / "audio_only.m4b"
        build_concat_list(concat_paths, list_path)
        concat_audio(list_path, audio_only, ffmpeg_path)

        ffmetadata_path = build_ffmetadata_file(
            tracks=tracks,
            metadata=metadata,
            gap_seconds=gap_seconds,
            output_dir=temp_dir,
        )

        if cover:
            cover_file = materialize_cover(cover, temp_dir)
            attach_cover(audio_only, cover_file, output_path, ffmpeg_path, ffmetadata_path)
        else:
            apply_metadata(audio_only, ffmetadata_path, output_path, ffmpeg_path)

    return BuildResult(
        output_path=output_path,
        warnings=warnings,
        track_count=len(tracks),
    )


def resolve_cover(
    tracks: Sequence[core.TrackInfo],
    root: Path,
    cover_path: Optional[Path],
) -> Optional[core.CoverImage]:
    if cover_path:
        return core.CoverImage(source="file", data=None, mime=None, path=cover_path)

    embedded = core.extract_embedded_cover([track.path for track in tracks])
    if embedded:
        return embedded

    cover_file = core.find_cover_file(root)
    if cover_file:
        return core.CoverImage(source="file", data=None, mime=None, path=cover_file)

    return None


def build_ffmetadata_file(
    tracks: Sequence[core.TrackInfo],
    metadata: core.BookMetadata,
    gap_seconds: float,
    output_dir: Path,
) -> Path:
    lines = [";FFMETADATA1"]
    if metadata.title:
        lines.append(f"title={escape_ffmetadata_value(metadata.title)}")
    if metadata.author:
        lines.append(f"artist={escape_ffmetadata_value(metadata.author)}")

    gap_ms = int(round(gap_seconds * 1000))
    start_ms = 0
    for index, track in enumerate(tracks, start=1):
        duration_ms = duration_to_ms(track)
        end_ms = start_ms + duration_ms
        chapter_title = track.title or track.path.stem
        lines.append("[CHAPTER]")
        lines.append("TIMEBASE=1/1000")
        lines.append(f"START={start_ms}")
        lines.append(f"END={end_ms}")
        lines.append(f"title={escape_ffmetadata_value(chapter_title)}")
        start_ms = end_ms + gap_ms

    metadata_path = output_dir / "metadata.txt"
    metadata_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return metadata_path


def duration_to_ms(track: core.TrackInfo) -> int:
    if track.duration is None:
        raise ValueError(f"Missing duration for track: {track.path}")
    return int(round(track.duration * 1000))


def escape_ffmetadata_value(value: str) -> str:
    escaped = value.replace("\\", "\\\\")
    escaped = escaped.replace("\n", "\\n")
    escaped = escaped.replace("=", "\\=")
    escaped = escaped.replace(";", "\\;")
    escaped = escaped.replace("#", "\\#")
    return escaped
