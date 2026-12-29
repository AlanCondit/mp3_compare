"""Album pairs accepted during the level 1 review.

Each entry is ``(archive album, live album)``. A trailing name that was
cut off in the review sheet is stored as a prefix and matched with
``startswith``. An empty live album means the archive album was accepted
even though it was not found in the live library.
"""

from __future__ import annotations

# (archive album, live album, archive name is a prefix, live name is a prefix)
ACCEPTED_ALBUMS: list[tuple[str, str, bool, bool]] = [
    ("#SELFIE - Single", "", False, False),
    (
        "1966 - Parsley, Sage, Rosemary and Thyme [VINY",
        "1966 - Parsley, Sage, Rosemary and Thyme",
        True,
        False,
    ),
    ("1969 - Led Zeppelin I", "1969 - Led Zeppelin", False, False),
    ("1979 - Love Hunter", "1979 - Lovehunter", False, False),
    ("2017 Heaven Upside Down", "2017 - Heaven Upside Down", False, False),
    ("American Prayer", "1978 - An American Prayer", False, False),
    ("Best Of Van Morrison", "1990 - The Best of Van Morrison", False, False),
    ("Beyond Skin [UK]", "1999 - Beyond Skin", False, False),
    (
        "Classic FM at the Movies the Sequel (Disc 2)",
        "2007 - Classic FM at the Movies: The Sequel",
        False,
        False,
    ),
    ("Crossroad - The Best of Bon Jovi", "1994 - Cross Road: The Best of Bon Jovi", False, False),
    ("Electrical Storm - EP", "2002 - Electrical Storm", False, False),
    (
        "Everybody's Free (To Wear Suns",
        "1999 - Everybody's Free (to Wear SUNSCREEN)",
        True,
        False,
    ),
    (
        "Goodbye Country (Hello Nightclub) [Europe]",
        "2001 - Goodbye Country (Hello Nightclub)",
        False,
        False,
    ),
    (
        "I Bet You Look Good On the Dancefloor - EP",
        "2005 - I Bet You Look Good on the Dancefloor",
        False,
        False,
    ),
    (
        "If You Want Blood You've Got It [Live]",
        "1978 - If You Want Blood You've Got It",
        False,
        False,
    ),
    ("Introducing...Ruben Gonzalez", "1997 - Introducing... Rubén González", False, False),
    (
        "It Had to Be You... The Great American Song Boo",
        "2002 - It Had to Be You... The Great American Songbook",
        True,
        False,
    ),
    (
        "Jolene (Live Under Blackpool Lights) - Single",
        "2004 - Jolene (Live Under Blackpool Lights)",
        False,
        False,
    ),
    (
        "Jump Back: The Best Of The Rolling Stones 1971",
        "1993 - Jump Back: The Best of the Rolling Stones",
        True,
        False,
    ),
    ("La Coleccion Cubana", "2002 - La colección cubana", False, False),
    (
        "Live: The Way We Walk, Vol. 1 - The Shorts",
        "1992 - The Way We Walk, Volume 1: The Shorts",
        False,
        False,
    ),
    ("Mass Destruction - EP", "2004 - Mass Destruction", False, False),
    ("Most of the Animals", "1971 - The Most of the Animals", False, False),
    (
        "No Quarter: Jimmy Page and Robert Plant",
        "1994 - No Quarter: Jimmy Page & Robert Plant Unledded",
        False,
        False,
    ),
    (
        "O, Yeah! Ultimate Aerosmith Hits (Disc 1)",
        "2002 - O, Yeah! Ultimate Aerosmith Hits",
        False,
        False,
    ),
    ("Poetry: How Does It Feel? EP", "2011 - Poetry: How Does It Feel?", False, False),
    ("Q: Best Of 2001", "2001 - Best of 2001", False, False),
    ("Ready or Not (Remixes) - EP", "2013 - Ready or Not (remixes)", False, False),
    ("Songs For The Deaf [UK]", "2002 - Songs for the Deaf", False, False),
    ("Take Them On, On Your Own [UK]", "2003 - Take Them On, on Your Own", False, False),
    (
        "The Beach (Original Motion Picture Soundtrack)",
        "2000 - The Beach: Motion Picture Soundtrack",
        False,
        False,
    ),
    (
        "The Best Of UB40 - Volume One [UK]",
        "1987 - The Best of UB40, Volume One",
        False,
        False,
    ),
    (
        "The Hobbit - The Desolation of Smaug (Original",
        "2013 - The Hobbit: The Desolation of Smaug: Original Motion Pictu",
        True,
        True,
    ),
    ("Venomous Villain", "2004 - (VV:2) Venomous Villain", False, False),
    ("Very Best of MTV Unplugged", "2002 - The Very Best of MTV Unplugged", False, False),
    ("Very Best Of MTV Unplugged 2", "2003 - The Very Best of MTV Unplugged 2", False, False),
    (
        "Wanted Man - Best of Johnny Cash",
        "2000 - Wanted Man: The Very Best of Johnny Cash",
        False,
        False,
    ),
    (
        "We Are Never Ever Getting Back Together - Single",
        "2012 - We Are Never Ever Getting Back Together",
        False,
        False,
    ),
]


def album_accepted(archive_album: str, live_album: str) -> bool:
    """Return True when this archive/live pair was accepted in review."""

    for archive, live, archive_prefix, live_prefix in ACCEPTED_ALBUMS:
        if not _name_matches(archive_album, archive, archive_prefix):
            continue
        if not _name_matches(live_album, live, live_prefix):
            continue
        return True
    return False


def _name_matches(actual: str, stored: str, prefix: bool) -> bool:
    if prefix:
        return actual.startswith(stored)
    return actual == stored
