# mp3dedupe — MP3 duplicate finder

Recursively scans a folder for `.mp3` files and finds duplicates using three
complementary signals:

| Reason        | What it means                                                                 |
|----------------|--------------------------------------------------------------------------------|
| `exact-file`   | Byte-for-byte identical files (same SHA-256 of the whole file).                |
| `same-audio`   | Identical audio content, but different tags/metadata (ID3v2/ID3v1/APEv2 stripped before hashing). Catches re-tagged copies of the same rip. |
| `same-tags`    | Same normalized artist + title and a close duration (default ±2s), but different audio bytes. Catches the same song re-encoded at a different bitrate/format. |

A file's size, bitrate, and duration are always recorded and shown in reports
to help you judge which copy is "best". Groups can overlap in the report (a
file may appear in more than one reason category), but any `--move-to`/
`--delete` action always gives each physical file exactly one disposition.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Usage

```bash
# Just report duplicates (text, to stdout)
python find_duplicates.py /path/to/music

# JSON or CSV output, optionally to a file
python find_duplicates.py /path/to/music --output json --out-file report.json
python find_duplicates.py /path/to/music --output csv --out-file report.csv

# Preview what would be moved/deleted (dry-run is the default)
python find_duplicates.py /path/to/music --move-to /path/to/_duplicates
python find_duplicates.py /path/to/music --delete

# Actually perform the move/delete
python find_duplicates.py /path/to/music --move-to /path/to/_duplicates --execute
python find_duplicates.py /path/to/music --delete --execute

# Choose which file in each group to keep
python find_duplicates.py /path/to/music --delete --keep highest-bitrate --execute
```

`--keep` strategies: `largest` (default), `highest-bitrate`, `newest`, `first`.

Other useful flags:

- `--no-audio-hash` — skip audio-content hashing for a faster (but less
  thorough) scan; exact-file and tag-based matching still run.
- `--duration-tolerance SECONDS` — how close durations must be to count as a
  match when grouping by tags (default `2.0`).
- `--progress` — print scan progress to stderr.

Run `python find_duplicates.py --help` for the full option list.

## How duplicate detection works

1. **Exact file hash** (SHA-256 of the whole file) finds byte-identical
   copies, regardless of filename or location.
2. **Audio-content hash** strips any leading ID3v2 header and trailing
   ID3v1/APEv2 tag block, then hashes just the MPEG audio frames. This finds
   duplicates that differ only in their tags (e.g. one copy has full ID3
   tags, another has none, or they were tagged by different tools).
3. **Tag + duration fingerprint** normalizes artist/title (lowercase, strips
   punctuation and parenthetical remarks like "(Remastered 2015)") and
   clusters files with matching normalized tags whose durations are within
   `--duration-tolerance` of each other. This finds the same song re-encoded
   at a different bitrate or format, where the audio bytes themselves differ.

## Project layout

```
mp3dedupe/
  models.py      MP3File / DuplicateGroup data classes
  metadata.py    ID3 tag reading, file hashing, audio-only hashing
  scanner.py     recursive directory walk -> list[MP3File]
  duplicates.py  grouping/classification logic
  actions.py     choosing a keeper, moving/deleting the rest
  report.py      text / JSON / CSV report formatting
  cli.py         argparse command-line interface
find_duplicates.py   entry point
tests/           pytest suite (some tests render real MP3s with ffmpeg)
```

## Running the tests

```bash
pip install -r requirements-dev.txt
pytest
```

Some tests render tiny real MP3 files with `ffmpeg` to verify tag reading and
audio hashing end-to-end; they're skipped automatically if `ffmpeg` isn't on
your `PATH`.
