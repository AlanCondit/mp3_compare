"""Level 1 album comparison: year prefix, spelling, song counts, investigate flag."""

from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from openpyxl import load_workbook

from mp3_compare.compare_libraries_level1 import (
    album_owner,
    artists_reduced_to_owner,
    compare_albums,
    main,
    normalize_album_title,
)
from mp3_compare.level1_accepted import ACCEPTED_ALBUMS, album_accepted
from mp3_compare.structure import analyze_archive
from tests.mp3gen import write_tagged_mp3


class NormalizeTests(unittest.TestCase):
    def test_year_prefix_and_punctuation_are_ignored(self) -> None:
        self.assertEqual(
            normalize_album_title("2002 - The Eminem Show"),
            normalize_album_title("The Eminem Show"),
        )
        self.assertEqual(
            normalize_album_title("2004 - Get Up"),
            normalize_album_title("Get-Up"),
        )

    def test_featured_credits_reduce_to_the_album_owner(self) -> None:
        archive_artists = [
            "50 Cent",
            "50 Cent Feat. Akon",
            "50 Cent Feat. Eminem",
            "50 Cent Feat. Justin Timberlake & Timbaland",
            "50 Cent Feat. Mary J. Blige",
            "50 Cent Feat. Robin Thicke",
            "50 Cent Feat. Tony Yayo",
            "50 Cent Feat. Young Buck & Nicole Scherzinger",
        ]
        self.assertEqual(album_owner(archive_artists), "50 Cent")
        self.assertTrue(artists_reduced_to_owner(archive_artists, ["50 Cent"]))
        self.assertFalse(artists_reduced_to_owner(archive_artists, ["Eminem"]))


class CompareAlbumTests(unittest.TestCase):
    def test_matching_album_and_song_count_is_not_flagged(self) -> None:
        with TemporaryDirectory() as tmp:
            archive = Path(tmp) / "archive"
            live = Path(tmp) / "live"
            _album(archive, "Eminem", "2002 - The Eminem Show", ["01.mp3", "02.mp3"])
            _album(live, "Eminem", "The Eminem Show", ["01.mp3", "02.mp3"])

            rows = compare_albums(
                analyze_archive(archive).albums,
                analyze_archive(live, label="live").albums,
            )

        self.assertEqual(len(rows), 1)
        self.assertFalse(rows[0].investigate)
        self.assertEqual(rows[0].match_type, "exact")
        self.assertEqual(rows[0].archive_songs, 2)
        self.assertEqual(rows[0].live_songs, 2)

    def test_guest_artists_reduced_to_album_owner_are_not_flagged(self) -> None:
        with TemporaryDirectory() as tmp:
            archive = Path(tmp) / "archive"
            live = Path(tmp) / "live"
            write_tagged_mp3(
                archive / "50 Cent" / "The Massacre" / "01.mp3",
                artist="50 Cent",
                album="The Massacre",
            )
            write_tagged_mp3(
                archive / "50 Cent" / "The Massacre" / "02.mp3",
                artist="50 Cent Feat. Olivia",
                album="The Massacre",
            )
            write_tagged_mp3(
                live / "50 Cent" / "The Massacre" / "01.mp3",
                artist="50 Cent",
                album="The Massacre",
            )
            write_tagged_mp3(
                live / "50 Cent" / "The Massacre" / "02.mp3",
                artist="50 Cent",
                album="The Massacre",
            )

            rows = compare_albums(
                analyze_archive(archive).albums,
                analyze_archive(live, label="live").albums,
            )

        self.assertEqual(len(rows), 1)
        self.assertFalse(rows[0].investigate)
        self.assertEqual(rows[0].match_type, "exact")
        self.assertIn("artists reduced to album owner", rows[0].reason)
        self.assertIn("50 Cent Feat. Olivia", rows[0].archive_artists)
        self.assertEqual(rows[0].live_artists, "50 Cent")

    def test_same_album_name_prefers_the_reduced_album_owner(self) -> None:
        with TemporaryDirectory() as tmp:
            archive = Path(tmp) / "archive"
            live = Path(tmp) / "live"
            write_tagged_mp3(
                archive / "50 Cent" / "2004 - Greatest Hits" / "01.mp3",
                artist="50 Cent Feat. Eminem",
                album="2004 - Greatest Hits",
            )
            write_tagged_mp3(
                live / "Eminem" / "Greatest Hits" / "01.mp3",
                artist="Eminem",
                album="Greatest Hits",
            )
            write_tagged_mp3(
                live / "50 Cent" / "2004 - Greatest Hits" / "01.mp3",
                artist="50 Cent",
                album="2004 - Greatest Hits",
            )

            rows = compare_albums(
                analyze_archive(archive).albums,
                analyze_archive(live, label="live").albums,
            )

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].match_type, "exact")
        self.assertEqual(rows[0].live_artists, "50 Cent")
        self.assertFalse(rows[0].investigate)

    def test_song_count_difference_sets_investigate(self) -> None:
        with TemporaryDirectory() as tmp:
            archive = Path(tmp) / "archive"
            live = Path(tmp) / "live"
            _album(archive, "Eminem", "2004 - Get Up", ["01.mp3", "02.mp3", "03.mp3"])
            _album(live, "Eminem", "2004 - Get Up", ["01.mp3"])

            rows = compare_albums(
                analyze_archive(archive).albums,
                analyze_archive(live, label="live").albums,
            )

        self.assertTrue(rows[0].investigate)
        self.assertIn("song counts differ", rows[0].reason)
        self.assertEqual(rows[0].song_count_difference, 2)

    def test_slight_spelling_difference_is_matched_and_flagged(self) -> None:
        with TemporaryDirectory() as tmp:
            archive = Path(tmp) / "archive"
            live = Path(tmp) / "live"
            _album(archive, "Radiohead", "OK Computer", ["Airbag.mp3"])
            _album(live, "Radiohead", "OK Computor", ["Airbag.mp3"])

            rows = compare_albums(
                analyze_archive(archive).albums,
                analyze_archive(live, label="live").albums,
            )

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].match_type, "spelling")
        self.assertTrue(rows[0].investigate)
        self.assertIn("album spelling differs", rows[0].reason)

    def test_archive_only_album_is_flagged_and_live_only_album_is_omitted(self) -> None:
        with TemporaryDirectory() as tmp:
            archive = Path(tmp) / "archive"
            live = Path(tmp) / "live"
            _album(archive, "Autechre", "LP5", ["Rae.mp3"])
            _album(live, "Bjork", "Homogenic", ["Joga.mp3"])

            rows = compare_albums(
                analyze_archive(archive).albums,
                analyze_archive(live, label="live").albums,
            )

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].reason, "album is only in the archive")
        self.assertTrue(rows[0].investigate)
        self.assertEqual(rows[0].archive_album, "LP5")
        self.assertEqual(rows[0].live_album, "")

    def test_writes_xlsx_with_investigate_column(self) -> None:
        with TemporaryDirectory() as tmp:
            archive = Path(tmp) / "archive"
            live = Path(tmp) / "live"
            _album(archive, "Eminem", "2002 - The Eminem Show", ["01.mp3"])
            _album(live, "Eminem", "The Eminem Show", ["01.mp3"])
            xlsx_path = Path(tmp) / "documents" / "compare-libraries-level1.xlsx"

            self.assertEqual(
                main([str(archive), str(live), "--xlsx", str(xlsx_path)]),
                0,
            )
            book = load_workbook(xlsx_path)

        self.assertEqual(book.sheetnames, ["Summary", "Comparison", "Investigate"])
        comparison = list(book["Comparison"].iter_rows(values_only=True))
        self.assertEqual(comparison[0][0], "User Accept")
        self.assertEqual(comparison[0][1], "Investigate")
        self.assertIsNone(comparison[1][0])
        self.assertEqual(comparison[1][1], False)
        investigate = list(book["Investigate"].iter_rows(values_only=True))
        self.assertEqual(investigate[0][0], "User Accept")

    def test_accepted_album_pair_is_marked_and_not_investigated(self) -> None:
        with TemporaryDirectory() as tmp:
            archive = Path(tmp) / "archive"
            live = Path(tmp) / "live"
            _album(archive, "Led Zeppelin", "1969 - Led Zeppelin I", ["01.mp3"])
            _album(live, "Led Zeppelin", "1969 - Led Zeppelin", ["01.mp3"])

            rows = compare_albums(
                analyze_archive(archive).albums,
                analyze_archive(live, label="live").albums,
            )

        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0].user_accept)
        self.assertFalse(rows[0].investigate)
        self.assertIn("user accepted", rows[0].reason)

    def test_review_batch_contains_the_accepted_pairs(self) -> None:
        self.assertEqual(len(ACCEPTED_ALBUMS), 38)
        self.assertTrue(album_accepted("#SELFIE - Single", ""))
        self.assertTrue(
            album_accepted(
                "1966 - Parsley, Sage, Rosemary and Thyme [VINYL]",
                "1966 - Parsley, Sage, Rosemary and Thyme",
            )
        )
        self.assertFalse(album_accepted("1969 - Led Zeppelin I", "1969 - Led Zeppelin II"))


def _album(root: Path, artist: str, album: str, songs: list[str]) -> None:
    for song in songs:
        write_tagged_mp3(root / artist / album / song, artist=artist, album=album)


if __name__ == "__main__":
    unittest.main()
