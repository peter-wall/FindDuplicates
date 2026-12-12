"""Data models used throughout mp3dedupe."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class MP3File:
    """Metadata and fingerprints collected for a single MP3 file."""

    path: str
    size: int

    # Tag data (may be missing / empty if the file has no readable tags).
    artist: str = ""
    title: str = ""
    album: str = ""
    track_number: str = ""
    duration: Optional[float] = None  # seconds
    bitrate: Optional[int] = None  # bits per second

    # Fingerprints, computed lazily by the scanner.
    file_hash: Optional[str] = None  # hash of the entire file
    audio_hash: Optional[str] = None  # hash of audio frames only (tags stripped)

    error: Optional[str] = None  # set if the file could not be read/parsed

    @property
    def normalized_title(self) -> str:
        return _normalize(self.title)

    @property
    def normalized_artist(self) -> str:
        return _normalize(self.artist)

    @property
    def tag_key(self) -> Optional[str]:
        """A key combining normalized artist/title, or None if no usable tags."""
        if not self.normalized_title:
            return None
        return f"{self.normalized_artist}::{self.normalized_title}"

    def duration_bucket(self, bucket_seconds: float = 2.0) -> Optional[int]:
        if self.duration is None:
            return None
        return round(self.duration / bucket_seconds)


@dataclass
class DuplicateGroup:
    """A group of files considered duplicates of one another."""

    reason: str  # "exact-file", "same-audio", or "same-tags"
    files: list = field(default_factory=list)

    @property
    def wasted_bytes(self) -> int:
        """Bytes that could be reclaimed by keeping only the largest file."""
        if len(self.files) < 2:
            return 0
        sizes = sorted((f.size for f in self.files), reverse=True)
        return sum(sizes[1:])


def _normalize(value: str) -> str:
    """Lowercase, strip, and collapse whitespace/punctuation for fuzzy matching."""
    if not value:
        return ""
    import re

    value = value.lower().strip()
    value = re.sub(r"\(.*?\)|\[.*?\]", " ", value)  # drop parenthetical remarks
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return re.sub(r"\s+", " ", value).strip()
