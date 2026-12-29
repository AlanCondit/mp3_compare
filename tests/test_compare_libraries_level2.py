"""Level 2: same duration, different names."""

from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from openpyxl import load_workbook

from mp3_compare.compare_libraries_level2 import find_renamed_songs, main
from mp3_compare.songs import scan_songs
from tests.mp3gen import write_tagged_mp3


class RenameCompareTests(unittest.TestCase):
    def test_same_duration_and_same_name_is_not_listed(self) -> None:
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
            rows = find_renamed_songs(
                scan_songs(archive, label="archive")[0],
                scan_songs(live, label="live")[0],
            )

        self.assertEqual(rows, [])

    def test_same_duration_and_different_name_is_flagged(self) -> None:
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
            rows = find_renamed_songs(
                scan_songs(archive, label="archive")[0],
                scan_songs(live, label="live")[0],
            )

        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0].investigate)
        self.assertEqual(rows[0].archive_filename, "Without Me.mp3")
        self.assertEqual(rows[0].live_filename, "Track 01.mp3")
        self.assertIn("names differ", rows[0].reason)

    def test_different_duration_is_not_listed(self) -> None:
        with TemporaryDirectory() as tmp:
            archive = Path(tmp) / "archive"
            live = Path(tmp) / "live"
            write_tagged_mp3(
                archive / "Eminem" / "Without Me.mp3",
                title="Without Me",
                frames=8,
            )
            write_tagged_mp3(
                live / "Eminem" / "Track 01.mp3",
                title="Track 01",
                frames=16,
            )
            rows = find_renamed_songs(
                scan_songs(archive, label="archive")[0],
                scan_songs(live, label="live")[0],
            )

        self.assertEqual(rows, [])

    def test_writes_xlsx_with_investigate_column(self) -> None:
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
            xlsx_path = Path(tmp) / "documents" / "compare-libraries-level2.xlsx"
            self.assertEqual(main([str(archive), str(live), "--xlsx", str(xlsx_path)]), 0)
            book = load_workbook(xlsx_path)

        self.assertEqual(book.sheetnames, ["Summary", "Renamed", "Investigate"])
        renamed = list(book["Renamed"].iter_rows(values_only=True))
        self.assertEqual(renamed[0][0], "Investigate")
        self.assertEqual(renamed[1][0], True)
        self.assertEqual(renamed[1][3], "Without Me.mp3")
        self.assertEqual(renamed[1][4], "Renamed.mp3")

    def test_track_prefix_difference_is_not_a_rename(self) -> None:
        with TemporaryDirectory() as tmp:
            archive = Path(tmp) / "archive"
            live = Path(tmp) / "live"
            write_tagged_mp3(
                archive / "SCI" / "14 Living Alone.mp3",
                artist="The String Cheese Incident",
                title="Living Alone",
                frames=12,
            )
            write_tagged_mp3(
                live / "SCI" / "1-14 Living Alone.mp3",
                artist="The String Cheese Incident",
                title="Living Alone",
                frames=12,
            )
            rows = find_renamed_songs(
                scan_songs(archive, label="archive")[0],
                scan_songs(live, label="live")[0],
            )

        self.assertEqual(rows, [])

    def test_extra_title_words_are_listed_with_investigate_false(self) -> None:
        with TemporaryDirectory() as tmp:
            archive = Path(tmp) / "archive"
            live = Path(tmp) / "live"
            write_tagged_mp3(
                archive / "Avett" / "13 I'll Slip Away (Bonus Track).mp3",
                artist="The Avett Brothers",
                title="I'll Slip Away (Bonus Track)",
                frames=12,
            )
            write_tagged_mp3(
                live / "Avett" / "13 I_ll Slip Away.mp3",
                artist="Avett Brothers",
                title="I'll Slip Away",
                frames=12,
            )
            rows = find_renamed_songs(
                scan_songs(archive, label="archive")[0],
                scan_songs(live, label="live")[0],
            )

        self.assertEqual(len(rows), 1)
        self.assertFalse(rows[0].investigate)
        self.assertIn("one name starts with the other", rows[0].reason)


if __name__ == "__main__":
    unittest.main()
