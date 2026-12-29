# MP3 compare

This Python project compares an archive of an MP3 collection with the live library.

The first command analyses the archive folder structure. Later commands will scan the live library and report the differences.

Nothing is copied, deleted, or retagged. The archive folder is read only.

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

This reads folder and file names only. It does not open MP3 headers, and it does not look at the live library yet.

The usual layout is `Artist / Album / track.mp3`. The report counts that layout, and it lists audio files that sit somewhere else: loose files in the archive root, tracks directly under an artist folder, or extra nested folders such as `CD1`.

In VS Code you can also press Run on the **Analyse archive structure** launch configuration.

If Terminal says the archive folder does not exist, run `ls /Volumes` and then `ls "/Volumes/HD2/Archive"`. Use the folder names Finder shows, including the spaces in `Music 06 2023`.

## Tests

```bash
python -m unittest discover -s tests -t .
```

The tests build a tiny folder tree. They do not need the real music library.
