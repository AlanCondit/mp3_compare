"""Name cleaning, track prefixes, spelling, and phonetics."""

from __future__ import annotations

import unittest

from mp3_compare.names import names_match, normalize_name, strip_track_prefix


class NameNormalizeTests(unittest.TestCase):
    def test_track_prefixes_are_removed(self) -> None:
        self.assertEqual(strip_track_prefix("14 Living Alone"), "Living Alone")
        self.assertEqual(strip_track_prefix("1-14 Living Alone"), "Living Alone")
        self.assertEqual(strip_track_prefix("01 - Without Me"), "Without Me")

    def test_punctuation_and_case_are_ignored(self) -> None:
        self.assertEqual(normalize_name("Living Alone"), normalize_name("living, alone"))
        self.assertEqual(normalize_name("Don't Stop"), normalize_name("Dont Stop"))
        self.assertEqual(normalize_name("I'm On Fire"), normalize_name("I_m on Fire"))
        self.assertEqual(normalize_name("I'll Slip Away"), normalize_name("I_ll Slip Away"))
        self.assertEqual(normalize_name("Rock & Roll"), normalize_name("Rock and Roll"))

    def test_living_alone_filenames_count_as_the_same_song(self) -> None:
        matched, rule = names_match("Living Alone", "Living Alone")
        self.assertTrue(matched)
        self.assertEqual(rule, "cleaned names match")
        matched, _rule = names_match("14 Living Alone", "1-14 Living Alone")
        self.assertTrue(matched)

    def test_small_spelling_difference_matches(self) -> None:
        matched, rule = names_match("OK Computer", "OK Computor")
        self.assertTrue(matched)
        self.assertEqual(rule, "spelling is close")

    def test_different_titles_do_not_match(self) -> None:
        matched, rule = names_match("Without Me", "Track 01")
        self.assertFalse(matched)
        self.assertEqual(rule, "names differ")

    def test_extra_trailing_words_count_as_the_same_start(self) -> None:
        matched, rule = names_match(
            'I\'m On Fire (From The "Fifty Shades of Grey" Soundtrack)',
            "I'm on Fire",
        )
        self.assertTrue(matched)
        self.assertEqual(rule, "one name starts with the other")
        matched, rule = names_match("I'll Slip Away (Bonus Track)", "I'll Slip Away")
        self.assertTrue(matched)
        self.assertEqual(rule, "one name starts with the other")


if __name__ == "__main__":
    unittest.main()
