"""Copy one archive album into documents so it can be pasted into the live library.

Tracks are found by album name, including albums whose songs sit under
different artist folders. The archive is only read. Files are copied into
``documents/<album name>/``.
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

from mp3_compare.compare_libraries_level1 import DEFAULT_ARCHIVE, normalize_album_title
from mp3_compare.structure import AlbumGroup, analyze_archive

DEFAULT_OUT = Path("documents")
_UNSAFE = re.compile(r'[\\/:*?"<>|]+')


def folder_name(album_name: str) -> str:
    """Return a folder name that macOS and Music can use."""

    cleaned = _UNSAFE.sub(" ", album_name).strip(" .")
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned or "Unknown Album"


def find_albums(albums: list[AlbumGroup], requested: str) -> list[AlbumGroup]:
    """Match an album name, ignoring capital letters and a leading year."""

    wanted = requested.strip()
    exact = [album for album in albums if album.name.casefold() == wanted.casefold()]
    if exact:
        return exact
    key = normalize_album_title(wanted)
    return [album for album in albums if normalize_album_title(album.name) == key]


def copy_album(album: AlbumGroup, destination: Path) -> list[Path]:
    """Copy the album tracks into ``destination`` and return the copied paths."""

    destination.mkdir(parents=True, exist_ok=True)
    copied: list[Path] = []
    used: set[str] = set()
    for track in album.tracks:
        name = _unique_name(track.filename, track.artist, used)
        used.add(name.casefold())
        target = destination / name
        shutil.copy2(track.path, target)
        copied.append(target)
    return copied


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="extract_album",
        description=(
            "Copy one archive album into documents/<album name>/. "
            "The archive is only read."
        ),
    )
    parser.add_argument("album", help="album name to copy, for example: 100 Hits - Acoustic")
    parser.add_argument(
        "--archive",
        default=str(DEFAULT_ARCHIVE),
        help=f"archive library folder (default: {DEFAULT_ARCHIVE})",
    )
    parser.add_argument(
        "--out",
        default=str(DEFAULT_OUT),
        help="folder that will hold the album subfolder (default: documents)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stderr.reconfigure(line_buffering=True)
    except (AttributeError, OSError):
        pass

    args = parse_args(argv)
    archive = Path(args.archive).expanduser().absolute()
    if not archive.is_dir():
        print(f"error: archive folder does not exist: {archive}", file=sys.stderr)
        return 2

    report = analyze_archive(archive, label="archive")
    matches = find_albums(report.albums, args.album)
    if not matches:
        print(f"error: no archive album matches {args.album!r}", file=sys.stderr)
        return 2
    if len(matches) > 1:
        print("error: more than one archive album matches that name:", file=sys.stderr)
        for album in matches:
            print(f"  {album.name}", file=sys.stderr)
        return 2

    album = matches[0]
    out_root = Path(args.out).expanduser()
    if not out_root.is_absolute():
        out_root = Path.cwd() / out_root
    destination = out_root / folder_name(album.name)
    if destination.exists() and any(destination.iterdir()):
        print(
            f"error: {destination} already has files. Delete that folder and run again.",
            file=sys.stderr,
        )
        return 2

    copied = copy_album(album, destination)
    print(f"extract: wrote {len(copied)} files to {destination}", file=sys.stderr)
    for path in copied:
        print(path.name)
    return 0


def _unique_name(filename: str, artist: str, used: set[str]) -> str:
    if filename.casefold() not in used:
        return filename
    stem = Path(filename).stem
    suffix = Path(filename).suffix
    prefix = folder_name(artist) if artist.strip() else "track"
    candidate = f"{prefix} - {stem}{suffix}"
    number = 2
    while candidate.casefold() in used:
        candidate = f"{prefix} - {stem} {number}{suffix}"
        number += 1
    return candidate


if __name__ == "__main__":
    raise SystemExit(main())
