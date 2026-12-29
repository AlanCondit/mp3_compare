"""Analyse the archive MP3 collection and group tracks by album name.

Album and artist names come from tags when those tags are present.
Folder names are the fallback, because not every file is arranged as
Artist / Album / track. The usual album name is ``YYYY - Album Title``.
This tool only reads files. It does not retag or move anything.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from mp3_compare.sheet import DEFAULT_XLSX, write_xlsx
from mp3_compare.tags import artist_and_album

# Artist / Album / track.mp3 is three parts under the archive root.
EXPECTED_AUDIO_DEPTH = 3
SAMPLE_LIMIT = 20
UNKNOWN_ARTIST = "Unknown Artist"
UNKNOWN_ALBUM = "Unknown Album"

# "2004 - Get Up", including en dash and em dash.
_YEAR_ALBUM = re.compile(r"^(\d{4})\s*[-–—]\s+(.+)$")


@dataclass
class TrackInfo:
    path: Path
    filename: str
    artist: str
    album: str
    album_source: str
    artist_source: str
    folder_artist: str
    folder_album: str


@dataclass
class AlbumGroup:
    name: str
    year: str | None
    title: str
    tracks: list[TrackInfo] = field(default_factory=list)

    @property
    def artists(self) -> list[str]:
        names = sorted({track.artist for track in self.tracks}, key=str.casefold)
        return names

    @property
    def follows_year_name(self) -> bool:
        return self.year is not None


@dataclass
class StructureReport:
    root: Path
    top_level_folders: list[str]
    albums: list[AlbumGroup]
    audio_files: int
    mp3_files: int
    m4a_files: int
    other_files: int
    sidecar_files: int
    empty_folders: int
    layout_counts: Counter[str]
    unexpected_audio: list[Path]
    unreadable: list[tuple[Path, str]]
    max_depth: int
    tagged_albums: int
    folder_albums: int
    year_named_albums: int
    other_named_albums: int


def is_audio_filename(name: str) -> bool:
    """True for ``.mp3`` and ``.m4a``, excluding AppleDouble sidecars.

    ``._Song.mp3`` is the resource-fork sidecar macOS writes on some
    disks. It is not an audio file.
    """

    if name.startswith("._"):
        return False
    folded = name.casefold()
    return folded.endswith(".mp3") or folded.endswith(".m4a")


def parse_year_album(name: str) -> tuple[str | None, str]:
    """Split ``YYYY - Album Title`` into year and title.

    Names that do not use that pattern keep the original text and
    have no year.
    """

    match = _YEAR_ALBUM.match(name.strip())
    if not match:
        return None, name.strip()
    return match.group(1), match.group(2).strip()


def analyze_archive(root: Path, *, label: str = "archive") -> StructureReport:
    """Walk ``root``, read album names, and group tracks by album."""

    top_level_folders: list[str] = []
    layout_counts: Counter[str] = Counter()
    unexpected_audio: list[Path] = []
    unreadable: list[tuple[Path, str]] = []
    tracks: list[TrackInfo] = []
    audio_files = 0
    mp3_files = 0
    m4a_files = 0
    other_files = 0
    sidecar_files = 0
    empty_folders = 0
    max_depth = 0
    tagged_albums = 0
    folder_albums = 0

    def onerror(err: OSError) -> None:
        unreadable.append((Path(err.filename or root), err.strerror or str(err)))

    print(f"{label}: reading structure of {root}", file=sys.stderr, flush=True)
    seen_audio = 0

    for dirpath, dirnames, filenames in os.walk(root, onerror=onerror):
        current = Path(dirpath)
        relative = current.relative_to(root)
        depth = 0 if relative == Path(".") else len(relative.parts)
        max_depth = max(max_depth, depth)

        dirnames.sort(key=str.casefold)
        if depth == 0:
            top_level_folders = list(dirnames)

        if not dirnames and not filenames:
            empty_folders += 1

        for name in filenames:
            path = current / name
            if name.startswith("._"):
                sidecar_files += 1
                continue
            if not is_audio_filename(name):
                other_files += 1
                continue

            seen_audio += 1
            audio_files += 1
            if name.casefold().endswith(".mp3"):
                mp3_files += 1
            else:
                m4a_files += 1
            if seen_audio == 1 or seen_audio % 25 == 0:
                print(f"{label}: {seen_audio} — {name}", file=sys.stderr, flush=True)

            parts = path.relative_to(root).parts
            layout = _layout_name(parts)
            layout_counts[layout] += 1
            if layout != "Artist/Album/track":
                unexpected_audio.append(path)

            track = _read_track(path, parts)
            tracks.append(track)
            if track.album_source == "tag":
                tagged_albums += 1
            else:
                folder_albums += 1

    albums = _group_by_album(tracks)
    year_named_albums = sum(1 for album in albums if album.follows_year_name)
    other_named_albums = len(albums) - year_named_albums

    print(
        f"{label}: finished, {audio_files} audio files, {len(albums)} albums",
        file=sys.stderr,
        flush=True,
    )
    unexpected_audio.sort(key=lambda path: str(path).casefold())
    return StructureReport(
        root=root,
        top_level_folders=top_level_folders,
        albums=albums,
        audio_files=audio_files,
        mp3_files=mp3_files,
        m4a_files=m4a_files,
        other_files=other_files,
        sidecar_files=sidecar_files,
        empty_folders=empty_folders,
        layout_counts=layout_counts,
        unexpected_audio=unexpected_audio,
        unreadable=unreadable,
        max_depth=max_depth,
        tagged_albums=tagged_albums,
        folder_albums=folder_albums,
        year_named_albums=year_named_albums,
        other_named_albums=other_named_albums,
    )


def render_structure_report(report: StructureReport) -> str:
    """Turn a structure report into a terminal listing grouped by album."""

    lines = [
        f"Archive structure: {report.root}",
        "",
        f"Top-level folders: {len(report.top_level_folders)}",
        f"Audio files:       {report.audio_files}",
        f"  mp3:             {report.mp3_files}",
        f"  m4a:             {report.m4a_files}",
        f"Other files:       {report.other_files}",
        f"AppleDouble files: {report.sidecar_files}",
        f"Empty folders:     {report.empty_folders}",
        f"Deepest folder:    {report.max_depth} level(s) under the archive root",
        f"Albums:            {len(report.albums)}",
        f"  YYYY - Album:    {report.year_named_albums}",
        f"  other names:     {report.other_named_albums}",
        f"Album name from tag:    {report.tagged_albums} file(s)",
        f"Album name from folder: {report.folder_albums} file(s)",
        "",
        "Layout of audio files:",
    ]

    if report.audio_files == 0:
        lines.append("  (none)")
    else:
        for layout, count in _sorted_layouts(report.layout_counts):
            lines.append(f"  {layout}: {count}")

    lines.extend(["", "Albums:"])
    if not report.albums:
        lines.append("  (none)")
    else:
        for album in report.albums:
            artists = ", ".join(album.artists) if album.artists else UNKNOWN_ARTIST
            year_label = album.year if album.year else "no year"
            lines.append(f"  {album.name}")
            lines.append(f"    year:    {year_label}")
            lines.append(f"    tracks:  {len(album.tracks)}")
            lines.append(f"    artists: {artists}")
            for track in album.tracks:
                lines.append(f"      {track.filename}")

    lines.extend(["", "Audio files outside Artist/Album/track:"])
    if not report.unexpected_audio:
        lines.append("  (none)")
    else:
        shown_paths = report.unexpected_audio[:SAMPLE_LIMIT]
        for path in shown_paths:
            lines.append(f"  {path.relative_to(report.root)}")
        extra = len(report.unexpected_audio) - len(shown_paths)
        if extra > 0:
            lines.append(f"  ... and {extra} more")

    if report.unreadable:
        lines.extend(["", "Folders that could not be read:"])
        for path, reason in report.unreadable[:SAMPLE_LIMIT]:
            lines.append(f"  {path}: {reason}")
        extra = len(report.unreadable) - SAMPLE_LIMIT
        if extra > 0:
            lines.append(f"  ... and {extra} more")

    lines.append("")
    return "\n".join(lines)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="mp3_compare",
        description=(
            "Analyse an archived MP3 library and group tracks by album name. "
            "Reads tags and folder names. Does not change any files."
        ),
    )
    parser.add_argument(
        "archive",
        help="archive library folder (read only)",
    )
    parser.add_argument(
        "--xlsx",
        default=str(DEFAULT_XLSX),
        help="spreadsheet to write (default: documents/archive-albums.xlsx)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stderr.reconfigure(line_buffering=True)
    except (AttributeError, OSError):
        pass

    args = parse_args(argv)
    archive = Path(args.archive).expanduser().absolute()
    print(f"archive: checking folder {archive}", file=sys.stderr, flush=True)
    try:
        exists = archive.exists()
        is_dir = archive.is_dir() if exists else False
    except OSError as exc:
        print(f"error: archive folder could not be read: {exc}", file=sys.stderr)
        return 2
    if not exists:
        print(f"error: archive folder does not exist: {archive}", file=sys.stderr)
        return 2
    if not is_dir:
        print(f"error: archive path is not a folder: {archive}", file=sys.stderr)
        return 2

    report = analyze_archive(archive)
    xlsx_path = Path(args.xlsx).expanduser()
    if not xlsx_path.is_absolute():
        xlsx_path = Path.cwd() / xlsx_path
    try:
        write_xlsx(xlsx_path, report)
    except OSError as exc:
        print(f"error: could not write {xlsx_path}: {exc}", file=sys.stderr)
        return 2
    print(f"archive: wrote {xlsx_path}", file=sys.stderr, flush=True)
    sys.stdout.write(render_structure_report(report))
    return 0


def _read_track(path: Path, parts: tuple[str, ...]) -> TrackInfo:
    folder_artist = parts[0] if len(parts) >= 2 else ""
    folder_album = parts[-2] if len(parts) >= 2 else ""
    tag_artist, tag_album = artist_and_album(path)

    if tag_album:
        album = tag_album
        album_source = "tag"
    elif folder_album:
        album = folder_album
        album_source = "folder"
    else:
        album = UNKNOWN_ALBUM
        album_source = "missing"

    if tag_artist:
        artist = tag_artist
        artist_source = "tag"
    elif folder_artist:
        artist = folder_artist
        artist_source = "folder"
    else:
        artist = UNKNOWN_ARTIST
        artist_source = "missing"

    return TrackInfo(
        path=path,
        filename=path.name,
        artist=artist,
        album=album,
        album_source=album_source,
        artist_source=artist_source,
        folder_artist=folder_artist,
        folder_album=folder_album,
    )


def _group_by_album(tracks: list[TrackInfo]) -> list[AlbumGroup]:
    grouped: dict[str, AlbumGroup] = {}
    for track in tracks:
        key = track.album.casefold()
        album = grouped.get(key)
        if album is None:
            year, title = parse_year_album(track.album)
            album = AlbumGroup(name=track.album, year=year, title=title)
            grouped[key] = album
        album.tracks.append(track)

    albums = list(grouped.values())
    for album in albums:
        album.tracks.sort(key=lambda track: track.filename.casefold())
    albums.sort(key=_album_sort_key)
    return albums


def _album_sort_key(album: AlbumGroup) -> tuple[int, str, str]:
    if album.year:
        return (0, album.year, album.title.casefold())
    return (1, "", album.name.casefold())


def _layout_name(parts: tuple[str, ...]) -> str:
    depth = len(parts)
    if depth == 1:
        return "track in archive root"
    if depth == 2:
        return "Artist/track"
    if depth == EXPECTED_AUDIO_DEPTH:
        return "Artist/Album/track"
    return "deeper than Artist/Album/track"


def _sorted_layouts(counts: Counter[str]) -> list[tuple[str, int]]:
    order = [
        "Artist/Album/track",
        "Artist/track",
        "track in archive root",
        "deeper than Artist/Album/track",
    ]
    rows = [(name, counts[name]) for name in order if counts[name]]
    extras = sorted(
        ((name, count) for name, count in counts.items() if name not in order),
        key=lambda item: item[0].casefold(),
    )
    return rows + extras


if __name__ == "__main__":
    raise SystemExit(main())
