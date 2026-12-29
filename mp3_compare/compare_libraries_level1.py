"""Compare archive albums with the live library.

The comparison starts from the archive. Live-only albums are not listed.
Albums are matched after stripping a leading ``YYYY -`` prefix.
Slight spelling differences are allowed. Guest credits reduced to
the album owner, such as ``50 Cent Feat. Akon`` becoming ``50 Cent``,
count as the same artist. Each output row has an ``investigate`` flag.
The workbook is written under ``documents``.
"""

from __future__ import annotations

import argparse
import re
import sys
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path

from openpyxl import Workbook
from openpyxl.worksheet.worksheet import Worksheet

from mp3_compare.level1_accepted import album_accepted
from mp3_compare.structure import AlbumGroup, analyze_archive

DEFAULT_ARCHIVE = Path(
    "/Volumes/HD2/Archive/Music 06 2023/Music/Media.localized/Music"
)
DEFAULT_LIVE = Path("/Users/AC/Music/Music/Media.localized/Music")
DEFAULT_XLSX = Path("documents") / "compare-libraries-level1.xlsx"

# Close enough for a missing letter, extra punctuation, or a small typo.
SPELLING_RATIO = 0.86

_NON_ALNUM = re.compile(r"[^a-z0-9]+")
# "50 Cent Feat. Akon", "50 Cent ft. Eminem", "50 Cent featuring Mary J. Blige".
_FEAT_CREDIT = re.compile(
    r"^(?P<owner>.+?)\s+(?:feat\.?|ft\.?|featuring)\s+\S",
    re.IGNORECASE,
)


@dataclass
class AlbumSide:
    name: str
    year: str | None
    title: str
    key: str
    song_count: int
    artists: str
    artist_names: list[str]


@dataclass
class ComparisonRow:
    investigate: bool
    reason: str
    match_type: str
    archive_album: str
    live_album: str
    archive_year: str
    live_year: str
    archive_songs: int | None
    live_songs: int | None
    song_count_difference: int | None
    archive_artists: str
    live_artists: str
    spelling_ratio: float | None
    user_accept: bool = False


def normalize_album_title(name: str) -> str:
    """Return a compare key: no year prefix, no punctuation, casefolded."""

    from mp3_compare.structure import parse_year_album

    _year, title = parse_year_album(name)
    folded = unicodedata.normalize("NFKC", title).casefold()
    folded = folded.replace("&", " and ")
    return _NON_ALNUM.sub(" ", folded).strip()


def _clean_artist(name: str) -> str:
    return " ".join(name.split()).casefold()


def artist_credit_owner(credit: str) -> str:
    """Return the album owner named at the start of a featured-artist credit."""

    text = " ".join(credit.split())
    match = _FEAT_CREDIT.match(text)
    if match:
        return match.group("owner").strip()
    return text


def album_owner(artists: list[str]) -> str | None:
    """Return the one owner shared by every artist credit, if there is one.

    ``50 Cent`` and ``50 Cent Feat. Akon`` share the owner ``50 Cent``.
    A mix of unrelated artists has no single owner.
    """

    cleaned = [artist.strip() for artist in artists if artist.strip()]
    if not cleaned:
        return None
    owners = {_clean_artist(artist_credit_owner(artist)) for artist in cleaned}
    if len(owners) != 1:
        return None
    owner_key = next(iter(owners))
    for artist in cleaned:
        if _clean_artist(artist) == owner_key:
            return artist
    return artist_credit_owner(cleaned[0])


def artists_reduced_to_owner(left: list[str], right: list[str]) -> bool:
    """True when both sides belong to the same owner and the credits differ.

    Reducing guest credits to the album owner, for example from
    ``50 Cent Feat. Akon`` to ``50 Cent``, is treated as the same artist.
    """

    left_owner = album_owner(left)
    right_owner = album_owner(right)
    if not left_owner or not right_owner:
        return False
    if _clean_artist(left_owner) != _clean_artist(right_owner):
        return False
    left_set = {_clean_artist(artist) for artist in left if artist.strip()}
    right_set = {_clean_artist(artist) for artist in right if artist.strip()}
    return left_set != right_set


def artists_equivalent(left: list[str], right: list[str]) -> bool:
    left_set = {_clean_artist(artist) for artist in left if artist.strip()}
    right_set = {_clean_artist(artist) for artist in right if artist.strip()}
    if left_set == right_set:
        return True
    return artists_reduced_to_owner(left, right)


def spelling_ratio(left: str, right: str) -> float:
    if not left and not right:
        return 1.0
    if not left or not right:
        return 0.0
    return SequenceMatcher(None, left, right).ratio()


def album_sides(albums: list[AlbumGroup]) -> list[AlbumSide]:
    sides: list[AlbumSide] = []
    for album in albums:
        sides.append(
            AlbumSide(
                name=album.name,
                year=album.year,
                title=album.title,
                key=normalize_album_title(album.name),
                song_count=len(album.tracks),
                artists=", ".join(album.artists),
                artist_names=list(album.artists),
            )
        )
    return sides


def compare_albums(
    archive_albums: list[AlbumGroup],
    live_albums: list[AlbumGroup],
) -> list[ComparisonRow]:
    """Match each archive album to the live library.

    Albums that exist only in the live library are left out.
    """

    archive_sides = album_sides(archive_albums)
    live_sides = album_sides(live_albums)
    used_live: set[int] = set()
    rows: list[ComparisonRow] = []

    unmatched_archive: list[AlbumSide] = []
    live_by_key: dict[str, list[int]] = {}
    for index, side in enumerate(live_sides):
        live_by_key.setdefault(side.key, []).append(index)

    for archive in archive_sides:
        live_index = _take_exact_match(archive, live_by_key, used_live, live_sides)
        if live_index is None:
            unmatched_archive.append(archive)
            continue
        rows.append(_matched_row(archive, live_sides[live_index], "exact"))

    remaining_live = [
        (index, side) for index, side in enumerate(live_sides) if index not in used_live
    ]
    for archive in unmatched_archive:
        live_index, ratio = _best_spelling_match(archive, remaining_live)
        if live_index is None:
            rows.append(_archive_only_row(archive))
            continue
        used_live.add(live_index)
        remaining_live = [
            (index, side) for index, side in remaining_live if index != live_index
        ]
        live = live_sides[live_index]
        rows.append(_matched_row(archive, live, "spelling", ratio))

    for row in rows:
        _apply_user_accept(row)

    rows.sort(key=_row_sort_key)
    return rows


def write_comparison_xlsx(path: Path, rows: list[ComparisonRow]) -> None:
    book = Workbook()
    summary = book.active
    summary.title = "Summary"
    _write_summary(summary, rows)

    comparison = book.create_sheet("Comparison")
    _write_comparison(comparison, rows)

    investigate = book.create_sheet("Investigate")
    _write_comparison(investigate, [row for row in rows if row.investigate])

    path.parent.mkdir(parents=True, exist_ok=True)
    book.save(path)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="compare_libraries_level1",
        description=(
            "Compare archive albums with the live library by album name and song count. "
            "Live-only albums are not listed. Strips YYYY - from album names and "
            "allows slight spelling differences."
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
        help="spreadsheet to write (default: documents/compare-libraries-level1.xlsx)",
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

    archive_report = analyze_archive(archive, label="archive")
    live_report = analyze_archive(live, label="live")
    rows = compare_albums(archive_report.albums, live_report.albums)

    xlsx_path = Path(args.xlsx).expanduser()
    if not xlsx_path.is_absolute():
        xlsx_path = Path.cwd() / xlsx_path
    try:
        write_comparison_xlsx(xlsx_path, rows)
    except OSError as exc:
        print(f"error: could not write {xlsx_path}: {exc}", file=sys.stderr)
        return 2

    flagged = sum(1 for row in rows if row.investigate)
    print(f"compare: wrote {xlsx_path}", file=sys.stderr, flush=True)
    print(
        f"Albums compared: {len(rows)}. Investigate: {flagged}.",
        file=sys.stderr,
    )
    sys.stdout.write(render_comparison(rows))
    return 0


def render_comparison(rows: list[ComparisonRow]) -> str:
    lines = [
        "Level 1 album comparison",
        "",
        f"Rows: {len(rows)}",
        f"Investigate: {sum(1 for row in rows if row.investigate)}",
        "",
    ]
    for row in rows:
        flag = "TRUE" if row.investigate else "FALSE"
        archive_songs = "" if row.archive_songs is None else str(row.archive_songs)
        live_songs = "" if row.live_songs is None else str(row.live_songs)
        lines.append(
            f"{flag}  {row.archive_album or '-'}  |  {row.live_album or '-'}  "
            f"songs {archive_songs}/{live_songs}  {row.reason}"
        )
    lines.append("")
    return "\n".join(lines)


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


def _take_exact_match(
    archive: AlbumSide,
    live_by_key: dict[str, list[int]],
    used_live: set[int],
    live_sides: list[AlbumSide],
) -> int | None:
    candidates = [
        index for index in live_by_key.get(archive.key, []) if index not in used_live
    ]
    if not candidates:
        return None
    chosen = candidates[0]
    if len(candidates) > 1 and archive.artist_names:
        for index in candidates:
            if artists_equivalent(archive.artist_names, live_sides[index].artist_names):
                chosen = index
                break
    used_live.add(chosen)
    return chosen


def _best_spelling_match(
    archive: AlbumSide,
    remaining_live: list[tuple[int, AlbumSide]],
) -> tuple[int | None, float | None]:
    best_index: int | None = None
    best_ratio = 0.0
    for index, live in remaining_live:
        ratio = spelling_ratio(archive.key, live.key)
        if ratio > best_ratio:
            best_ratio = ratio
            best_index = index
    if best_index is None or best_ratio < SPELLING_RATIO:
        return None, None
    return best_index, best_ratio


def _matched_row(
    archive: AlbumSide,
    live: AlbumSide,
    match_type: str,
    ratio: float | None = None,
) -> ComparisonRow:
    reasons: list[str] = []
    if match_type == "spelling":
        reasons.append("album spelling differs")
    if archive.song_count != live.song_count:
        reasons.append("song counts differ")
    if archive.year and live.year and archive.year != live.year:
        reasons.append("album years differ")
    artist_note = ""
    if artists_reduced_to_owner(archive.artist_names, live.artist_names):
        artist_note = "artists reduced to album owner"
    if reasons:
        reason = "; ".join(reasons)
        if artist_note:
            reason = f"{reason}; {artist_note}"
    elif artist_note:
        reason = f"album and song count match; {artist_note}"
    else:
        reason = "album and song count match"
    return ComparisonRow(
        investigate=bool(reasons),
        reason=reason,
        match_type=match_type,
        archive_album=archive.name,
        live_album=live.name,
        archive_year=archive.year or "",
        live_year=live.year or "",
        archive_songs=archive.song_count,
        live_songs=live.song_count,
        song_count_difference=archive.song_count - live.song_count,
        archive_artists=archive.artists,
        live_artists=live.artists,
        spelling_ratio=1.0 if ratio is None else round(ratio, 3),
    )


def _archive_only_row(archive: AlbumSide) -> ComparisonRow:
    return ComparisonRow(
        investigate=True,
        reason="album is only in the archive",
        match_type="archive only",
        archive_album=archive.name,
        live_album="",
        archive_year=archive.year or "",
        live_year="",
        archive_songs=archive.song_count,
        live_songs=None,
        song_count_difference=None,
        archive_artists=archive.artists,
        live_artists="",
        spelling_ratio=None,
    )


def _apply_user_accept(row: ComparisonRow) -> None:
    """Clear investigate when this album pair was accepted in review."""

    if not album_accepted(row.archive_album, row.live_album):
        return
    row.user_accept = True
    row.investigate = False
    if "user accepted" not in row.reason:
        row.reason = f"{row.reason}; user accepted"


def _row_sort_key(row: ComparisonRow) -> tuple[int, str, str]:
    name = row.archive_album or row.live_album
    return (0 if row.investigate else 1, name.casefold(), row.match_type)


def _write_summary(sheet: Worksheet, rows: list[ComparisonRow]) -> None:
    sheet.append(["Item", "Value"])
    sheet.append(["Rows", len(rows)])
    sheet.append(["Investigate TRUE", sum(1 for row in rows if row.investigate)])
    sheet.append(["Investigate FALSE", sum(1 for row in rows if not row.investigate)])
    sheet.append(["User accepted", sum(1 for row in rows if row.user_accept)])
    sheet.append(["Exact album matches", sum(1 for row in rows if row.match_type == "exact")])
    sheet.append(
        ["Spelling matches", sum(1 for row in rows if row.match_type == "spelling")]
    )
    sheet.append(["Archive only", sum(1 for row in rows if row.match_type == "archive only")])
    sheet.column_dimensions["A"].width = 28
    sheet.column_dimensions["B"].width = 16


def _write_comparison(sheet: Worksheet, rows: list[ComparisonRow]) -> None:
    sheet.append(
        [
            "User Accept",
            "Investigate",
            "Reason",
            "Match type",
            "Archive album",
            "Live album",
            "Archive year",
            "Live year",
            "Archive songs",
            "Live songs",
            "Song count difference",
            "Archive artists",
            "Live artists",
            "Spelling ratio",
        ]
    )
    for row in rows:
        sheet.append(
            [
                True if row.user_accept else "",
                row.investigate,
                row.reason,
                row.match_type,
                row.archive_album,
                row.live_album,
                row.archive_year,
                row.live_year,
                row.archive_songs,
                row.live_songs,
                row.song_count_difference,
                row.archive_artists,
                row.live_artists,
                row.spelling_ratio,
            ]
        )
    widths = {
        "A": 14,
        "B": 14,
        "C": 36,
        "D": 14,
        "E": 36,
        "F": 36,
        "G": 14,
        "H": 12,
        "I": 14,
        "J": 12,
        "K": 22,
        "L": 28,
        "M": 28,
        "N": 16,
    }
    for column, width in widths.items():
        sheet.column_dimensions[column].width = width


if __name__ == "__main__":
    raise SystemExit(main())
