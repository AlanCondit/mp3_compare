"""Archive layout, album grouping, and YYYY - Album names."""

from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from openpyxl import load_workbook

from mp3_compare.structure import (
    analyze_archive,
    is_audio_filename,
    main,
    parse_year_album,
    render_structure_report,
)
from tests.mp3gen import write_tagged_mp3


class FilenameTests(unittest.TestCase):
    def test_mp3_and_m4a_are_audio_and_sidecars_are_skipped(self) -> None:
        self.assertTrue(is_audio_filename("Song.mp3"))
        self.assertTrue(is_audio_filename("Song.MP3"))
        self.assertTrue(is_audio_filename("Song.m4a"))
        self.assertFalse(is_audio_filename("cover.jpg"))
        self.assertFalse(is_audio_filename("._Song.mp3"))


class YearAlbumTests(unittest.TestCase):
    def test_year_dash_album_is_split(self) -> None:
        self.assertEqual(parse_year_album("2004 - Get Up"), ("2004", "Get Up"))
        self.assertEqual(parse_year_album("2002 – The Eminem Show"), ("2002", "The Eminem Show"))
        self.assertEqual(parse_year_album("Get Up"), (None, "Get Up"))


class AnalyzeArchiveTests(unittest.TestCase):
    def test_artist_album_track_layout_is_counted(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_tagged_mp3(
                root / "Autechre" / "LP5" / "Acroyear2.mp3",
                artist="Autechre",
                album="LP5",
            )
            write_tagged_mp3(
                root / "Autechre" / "LP5" / "Rae.mp3",
                artist="Autechre",
                album="LP5",
            )
            write_tagged_mp3(
                root / "Radiohead" / "OK Computer" / "Airbag.mp3",
                artist="Radiohead",
                album="OK Computer",
            )
            (root / "Radiohead" / "OK Computer" / "cover.jpg").write_bytes(b"jpeg")
            (root / "Autechre" / "LP5" / "._Acroyear2.mp3").write_bytes(b"sidecar")

            report = analyze_archive(root)

        self.assertEqual(report.top_level_folders, ["Autechre", "Radiohead"])
        self.assertEqual(report.audio_files, 3)
        self.assertEqual(report.mp3_files, 3)
        self.assertEqual(report.other_files, 1)
        self.assertEqual(report.sidecar_files, 1)
        self.assertEqual(report.layout_counts["Artist/Album/track"], 3)
        self.assertEqual(report.unexpected_audio, [])
        self.assertEqual([album.name for album in report.albums], ["LP5", "OK Computer"])
        self.assertEqual(len(report.albums[0].tracks), 2)

    def test_groups_guest_tracks_under_the_album_tag(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_tagged_mp3(
                root / "Eminem" / "2002 - The Eminem Show" / "01 Without Me.mp3",
                artist="Eminem",
                album="2002 - The Eminem Show",
            )
            write_tagged_mp3(
                root / "Eminem" / "2002 - The Eminem Show" / "02 Superman.mp3",
                artist="Eminem",
                album="2002 - The Eminem Show",
            )
            write_tagged_mp3(
                root / "Loose" / "Get Up.mp3",
                artist="Eminem",
                album="2004 - Get Up",
            )

            report = analyze_archive(root)
            text = render_structure_report(report)

        names = [album.name for album in report.albums]
        self.assertEqual(names, ["2002 - The Eminem Show", "2004 - Get Up"])
        self.assertEqual(report.year_named_albums, 2)
        self.assertEqual(report.other_named_albums, 0)
        show = report.albums[0]
        self.assertEqual(show.year, "2002")
        self.assertEqual(show.artists, ["Eminem"])
        self.assertEqual(len(show.tracks), 2)
        self.assertIn("2002 - The Eminem Show", text)
        self.assertIn("2004 - Get Up", text)
        self.assertIn("artists: Eminem", text)

    def test_untagged_files_group_by_folder_album_name(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_tagged_mp3(root / "Autechre" / "LP5" / "Acroyear2.mp3")
            write_tagged_mp3(root / "Autechre" / "LP5" / "Rae.mp3")

            report = analyze_archive(root)

        self.assertEqual(report.folder_albums, 2)
        self.assertEqual(report.tagged_albums, 0)
        self.assertEqual([album.name for album in report.albums], ["LP5"])
        self.assertEqual(len(report.albums[0].tracks), 2)

    def test_files_outside_artist_album_track_are_listed(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_tagged_mp3(root / "loose.mp3")
            write_tagged_mp3(root / "Autechre" / "single.mp3")
            write_tagged_mp3(root / "Autechre" / "LP5" / "CD1" / "nested.mp3")
            write_tagged_mp3(root / "Autechre" / "LP5" / "ok.mp3")
            (root / "empty-folder").mkdir()

            report = analyze_archive(root)
            text = render_structure_report(report)

        self.assertEqual(report.layout_counts["track in archive root"], 1)
        self.assertEqual(report.layout_counts["Artist/track"], 1)
        self.assertEqual(report.layout_counts["Artist/Album/track"], 1)
        self.assertEqual(report.layout_counts["deeper than Artist/Album/track"], 1)
        self.assertEqual(report.empty_folders, 1)
        unexpected = [path.relative_to(root).as_posix() for path in report.unexpected_audio]
        self.assertEqual(
            unexpected,
            [
                "Autechre/LP5/CD1/nested.mp3",
                "Autechre/single.mp3",
                "loose.mp3",
            ],
        )
        self.assertIn("Artist/Album/track: 1", text)
        self.assertIn("loose.mp3", text)
        self.assertIn("Albums:", text)

    def test_missing_folder_exits_2(self) -> None:
        missing = Path("/no/such/archive-folder-for-mp3-compare")
        self.assertEqual(main([str(missing)]), 2)

    def test_writes_album_workbook_under_documents(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "archive"
            write_tagged_mp3(
                root / "Eminem" / "2002 - The Eminem Show" / "01 Without Me.mp3",
                artist="Eminem",
                album="2002 - The Eminem Show",
            )
            xlsx_path = Path(tmp) / "documents" / "archive-albums.xlsx"
            self.assertEqual(main([str(root), "--xlsx", str(xlsx_path)]), 0)
            book = load_workbook(xlsx_path)

        self.assertEqual(book.sheetnames, ["Summary", "Albums", "Tracks"])
        albums = list(book["Albums"].iter_rows(values_only=True))
        tracks = list(book["Tracks"].iter_rows(values_only=True))
        self.assertEqual(albums[0][0], "Album")
        self.assertEqual(albums[1][0], "2002 - The Eminem Show")
        self.assertEqual(albums[1][1], "2002")
        self.assertEqual(albums[1][4], "Eminem")
        self.assertEqual(tracks[1][3], "01 Without Me.mp3")


if __name__ == "__main__":
    unittest.main()
