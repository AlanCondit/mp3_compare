"""Build tiny tagged MP3s for archive-structure tests."""

from __future__ import annotations

from pathlib import Path

from mutagen.id3 import TALB, TIT2, TPE1
from mutagen.mp3 import MP3

SAMPLE_RATE = 44100
_BITRATE_BYTE = {128: 0x90, 192: 0xB0, 320: 0xE0}


def write_tagged_mp3(
    path: Path,
    *,
    artist: str | None = None,
    album: str | None = None,
    title: str | None = None,
    bitrate_kbps: int = 128,
    frames: int = 8,
) -> Path:
    header = bytes([0xFF, 0xFB, _BITRATE_BYTE[bitrate_kbps], 0x00])
    frame_length = (144 * bitrate_kbps * 1000) // SAMPLE_RATE
    frame = header + (b"\x00" * (frame_length - 4))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(frame * frames)
    if artist is not None or album is not None or title is not None:
        audio = MP3(path)
        if audio.tags is None:
            audio.add_tags()
        if artist is not None:
            audio.tags.add(TPE1(encoding=3, text=artist))
        if album is not None:
            audio.tags.add(TALB(encoding=3, text=album))
        if title is not None:
            audio.tags.add(TIT2(encoding=3, text=title))
        audio.save()
    return path
