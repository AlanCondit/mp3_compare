"""Level 3: live library is the source, archive is the target."""

from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from openpyxl import load_workbook

from mp3_compare.compare_libraries_level2 import find_renamed_songs
from mp3_compare.compare_libraries_level3 import find_renamed_songs_from_live, main
from mp3_compare.songs import scan_songs
from tests.mp3gen import write_tagged_mp3


class ReverseRenameCompareTests(unittest.TestCase):
    def test_same_name_and_duration_is_not_listed(self) -> None:
        with TemporaryDirectory() as tmp:
            archive = Path(tmp) / "archive"
            live = Path(tmp) / "live"
            write_tagged_mp3(
                archive / "Eminem" / "Without Me.mp3",
                artist="Eminem",
                title="Without Me",
                frames=8,
            )
            write_tagged_mp3(
                live / "Eminem" / "Without Me.mp3",
                artist="Eminem",
                title="Without Me",
                frames=8,
            )
            rows = find_renamed_songs_from_live(
                scan_songs(live, label="live")[0],
                scan_songs(archive, label="archive")[0],
            )

        self.assertEqual(rows, [])

    def test_live_rename_is_flagged_from_the_live_side(self) -> None:
        with TemporaryDirectory() as tmp:
            archive = Path(tmp) / "archive"
            live = Path(tmp) / "live"
            write_tagged_mp3(
                archive / "Eminem" / "Without Me.mp3",
                artist="Eminem",
                title="Without Me",
                frames=12,
            )
            write_tagged_mp3(
                live / "Eminem" / "Track 01.mp3",
                artist="Eminem",
                title="Track 01",
                frames=12,
            )
            rows = find_renamed_songs_from_live(
                scan_songs(live, label="live")[0],
                scan_songs(archive, label="archive")[0],
            )

        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0].investigate)
        self.assertEqual(rows[0].live_filename, "Track 01.mp3")
        self.assertEqual(rows[0].archive_filename, "Without Me.mp3")

    def test_shared_duration_can_differ_from_level_2(self) -> None:
        with TemporaryDirectory() as tmp:
            archive = Path(tmp) / "archive"
            live = Path(tmp) / "live"
            write_tagged_mp3(
                archive / "Eminem" / "Without Me.mp3",
                title="Without Me",
                frames=12,
            )
            write_tagged_mp3(
                archive / "Eminem" / "Other Song.mp3",
                title="Other Song",
                frames=12,
            )
            write_tagged_mp3(
                live / "Eminem" / "Without Me.mp3",
                title="Without Me",
                frames=12,
            )
            write_tagged_mp3(
                live / "Eminem" / "Track 01.mp3",
                title="Track 01",
                frames=12,
            )
            archive_songs = scan_songs(archive, label="archive")[0]
            live_songs = scan_songs(live, label="live")[0]
            level2 = find_renamed_songs(archive_songs, live_songs)
            level3 = find_renamed_songs_from_live(live_songs, archive_songs)

        level2_sources = sorted(row.archive_filename for row in level2)
        level3_sources = sorted(row.live_filename for row in level3)
        self.assertEqual(level2_sources, ["Other Song.mp3", "Other Song.mp3"])
        self.assertEqual(level3_sources, ["Track 01.mp3", "Track 01.mp3"])

    def test_writes_xlsx(self) -> None:
        with TemporaryDirectory() as tmp:
            archive = Path(tmp) / "archive"
            live = Path(tmp) / "live"
            write_tagged_mp3(
                archive / "Eminem" / "Without Me.mp3",
                title="Without Me",
                frames=10,
            )
            write_tagged_mp3(
                live / "Eminem" / "Renamed.mp3",
                title="Renamed",
                frames=10,
            )
            xlsx_path = Path(tmp) / "documents" / "compare-libraries-level3.xlsx"
            self.assertEqual(main([str(archive), str(live), "--xlsx", str(xlsx_path)]), 0)
            book = load_workbook(xlsx_path)

        self.assertEqual(book.sheetnames, ["Summary", "Renamed", "Investigate"])
        renamed = list(book["Renamed"].iter_rows(values_only=True))
        self.assertEqual(renamed[0][13], "Archive songs with same duration")
        self.assertEqual(renamed[1][4], "Renamed.mp3")
        self.assertEqual(renamed[1][3], "Without Me.mp3")


if __name__ == "__main__":
    unittest.main()
