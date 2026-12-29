"""Extract one archive album into a documents subfolder."""

from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from mp3_compare.extract_album import find_albums, folder_name, main
from mp3_compare.structure import analyze_archive
from tests.mp3gen import write_tagged_mp3


class ExtractAlbumTests(unittest.TestCase):
    def test_folder_name_removes_characters_that_cannot_be_used(self) -> None:
        self.assertEqual(folder_name("100 Hits: Acoustic"), "100 Hits Acoustic")

    def test_finds_album_by_name_ignoring_case(self) -> None:
        with TemporaryDirectory() as tmp:
            archive = Path(tmp) / "archive"
            write_tagged_mp3(
                archive / "Artist A" / "100 Hits - Acoustic" / "01.mp3",
                artist="Artist A",
                album="100 Hits - Acoustic",
            )
            matches = find_albums(analyze_archive(archive).albums, "100 hits - acoustic")

        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0].name, "100 Hits - Acoustic")

    def test_copies_various_artist_tracks_into_one_album_folder(self) -> None:
        with TemporaryDirectory() as tmp:
            archive = Path(tmp) / "archive"
            out = Path(tmp) / "documents"
            write_tagged_mp3(
                archive / "Artist A" / "100 Hits - Acoustic" / "01 Song.mp3",
                artist="Artist A",
                album="100 Hits - Acoustic",
            )
            write_tagged_mp3(
                archive / "Artist B" / "100 Hits - Acoustic" / "01 Song.mp3",
                artist="Artist B",
                album="100 Hits - Acoustic",
            )
            write_tagged_mp3(
                archive / "Other" / "Other Album" / "01.mp3",
                artist="Other",
                album="Other Album",
            )

            self.assertEqual(
                main(["100 Hits - Acoustic", "--archive", str(archive), "--out", str(out)]),
                0,
            )
            copied = sorted(path.name for path in (out / "100 Hits - Acoustic").iterdir())
            archive_files = list(archive.rglob("*.mp3"))

        self.assertEqual(len(copied), 2)
        self.assertIn("01 Song.mp3", copied)
        self.assertTrue(any(name.endswith("01 Song.mp3") and name != "01 Song.mp3" for name in copied))
        self.assertEqual(len(archive_files), 3)

    def test_missing_album_returns_error(self) -> None:
        with TemporaryDirectory() as tmp:
            archive = Path(tmp) / "archive"
            write_tagged_mp3(
                archive / "Artist A" / "Album" / "01.mp3",
                artist="Artist A",
                album="Album",
            )
            self.assertEqual(
                main(["Missing Album", "--archive", str(archive), "--out", str(Path(tmp) / "documents")]),
                2,
            )


if __name__ == "__main__":
    unittest.main()
