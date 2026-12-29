# MP3 compare

This Python project compares an archive of an MP3 collection with the live library.

The first command analyses the archive folder structure. Later commands will scan the live library and report the differences.

The compare commands do not copy, delete, or retag music. The archive folder is read only. `extract_album.py` copies one archive album into `documents` so you can paste that folder into the live library.

## Open the project in VS Code

1. Install [VS Code](https://code.visualstudio.com/) and the Python extension.
2. In VS Code: **Clone Git Repository**.
3. Paste `https://github.com/AlanCondit/mp3_compare.git`.
4. Open the cloned folder.
5. In the VS Code terminal:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

6. Command Palette → **Python: Select Interpreter** → choose `.venv`.

## Analyse the archive structure

Plug in the archive disk. On this Mac the archive folder is:

`/Volumes/HD2/Archive/Music 06 2023/Music/Media.localized/Music`

```bash
cd ~/vs_code_repos/mp3_compare
source .venv/bin/activate
python -m mp3_compare "/Volumes/HD2/Archive/Music 06 2023/Music/Media.localized/Music"
```

This groups the archive by album name. Album and artist names come from the file tags when those tags are present. If a tag is missing, the folder name is used. The report also counts the folder layout, because not every album is stored as `Artist / Album / track`.

The usual album name is `YYYY - Album Title`, for example `2004 - Get Up`. Guest tracks that were retagged to one artist, such as Eminem, stay in that album group. Albums that do not use the year prefix are still listed.

The same run writes `documents/archive-albums.xlsx` in the project folder. That workbook has Summary, Albums, and Tracks sheets. After the file is written you can commit and push it if you want it stored in Git.

Install the tag reader and spreadsheet writer after pulling this version:

```bash
pip install -r requirements.txt
```

In VS Code you can also press Run on the **Analyse archive structure** launch configuration.

If Terminal says the archive folder does not exist, run `ls /Volumes` and then `ls "/Volumes/HD2/Archive"`. Use the folder names Finder shows, including the spaces in `Music 06 2023`.

## Compare albums with the live library

The live library on this Mac is:

`/Users/AC/Music/Music/Media.localized/Music`

```bash
cd ~/vs_code_repos/mp3_compare
source .venv/bin/activate
python compare_libraries_level1.py
```

That starts from each archive album and looks for it in the live library. Albums that exist only in the live library are not listed. It strips a leading `YYYY -` from album names, and it allows slight spelling differences. Guest credits reduced to the album owner are treated as the same artist, so archive credits such as `50 Cent Feat. Akon` match a live album whose tracks are all `50 Cent`. That reduction is noted on the row and does not set `investigate` to `TRUE`. Each row has an `investigate` flag: `TRUE` when an archive album is missing from the live library, the song counts differ, the spelling is only a close match, or the years differ. The workbook is written to `documents/compare-libraries-level1.xlsx`. The Comparison and Investigate sheets start with a `User Accept` column. Reviewed pairs listed in `mp3_compare/level1_accepted.py` are marked `TRUE` and are not flagged for investigation. Other rows leave that column blank.

## Find songs that may have been renamed

```bash
cd ~/vs_code_repos/mp3_compare
source .venv/bin/activate
python compare_libraries_level2.py
```

That looks for songs with the same duration, to the millisecond, whose names still differ after cleaning. Track numbers such as `14` and `1-14`, spaces, apostrophes, underscores, and commas are ignored, so `I'm` matches `I_m`. Close spelling and phonetic matches also count as the same name. If one cleaned title is the start of the other, and the longer name only has extra letters, the row is kept with `investigate` set to `FALSE`. `investigate` is `TRUE` when the names still differ and the artist matches. The workbook is written to `documents/compare-libraries-level2.xlsx`.

## Compare live songs back to the archive

```bash
cd ~/vs_code_repos/mp3_compare
source .venv/bin/activate
python compare_libraries_level3.py
```

Level 3 is the reverse of level 2. It starts from each live song and looks for archive songs with the same duration. The same name cleaning is used. The workbook is written to `documents/compare-libraries-level3.xlsx`.

## Copy one archive album into documents

Use this for an album whose tracks sit under several artists, such as `100 Hits - Acoustic`.

```bash
cd ~/vs_code_repos/mp3_compare
source .venv/bin/activate
python extract_album.py "100 Hits - Acoustic"
```

That copies the archive tracks into `documents/100 Hits - Acoustic/`. Paste that folder into the live Music folder, then delete the copy from `documents`. The archive files are left unchanged. If two tracks have the same filename, the second name starts with the artist.

## Tests

```bash
python -m unittest discover -s tests -t .
```

The tests build a tiny folder tree. They do not need the real music library.
