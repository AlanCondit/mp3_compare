"""Find songs with the same duration but different names.

This is meant to catch tracks that another program may have renamed.
A row is written when an archive song and a live song share an exact
duration, to the millisecond, and the filename or title differs.
"""

from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from openpyxl import Workbook
from openpyxl.worksheet.worksheet import Worksheet

from mp3_compare.compare_libraries_level1 import DEFAULT_ARCHIVE, DEFAULT_LIVE
from mp3_compare.songs import Song, scan_songs

DEFAULT_XLSX = Path("documents") / "compare-libraries-level2.xlsx"


@dataclass
class RenameRow:
    investigate: bool
    reason: str
    duration: str
    archive_filename: str
    live_filename: str
    archive_title: str
    live_title: str
    archive_artist: str
    live_artist: str
    archive_album: str
    live_album: str
    archive_path: str
    live_path: str
    same_duration_live_matches: int


def find_renamed_songs(archive_songs: list[Song], live_songs: list[Song]) -> list[RenameRow]:
    """Pair songs with the same duration whose names are different."""

    live_by_duration: dict[str, list[Song]] = defaultdict(list)
    for song in live_songs:
        live_by_duration[song.duration_key].append(song)

    rows: list[RenameRow] = []
    for archive in archive_songs:
        matches = live_by_duration.get(archive.duration_key, [])
        for live in matches:
            if archive.name_key == live.name_key:
                continue
            rows.append(
                RenameRow(
                    investigate=True,
                    reason=_reason(archive, live, len(matches)),
                    duration=archive.duration_key,
                    archive_filename=archive.filename,
                    live_filename=live.filename,
                    archive_title=archive.title,
                    live_title=live.title,
                    archive_artist=archive.artist,
                    live_artist=live.artist,
                    archive_album=archive.album,
                    live_album=live.album,
                    archive_path=str(archive.path),
                    live_path=str(live.path),
                    same_duration_live_matches=len(matches),
                )
            )

    rows.sort(
        key=lambda row: (
            row.duration,
            row.archive_filename.casefold(),
            row.live_filename.casefold(),
        )
    )
    return rows


def write_rename_xlsx(path: Path, rows: list[RenameRow]) -> None:
    book = Workbook()
    summary = book.active
    summary.title = "Summary"
    _write_summary(summary, rows)

    renamed = book.create_sheet("Renamed")
    _write_rows(renamed, rows)

    path.parent.mkdir(parents=True, exist_ok=True)
    book.save(path)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="compare_libraries_level2",
        description=(
            "Find songs with the same duration but different names. "
            "Used to spot tracks that may have been renamed by mistake."
        ),
    )
    parser.add_argument(
        "archive",
        nargs="?",
        default=str(DEFAULT_ARCHIVE),
        help=f"archive library folder (default: {DEFAULT_ARCHIVE})",
    )
    parser.add_argument(
        "live",
        nargs="?",
        default=str(DEFAULT_LIVE),
        help=f"live library folder (default: {DEFAULT_LIVE})",
    )
    parser.add_argument(
        "--xlsx",
        default=str(DEFAULT_XLSX),
        help="spreadsheet to write (default: documents/compare-libraries-level2.xlsx)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stderr.reconfigure(line_buffering=True)
    except (AttributeError, OSError):
        pass

    args = parse_args(argv)
    archive = Path(args.archive).expanduser().absolute()
    live = Path(args.live).expanduser().absolute()

    for label, folder in (("archive", archive), ("live", live)):
        error = _folder_error(label, folder)
        if error:
            print(error, file=sys.stderr)
            return 2
    if archive == live:
        print("error: archive and live folders are the same", file=sys.stderr)
        return 2

    archive_songs, archive_bad = scan_songs(archive, label="archive")
    live_songs, live_bad = scan_songs(live, label="live")
    rows = find_renamed_songs(archive_songs, live_songs)

    xlsx_path = Path(args.xlsx).expanduser()
    if not xlsx_path.is_absolute():
        xlsx_path = Path.cwd() / xlsx_path
    try:
        write_rename_xlsx(xlsx_path, rows)
    except OSError as exc:
        print(f"error: could not write {xlsx_path}: {exc}", file=sys.stderr)
        return 2

    print(f"compare: wrote {xlsx_path}", file=sys.stderr, flush=True)
    print(
        f"Possible renamed songs: {len(rows)}. "
        f"Unreadable archive/live: {len(archive_bad)}/{len(live_bad)}.",
        file=sys.stderr,
    )
    sys.stdout.write(render_renames(rows))
    return 0


def render_renames(rows: list[RenameRow]) -> str:
    lines = [
        "Level 2 renamed-song comparison",
        "",
        f"Rows: {len(rows)}",
        "",
    ]
    for row in rows:
        lines.append(
            f"TRUE  {row.duration}s  {row.archive_filename}  ->  {row.live_filename}  "
            f"{row.reason}"
        )
    lines.append("")
    return "\n".join(lines)


def _reason(archive: Song, live: Song, match_count: int) -> str:
    parts: list[str] = []
    if Path(archive.filename).stem.casefold() != Path(live.filename).stem.casefold():
        parts.append("filename differs")
    archive_title = archive.title or Path(archive.filename).stem
    live_title = live.title or Path(live.filename).stem
    if archive_title.casefold() != live_title.casefold():
        parts.append("title differs")
    if match_count > 1:
        parts.append(f"{match_count} live songs share this duration")
    return "; ".join(parts)


def _folder_error(label: str, folder: Path) -> str | None:
    print(f"compare: checking {label} folder {folder}", file=sys.stderr, flush=True)
    try:
        exists = folder.exists()
        is_dir = folder.is_dir() if exists else False
    except OSError as exc:
        return f"error: {label} folder could not be read: {exc}"
    if not exists:
        return f"error: {label} folder does not exist: {folder}"
    if not is_dir:
        return f"error: {label} path is not a folder: {folder}"
    return None


def _write_summary(sheet: Worksheet, rows: list[RenameRow]) -> None:
    sheet.append(["Item", "Value"])
    sheet.append(["Possible renamed songs", len(rows)])
    sheet.append(["Investigate TRUE", sum(1 for row in rows if row.investigate)])
    sheet.column_dimensions["A"].width = 28
    sheet.column_dimensions["B"].width = 16


def _write_rows(sheet: Worksheet, rows: list[RenameRow]) -> None:
    sheet.append(
        [
            "Investigate",
            "Reason",
            "Duration",
            "Archive filename",
            "Live filename",
            "Archive title",
            "Live title",
            "Archive artist",
            "Live artist",
            "Archive album",
            "Live album",
            "Live songs with same duration",
            "Archive path",
            "Live path",
        ]
    )
    for row in rows:
        sheet.append(
            [
                row.investigate,
                row.reason,
                row.duration,
                row.archive_filename,
                row.live_filename,
                row.archive_title,
                row.live_title,
                row.archive_artist,
                row.live_artist,
                row.archive_album,
                row.live_album,
                row.same_duration_live_matches,
                row.archive_path,
                row.live_path,
            ]
        )
    widths = {
        "A": 14,
        "B": 42,
        "C": 12,
        "D": 32,
        "E": 32,
        "F": 28,
        "G": 28,
        "H": 22,
        "I": 22,
        "J": 28,
        "K": 28,
        "L": 28,
        "M": 70,
        "N": 70,
    }
    for column, width in widths.items():
        sheet.column_dimensions[column].width = width


if __name__ == "__main__":
    raise SystemExit(main())
