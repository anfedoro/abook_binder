from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
from typing import Iterable, Optional, Sequence

import mutagen
from mutagen.id3 import ID3

COVER_FILENAMES = {
    "cover.jpg",
    "cover.jpeg",
    "cover.png",
    "folder.jpg",
    "folder.jpeg",
    "folder.png",
}


@dataclass(frozen=True)
class TrackInfo:
    path: Path
    track_number: Optional[int]
    title: Optional[str]
    album: Optional[str]
    artist: Optional[str]
    album_artist: Optional[str]
    duration: Optional[float]


@dataclass(frozen=True)
class BookMetadata:
    title: Optional[str]
    author: Optional[str]


@dataclass(frozen=True)
class CoverImage:
    source: str  # "embedded" or "file"
    data: Optional[bytes]
    mime: Optional[str]
    path: Optional[Path]


def collect_input_files(root: Path) -> tuple[list[Path], Optional[Path]]:
    playlist = find_m3u_playlist(root)
    if playlist:
        return parse_m3u(playlist, root), playlist
    return sorted(root.rglob("*.mp3")), None


def find_m3u_playlist(root: Path) -> Optional[Path]:
    playlists = sorted(root.glob("*.m3u")) + sorted(root.glob("*.m3u8"))
    return playlists[0] if playlists else None


def parse_m3u(playlist_path: Path, root: Path) -> list[Path]:
    paths: list[Path] = []
    content = playlist_path.read_text(encoding="utf-8", errors="ignore")
    for line in content.splitlines():
        entry = line.strip()
        if not entry or entry.startswith("#"):
            continue
        candidate = Path(entry)
        if not candidate.is_absolute():
            candidate = (root / candidate).resolve()
        if candidate.exists():
            paths.append(candidate)
    return paths


def scan_tracks(paths: Iterable[Path]) -> list[TrackInfo]:
    tracks = [read_track_info(path) for path in paths]
    tracks.sort(key=lambda track: compute_sort_key(track.path, track.track_number))
    return tracks


def read_track_info(path: Path) -> TrackInfo:
    audio = mutagen.File(path, easy=True)
    tags = audio.tags if audio and audio.tags else {}
    duration = None
    if audio and getattr(audio, "info", None):
        duration = getattr(audio.info, "length", None)
    if duration is None:
        full_audio = mutagen.File(path)
        if full_audio and getattr(full_audio, "info", None):
            duration = getattr(full_audio.info, "length", None)

    def first_tag(key: str) -> Optional[str]:
        if not tags:
            return None
        value = tags.get(key)
        if not value:
            return None
        if isinstance(value, (list, tuple)):
            return str(value[0]).strip()
        return str(value).strip()

    track_number = parse_track_number(first_tag("tracknumber"))
    return TrackInfo(
        path=path,
        track_number=track_number,
        title=first_tag("title"),
        album=first_tag("album"),
        artist=first_tag("artist"),
        album_artist=first_tag("albumartist"),
        duration=duration,
    )


def parse_track_number(value: Optional[str]) -> Optional[int]:
    if not value:
        return None
    match = re.search(r"\d+", str(value))
    return int(match.group(0)) if match else None


def parse_numeric_prefix(name: str) -> Optional[int]:
    match = re.match(r"(\d+)", name)
    return int(match.group(1)) if match else None


def compute_sort_key(path: Path, track_number: Optional[int]) -> tuple[int, int, str]:
    numeric_prefix = parse_numeric_prefix(path.stem)
    order_num = track_number if track_number is not None else numeric_prefix
    has_number = order_num is not None
    return (0 if has_number else 1, order_num or 0, path.name.lower())


def derive_book_metadata(tracks: Sequence[TrackInfo]) -> tuple[BookMetadata, list[str]]:
    warnings: list[str] = []

    title_values: list[str] = []
    author_values: list[str] = []
    for track in tracks:
        if track.album:
            title_values.append(track.album)
        elif track.title:
            title_values.append(track.title)
        if track.album_artist:
            author_values.append(track.album_artist)
        elif track.artist:
            author_values.append(track.artist)

    title, title_warning = choose_consistent_value("title", title_values)
    author, author_warning = choose_consistent_value("author", author_values)
    if title_warning:
        warnings.append(title_warning)
    if author_warning:
        warnings.append(author_warning)

    return BookMetadata(title=title, author=author), warnings


def choose_consistent_value(label: str, values: Sequence[str]) -> tuple[Optional[str], Optional[str]]:
    filtered = [value.strip() for value in values if value and value.strip()]
    if not filtered:
        return None, f"Missing {label} tags."
    unique = {value for value in filtered}
    if len(unique) > 1:
        return filtered[0], f"Inconsistent {label} tags; using '{filtered[0]}'."
    return filtered[0], None


def find_cover_file(root: Path) -> Optional[Path]:
    for name in sorted(COVER_FILENAMES):
        candidate = root / name
        if candidate.exists():
            return candidate
    for path in root.rglob("*"):
        if path.is_file() and path.name.lower() in COVER_FILENAMES:
            return path
    return None


def extract_embedded_cover(paths: Sequence[Path]) -> Optional[CoverImage]:
    for path in paths:
        cover = _extract_embedded_cover(path)
        if cover:
            return cover
    return None


def _extract_embedded_cover(path: Path) -> Optional[CoverImage]:
    audio = mutagen.File(path)
    if not audio or not audio.tags:
        return None
    if isinstance(audio.tags, ID3):
        apic_frames = audio.tags.getall("APIC")
        if not apic_frames:
            return None
        frame = apic_frames[0]
        return CoverImage(source="embedded", data=frame.data, mime=frame.mime, path=None)
    return None
