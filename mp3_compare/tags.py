"""Read artist and album names from MP3 and M4A tags.

The archive analysis groups files by album name. Tags are preferred
because folder layout is not consistent across the whole collection.
"""

from __future__ import annotations

from pathlib import Path

from mutagen import File, MutagenError


def artist_and_album(path: Path) -> tuple[str, str]:
    """Return ``(artist, album)`` from tags, or empty strings if unread."""

    try:
        audio = File(path, easy=True)
    except (MutagenError, OSError, ValueError):
        return "", ""
    if audio is None:
        return "", ""
    return _first_text(audio, "artist"), _first_text(audio, "album")


def _first_text(audio, key: str) -> str:
    values = audio.get(key) or []
    parts = [str(value).strip() for value in values if str(value).strip()]
    return ", ".join(parts)
