"""Tag reading and content-hashing helpers for MP3 files.

Hashing deliberately distinguishes two notions of "the same file":

* :func:`hash_file` hashes every byte -- only byte-identical files match.
* :func:`hash_audio` hashes just the MPEG audio frame data, skipping any
  leading ID3v2 header and trailing ID3v1/APEv2 tag blocks, so that two
  copies of the same recording with different (or no) tags still match.
"""

from __future__ import annotations

import hashlib
import os
from typing import Optional, Tuple

from mutagen import File as MutagenFile
from mutagen.mp3 import MP3

CHUNK_SIZE = 1024 * 1024


def read_tags(path: str) -> dict:
    """Return a dict with artist/title/album/track/duration/bitrate.

    Missing or unreadable tags result in empty strings / None values rather
    than raising, so callers can still fall back to filename/size/hash based
    matching.
    """
    result = {
        "artist": "",
        "title": "",
        "album": "",
        "track_number": "",
        "duration": None,
        "bitrate": None,
    }
    try:
        easy = MutagenFile(path, easy=True)
    except Exception:
        easy = None
    if easy is not None and easy.tags:
        tags = easy.tags
        result["artist"] = _first(tags.get("artist"))
        result["title"] = _first(tags.get("title"))
        result["album"] = _first(tags.get("album"))
        result["track_number"] = _first(tags.get("tracknumber"))

    try:
        info = MP3(path).info
        result["duration"] = round(float(info.length), 2)
        result["bitrate"] = int(info.bitrate)
    except Exception:
        pass

    return result


def _first(values) -> str:
    if not values:
        return ""
    value = values[0] if isinstance(values, (list, tuple)) else values
    return str(value).strip()


def hash_file(path: str) -> str:
    """SHA-256 hash of the entire file's bytes."""
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(CHUNK_SIZE), b""):
            digest.update(chunk)
    return digest.hexdigest()


def hash_audio(path: str) -> Optional[str]:
    """SHA-256 hash of the MPEG audio data only (tags stripped).

    Returns None if the audio region could not be determined (e.g. the
    file is empty or not large enough to contain a tag header/footer).
    """
    size = os.path.getsize(path)
    if size == 0:
        return None

    with open(path, "rb") as f:
        start = _id3v2_header_size(f)
        end = _strip_trailing_tags(f, size)

    if end <= start:
        return None

    digest = hashlib.sha256()
    remaining = end - start
    with open(path, "rb") as f:
        f.seek(start)
        while remaining > 0:
            chunk = f.read(min(CHUNK_SIZE, remaining))
            if not chunk:
                break
            digest.update(chunk)
            remaining -= len(chunk)
    return digest.hexdigest()


def _id3v2_header_size(f) -> int:
    """Return the number of leading bytes occupied by an ID3v2 tag, or 0."""
    f.seek(0)
    header = f.read(10)
    if len(header) < 10 or header[:3] != b"ID3":
        return 0
    size = _synchsafe_to_int(header[6:10])
    has_footer = bool(header[5] & 0x10)
    return 10 + size + (10 if has_footer else 0)


def _synchsafe_to_int(data: bytes) -> int:
    value = 0
    for byte in data:
        value = (value << 7) | (byte & 0x7F)
    return value


def _strip_trailing_tags(f, size: int) -> int:
    """Return the byte offset marking the end of audio data (trailing tags excluded)."""
    end = size

    # ID3v1: fixed 128-byte block at the very end, starting with "TAG".
    if end >= 128:
        f.seek(end - 128)
        if f.read(3) == b"TAG":
            end -= 128

    # APEv2: footer (and optional header) may sit before the ID3v1 block,
    # or at the very end if there is no ID3v1 tag.
    if end >= 32:
        f.seek(end - 32)
        footer = f.read(32)
        if footer[:8] == b"APETAGEX":
            tag_size = int.from_bytes(footer[12:16], "little")
            flags = int.from_bytes(footer[20:24], "little")
            has_header = bool(flags & (1 << 31))
            new_end = end - tag_size
            if has_header:
                new_end -= 32
            if 0 <= new_end <= end:
                end = new_end

    return end


def fingerprint(path: str) -> Tuple[dict, str, Optional[str]]:
    """Convenience helper returning (tags, file_hash, audio_hash)."""
    tags = read_tags(path)
    return tags, hash_file(path), hash_audio(path)
