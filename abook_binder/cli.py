from __future__ import annotations

import argparse
import os
from pathlib import Path
import re
import sys

from . import binder
from . import core
from .ffmpeg_pipeline import EncodeSettings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="abook-binder",
        description="Build a single M4B audiobook from a folder of MP3 files.",
    )
    parser.add_argument("root", type=Path, help="Path to the book folder")
    parser.add_argument("-o", "--output", type=Path, help="Output M4B path")
    parser.add_argument("--cover", type=Path, help="Path to a cover image file")
    parser.add_argument(
        "--gap-seconds",
        type=float,
        default=0,
        help="Silence inserted between chapters (default: 0)",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=max(1, os.cpu_count() or 1),
        help="Number of parallel transcodes (default: CPU count)",
    )
    parser.add_argument(
        "--bitrate",
        default="128k",
        help="AAC audio bitrate (default: 128k)",
    )
    parser.add_argument(
        "--sample-rate",
        type=int,
        default=44100,
        help="Audio sample rate in Hz (default: 44100)",
    )
    parser.add_argument(
        "--channels",
        type=int,
        default=2,
        help="Number of audio channels (default: 2)",
    )
    args = parser.parse_args(argv)

    root = args.root.expanduser().resolve()
    if not root.is_dir():
        print(f"Input directory not found: {root}", file=sys.stderr)
        return 1

    if args.gap_seconds < 0:
        print("gap-seconds must be >= 0", file=sys.stderr)
        return 1

    if not args.bitrate.strip():
        print("bitrate must not be empty", file=sys.stderr)
        return 1

    if args.sample_rate <= 0:
        print("sample-rate must be > 0", file=sys.stderr)
        return 1

    if args.channels <= 0:
        print("channels must be > 0", file=sys.stderr)
        return 1

    cover_path = None
    if args.cover:
        cover_path = args.cover.expanduser().resolve()
        if not cover_path.is_file():
            print(f"Cover file not found: {cover_path}", file=sys.stderr)
            return 1

    default_output = guess_output_path(root)
    output_path = default_output
    if args.output:
        output_path = args.output.expanduser().resolve()
        if output_path.exists() and output_path.is_dir():
            output_path = output_path / default_output.name

    try:
        result = binder.build_audiobook(
            root=root,
            output_path=output_path,
            cover_path=cover_path,
            gap_seconds=args.gap_seconds,
            workers=args.workers,
            settings=EncodeSettings(
                bitrate=args.bitrate,
                sample_rate=args.sample_rate,
                channels=args.channels,
            ),
        )
    except (RuntimeError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1

    for warning in result.warnings:
        print(f"Warning: {warning}", file=sys.stderr)

    print(f"Created {result.output_path} ({result.track_count} tracks)")
    return 0


def guess_output_path(root: Path) -> Path:
    input_files, playlist = core.collect_input_files(root)
    if not input_files:
        return root / f"{root.name}.m4b"

    if playlist:
        tracks = [core.read_track_info(path) for path in input_files]
    else:
        tracks = core.scan_tracks(input_files)

    metadata, _ = core.derive_book_metadata(tracks)
    if metadata.title:
        file_name = sanitize_filename(metadata.title)
    else:
        file_name = root.name
    if not file_name:
        file_name = "audiobook"
    return root / f"{file_name}.m4b"


def sanitize_filename(value: str) -> str:
    cleaned = re.sub(r"[\\\\/:*?\"<>|]", "_", value)
    cleaned = cleaned.strip().strip(".")
    return cleaned


if __name__ == "__main__":
    raise SystemExit(main())
