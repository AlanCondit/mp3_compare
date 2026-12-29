"""Write the archive album analysis as an Excel workbook."""

from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.worksheet.worksheet import Worksheet

DEFAULT_XLSX = Path("documents") / "archive-albums.xlsx"
UNKNOWN_ARTIST = "Unknown Artist"


def write_xlsx(path: Path, report) -> None:
    """Save summary, albums, and tracks. Creates the parent folder if needed."""

    book = Workbook()
    summary = book.active
    summary.title = "Summary"
    _write_summary(summary, report)

    albums = book.create_sheet("Albums")
    _write_albums(albums, report)

    tracks = book.create_sheet("Tracks")
    _write_tracks(tracks, report)

    path.parent.mkdir(parents=True, exist_ok=True)
    book.save(path)


def _write_summary(sheet: Worksheet, report) -> None:
    rows = [
        ("Archive", str(report.root)),
        ("Audio files", report.audio_files),
        ("MP3 files", report.mp3_files),
        ("M4A files", report.m4a_files),
        ("Albums", len(report.albums)),
        ("Albums named YYYY - Album", report.year_named_albums),
        ("Albums with other names", report.other_named_albums),
        ("Album name from tag", report.tagged_albums),
        ("Album name from folder", report.folder_albums),
        ("Other files", report.other_files),
        ("AppleDouble files", report.sidecar_files),
        ("Empty folders", report.empty_folders),
    ]
    sheet.append(["Item", "Value"])
    for item, value in rows:
        sheet.append([item, value])
    sheet.column_dimensions["A"].width = 32
    sheet.column_dimensions["B"].width = 80


def _write_albums(sheet: Worksheet, report) -> None:
    sheet.append(["Album", "Year", "Title", "Tracks", "Artists", "YYYY - Album"])
    for album in report.albums:
        artists = ", ".join(album.artists) if album.artists else UNKNOWN_ARTIST
        sheet.append(
            [
                album.name,
                album.year or "",
                album.title,
                len(album.tracks),
                artists,
                "yes" if album.follows_year_name else "no",
            ]
        )
    for column, width in (("A", 36), ("B", 10), ("C", 32), ("D", 10), ("E", 36), ("F", 16)):
        sheet.column_dimensions[column].width = width


def _write_tracks(sheet: Worksheet, report) -> None:
    sheet.append(
        [
            "Album",
            "Year",
            "Artist",
            "Filename",
            "Album source",
            "Artist source",
            "Folder album",
            "Folder artist",
            "Path",
        ]
    )
    for album in report.albums:
        for track in album.tracks:
            sheet.append(
                [
                    album.name,
                    album.year or "",
                    track.artist,
                    track.filename,
                    track.album_source,
                    track.artist_source,
                    track.folder_album,
                    track.folder_artist,
                    str(track.path),
                ]
            )
    widths = {
        "A": 36,
        "B": 10,
        "C": 28,
        "D": 36,
        "E": 14,
        "F": 14,
        "G": 28,
        "H": 24,
        "I": 80,
    }
    for column, width in widths.items():
        sheet.column_dimensions[column].width = width
