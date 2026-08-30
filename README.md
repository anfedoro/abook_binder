# abook-binder

CLI tool to build a single M4B audiobook from a folder of MP3 files.

## Requirements
- Python 3.14
- `ffmpeg` available in `PATH`

## Install (uv)
```
uv venv
source .venv/bin/activate
uv pip install -r requirements.txt
```

Editable install:
```
uv pip install -e .
```

Or install as a tool:
```
uv tool install . --editable
```

## Usage
```
abook-binder /path/to/book --gap-seconds 2
```

Options:
- `--output /path/to/book.m4b`: set output file (default uses metadata/title).
- `--cover /path/to/cover.jpg`: provide cover if none is found.
- `--gap-seconds 0`: silence between chapters (default 0).
- `--workers 4`: parallel transcodes (default CPU count).
- `--bitrate 128k`: AAC audio bitrate (default `128k`).
- `--sample-rate 44100`: audio sample rate in Hz (default `44100`).
- `--channels 2`: number of audio channels (default `2`).

The audio codec is AAC. For example, to create a smaller mono audiobook:

```
abook-binder /path/to/book --bitrate 64k --sample-rate 22050 --channels 1
```

## Cover rules
1) Embedded cover in MP3 tags (first found).
2) File named `cover|folder.(jpg|jpeg|png)` in the book folder or subfolders.
3) If none found, use `--cover` (otherwise the build fails).

## Chapter ordering
1) If an `.m3u`/`.m3u8` playlist exists, its order is used.
2) Otherwise, tracks are sorted by `tracknumber` tag, then numeric filename prefix,
   then alphabetical filename.
