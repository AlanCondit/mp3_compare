"""Normalise song and artist names for comparison.

Track numbers, punctuation, and small spelling differences are ignored
so ``14 Living Alone`` and ``1-14 Living Alone`` count as the same name.
"""

from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

SPELLING_RATIO = 0.86
PHONETIC_SPELLING_RATIO = 0.72
PREFIX_MIN_LENGTH = 4

# "01 - Title", "01. Title", "14 Living Alone", "1-14 Living Alone".
_TRACK_PREFIX = re.compile(
    r"^(?:"
    r"\d{1,2}[-.]\d{1,3}(?:\s*[-–—.)]\s*|\s+)"
    r"|\d{1,3}\s*[-–—.)]\s+"
    r"|\d{1,3}\s+[-–—.)]\s*"
    r"|\d{1,3}[.]"
    r"|\d{1,3}-(?!\d)"
    r"|(?:\d{1,2}|0\d{2})\s+"
    r")"
)
# Apostrophes and the underscore that often replaces them, as in I'm / I_m.
_APOSTROPHES = dict.fromkeys(map(ord, "'’‘`´_"), None)
_NON_ALNUM = re.compile(r"[^a-z0-9]+")


def song_display_name(title: str, filename: str) -> str:
    """Prefer the title tag. Fall back to the filename without its suffix."""

    if title.strip():
        return title.strip()
    return Path(filename).stem


def strip_track_prefix(name: str) -> str:
    stripped = _TRACK_PREFIX.sub("", name.strip(), count=1)
    return stripped or name.strip()


def normalize_name(name: str) -> str:
    """Return a compare key with track numbers and punctuation removed."""

    text = strip_track_prefix(name)
    text = unicodedata.normalize("NFKC", text).casefold()
    text = text.translate(_APOSTROPHES)
    text = text.replace("&", " and ")
    return _NON_ALNUM.sub("", text)


def spelling_ratio(left: str, right: str) -> float:
    if not left and not right:
        return 1.0
    if not left or not right:
        return 0.0
    return SequenceMatcher(None, left, right).ratio()


def names_match(left: str, right: str) -> tuple[bool, str]:
    """Return whether two names are the same song, and which rule matched."""

    left_key = normalize_name(left)
    right_key = normalize_name(right)
    if left_key and left_key == right_key:
        return True, "cleaned names match"
    ratio = spelling_ratio(left_key, right_key)
    if left_key and right_key and ratio >= SPELLING_RATIO:
        return True, "spelling is close"
    if (
        left_key
        and right_key
        and phonetic_code(left_key) == phonetic_code(right_key)
        and ratio >= PHONETIC_SPELLING_RATIO
    ):
        return True, "phonetic names match"
    if _one_starts_with_the_other(left_key, right_key):
        return True, "one name starts with the other"
    return False, "names differ"


def _one_starts_with_the_other(left: str, right: str) -> bool:
    """True when the shorter cleaned name is the start of the longer one."""

    if not left or not right or left == right:
        return False
    shorter, longer = (left, right) if len(left) <= len(right) else (right, left)
    return len(shorter) >= PREFIX_MIN_LENGTH and longer.startswith(shorter)


def artists_match(left: str, right: str) -> bool:
    if not left.strip() or not right.strip():
        return True
    matched, _rule = names_match(left, right)
    return matched


def phonetic_code(name: str) -> str:
    """A compact Metaphone-style code for backup name matching."""

    text = re.sub(r"[^a-z]", "", name.casefold())
    if not text:
        return ""
    text = (
        text.replace("kn", "n")
        .replace("gn", "n")
        .replace("pn", "n")
        .replace("wr", "r")
        .replace("wh", "w")
        .replace("x", "s")
        .replace("ck", "k")
        .replace("ph", "f")
        .replace("sch", "sk")
        .replace("sh", "x")
        .replace("th", "0")
        .replace("ch", "x")
        .replace("qu", "kw")
    )
    text = re.sub(r"[aeiouy]", "", text[0]) + re.sub(r"[aeiouyhw]", "", text[1:])
    text = re.sub(r"(.)\1+", r"\1", text)
    return text[:8]
