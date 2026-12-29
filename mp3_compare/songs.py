"""Read song name, tags, and duration from a music library.

Duration comes from the MP3 or M4A header. Samples are not decoded.
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

from mutagen import File, MutagenError

from mp3_compare.structure import is_audio_filename
from mp3_compare.tags import first_text


@dataclass(frozen=True)
class Song:
    path: Path
    filename: str
    title: str
    artist: str
    album: str
    duration: float

    @property
    def duration_key(self) -> str:
        """Duration to the millisecond, used as the exact-match key."""

        return f"{self.duration:.3f}"

    @property
    def name_key(self) -> str:
        """Filename and title, casefolded, used to decide if names differ."""

        title = self.title or Path(self.filename).stem
        return f"{Path(self.filename).stem.casefold()}|{title.casefold()}"


def scan_songs(root: Path, *, label: str) -> tuple[list[Song], list[tuple[Path, str]]]:
    songs: list[Song] = []
    unreadable: list[tuple[Path, str]] = []

    def onerror(err: OSError) -> None:
        unreadable.append((Path(err.filename or root), err.strerror or str(err)))

    print(f"{label}: reading songs in {root}", file=sys.stderr, flush=True)
    seen = 0
    for dirpath, _dirnames, filenames in os.walk(root, onerror=onerror):
        for name in filenames:
            if not is_audio_filename(name):
                continue
            seen += 1
            path = Path(dirpath) / name
            if seen == 1 or seen % 25 == 0:
                print(f"{label}: {seen} — {name}", file=sys.stderr, flush=True)
            try:
                songs.append(read_song(path))
            except UnreadableSong as exc:
                unreadable.append((path, str(exc)))

    print(f"{label}: finished, {len(songs)} songs", file=sys.stderr, flush=True)
    return songs, unreadable


class UnreadableSong(Exception):
    """The file looks like audio but duration or tags could not be read."""


def read_song(path: Path) -> Song:
    try:
        audio = File(path, easy=True)
    except (MutagenError, OSError, ValueError) as exc:
        raise UnreadableSong(str(exc)) from exc
    if audio is None or audio.info is None or getattr(audio.info, "length", 0) <= 0:
        raise UnreadableSong("header has no duration")
    title = first_text(audio, "title")
    artist = first_text(audio, "artist")
    album = first_text(audio, "album")
    return Song(
        path=path,
        filename=path.name,
        title=title,
        artist=artist,
        album=album,
        duration=float(audio.info.length),
    )
