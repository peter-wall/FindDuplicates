"""mp3dedupe: scan folders for MP3 files and detect duplicates.

Duplicates are detected using several complementary signals:

* Exact file hash (SHA-256 of the whole file) -- byte-identical files.
* Audio-content hash -- hashes only the MPEG audio frames, ignoring
  ID3v1/ID3v2/APEv2 tag data, so re-tagged copies of the same audio are
  still recognised as duplicates.
* Tag + duration fingerprint -- normalised (artist, title) plus a
  duration bucket, to catch the same song re-encoded at a different
  bitrate/format where the audio bytes differ but it is clearly the
  same recording.
* File size, which is recorded for every file and used as a quick
  corroborating signal in reports.
"""

from .models import MP3File, DuplicateGroup

__version__ = "1.0.0"
__all__ = ["MP3File", "DuplicateGroup", "__version__"]
