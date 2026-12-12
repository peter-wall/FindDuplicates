#!/usr/bin/env python3
"""Entry point: scan a folder for MP3 files and report duplicates.

Usage:
    python find_duplicates.py /path/to/music
    python find_duplicates.py /path/to/music --output json --out-file report.json
    python find_duplicates.py /path/to/music --move-to /path/to/music/_duplicates --execute

Run `python find_duplicates.py --help` for all options.
"""

import sys

from mp3dedupe.cli import main

if __name__ == "__main__":
    sys.exit(main())
