"""Find live songs whose duration matches the archive but whose names differ.

This is the reverse of level 2. Level 2 starts from each archive song.
Level 3 starts from each live song and looks for archive songs with the
same duration, to the millisecond.
"""

from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from pathlib import Path

from openpyxl import Workbook

from mp3_compare.compare_libraries_level1 import DEFAULT_ARCHIVE, DEFAULT_LIVE
from mp3_compare.compare_libraries_level2 import (
    RenameRow,
    _folder_error,
    _same_song_name,
    _write_rows,
    _write_summary,
)
from mp3_compare.names import artists_match, names_match, normalize_name
from mp3_compare.songs import Song, scan_songs

DEFAULT_XLSX = Path("documents") / "compare-libraries-level3.xlsx"


def find_renamed_songs_from_live(
    live_songs: list[Song],
    archive_songs: list[Song],
) -> list[RenameRow]:
    """Pair live songs with archive songs of the same duration and different names."""

    archive_by_duration: dict[str, list[Song]] = defaultdict(list)
    for song in archive_songs:
        archive_by_duration[song.duration_key].append(song)

    rows: list[RenameRow] = []
    for live in live_songs:
        matches = archive_by_duration.get(live.duration_key, [])
        if not matches:
            continue
        if any(_same_song_name(archive, live) for archive in matches):
            continue
        for archive in matches:
            _matched, rule = names_match(live.display_name, archive.display_name)
            prefix_match = rule == "one name starts with the other"
            artist_ok = artists_match(live.artist, archive.artist)
            rows.append(
                RenameRow(
                    investigate=artist_ok and not prefix_match,
                    reason=_reason(live, archive, len(matches), artist_ok, rule),
                    duration=live.duration_key,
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
            row.live_filename.casefold(),
            row.archive_filename.casefold(),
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
    renamed.cell(1, 14).value = "Archive songs with same duration"

    investigate = book.create_sheet("Investigate")
    _write_rows(investigate, [row for row in rows if row.investigate])
    investigate.cell(1, 14).value = "Archive songs with same duration"

    path.parent.mkdir(parents=True, exist_ok=True)
    book.save(path)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="compare_libraries_level3",
        description=(
            "Start from the live library and find songs whose duration matches "
            "the archive but whose names differ."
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
        help="spreadsheet to write (default: documents/compare-libraries-level3.xlsx)",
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

    live_songs, live_bad = scan_songs(live, label="live")
    archive_songs, archive_bad = scan_songs(archive, label="archive")
    rows = find_renamed_songs_from_live(live_songs, archive_songs)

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
        f"Unreadable live/archive: {len(live_bad)}/{len(archive_bad)}.",
        file=sys.stderr,
    )
    sys.stdout.write(render_renames(rows))
    return 0


def render_renames(rows: list[RenameRow]) -> str:
    lines = [
        "Level 3 renamed-song comparison, live to archive",
        "",
        f"Rows: {len(rows)}",
        f"Investigate: {sum(1 for row in rows if row.investigate)}",
        "",
    ]
    for row in rows:
        flag = "TRUE" if row.investigate else "FALSE"
        lines.append(
            f"{flag}  {row.duration}s  {row.live_filename}  ->  {row.archive_filename}  "
            f"{row.reason}"
        )
    lines.append("")
    return "\n".join(lines)


def _reason(
    live: Song,
    archive: Song,
    match_count: int,
    artist_ok: bool,
    rule: str,
) -> str:
    parts = [rule]
    if not artist_ok:
        parts.append("artist also differs")
    if match_count > 1:
        parts.append(f"{match_count} archive songs share this duration")
    parts.append(
        f"{normalize_name(live.display_name)} / {normalize_name(archive.display_name)}"
    )
    return "; ".join(parts)


if __name__ == "__main__":
    raise SystemExit(main())
