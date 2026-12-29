"""Copy one archive album into documents/<album name>/.

Run from the project folder:

    python extract_album.py "100 Hits - Acoustic"
"""

from mp3_compare.extract_album import main

if __name__ == "__main__":
    raise SystemExit(main())
