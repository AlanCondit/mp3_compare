"""Find songs with the same duration but different names.

Track-number prefixes, punctuation, and small spelling differences are
ignored. A row is written only when duration matches and the cleaned
song names still differ.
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
from mp3_compare.names import artists_match, names_match, normalize_name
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
    archive_clean_name: str
    live_clean_name: str
    archive_artist: str
    live_artist: str
    archive_album: str
    live_album: str
    archive_path: str
    live_path: str
    same_duration_live_matches: int


def find_renamed_songs(archive_songs: list[Song], live_songs: list[Song]) -> list[RenameRow]:
    """Pair songs with the same duration whose cleaned names still differ."""

    live_by_duration: dict[str, list[Song]] = defaultdict(list)
    for song in live_songs:
        live_by_duration[song.duration_key].append(song)

    rows: list[RenameRow] = []
    for archive in archive_songs:
        matches = live_by_duration.get(archive.duration_key, [])
        if not matches:
            continue
        if any(_same_song_name(archive, live) for live in matches):
            continue
        for live in matches:
            _matched, rule = names_match(archive.display_name, live.display_name)
            prefix_match = rule == "one name starts with the other"
            artist_ok = artists_match(archive.artist, live.artist)
            rows.append(
                RenameRow(
                    investigate=artist_ok and not prefix_match,
                    reason=_reason(archive, live, len(matches), artist_ok, rule),
                    duration=archive.duration_key,
                    archive_filename=archive.filename,
                    live_filename=live.filename,
                    archive_title=archive.title,
                    live_title=live.title,
                    archive_clean_name=normalize_name(archive.display_name),
                    live_clean_name=normalize_name(live.display_name),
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
            0 if row.investigate else 1,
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

    investigate = book.create_sheet("Investigate")
    _write_rows(investigate, [row for row in rows if row.investigate])

    path.parent.mkdir(parents=True, exist_ok=True)
    book.save(path)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="compare_libraries_level2",
        description=(
            "Find songs with the same duration but different names. "
            "Ignores track numbers, punctuation, and small spelling differences."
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

    flagged = sum(1 for row in rows if row.investigate)
    print(f"compare: wrote {xlsx_path}", file=sys.stderr, flush=True)
    print(
        f"Possible renamed songs: {len(rows)}. Investigate: {flagged}. "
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
        f"Investigate: {sum(1 for row in rows if row.investigate)}",
        "",
    ]
    for row in rows:
        flag = "TRUE" if row.investigate else "FALSE"
        lines.append(
            f"{flag}  {row.duration}s  {row.archive_filename}  ->  {row.live_filename}  "
            f"{row.reason}"
        )
    lines.append("")
    return "\n".join(lines)


def _same_song_name(archive: Song, live: Song) -> bool:
    matched, rule = names_match(archive.display_name, live.display_name)
    return matched and rule != "one name starts with the other"


def _reason(
    archive: Song,
    live: Song,
    match_count: int,
    artist_ok: bool,
    rule: str,
) -> str:
    parts = [rule]
    if not artist_ok:
        parts.append("artist also differs")
    if match_count > 1:
        parts.append(f"{match_count} live songs share this duration")
    parts.append(
        f"{normalize_name(archive.display_name)} / {normalize_name(live.display_name)}"
    )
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
    sheet.append(["Investigate FALSE", sum(1 for row in rows if not row.investigate)])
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
            "Archive cleaned name",
            "Live cleaned name",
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
                row.archive_clean_name,
                row.live_clean_name,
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
        "B": 48,
        "C": 12,
        "D": 32,
        "E": 32,
        "F": 28,
        "G": 28,
        "H": 28,
        "I": 28,
        "J": 22,
        "K": 22,
        "L": 28,
        "M": 28,
        "N": 28,
        "O": 70,
        "P": 70,
    }
    for column, width in widths.items():
        sheet.column_dimensions[column].width = width


if __name__ == "__main__":
    raise SystemExit(main())
