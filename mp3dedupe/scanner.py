"""Recursive directory scanning for MP3 files."""

from __future__ import annotations

import os
from typing import Callable, Iterator, List, Optional

from .metadata import hash_audio, hash_file, read_tags
from .models import MP3File

ProgressCallback = Callable[[int, str], None]


def find_mp3_files(root: str) -> Iterator[str]:
    """Yield absolute paths of all .mp3 files under root, recursively."""
    for dirpath, _dirnames, filenames in os.walk(root):
        for name in filenames:
            if name.lower().endswith(".mp3"):
                yield os.path.join(dirpath, name)


def scan(
    root: str,
    compute_audio_hash: bool = True,
    on_progress: Optional[ProgressCallback] = None,
) -> List[MP3File]:
    """Walk `root` and build an MP3File record (tags + hashes) for each file.

    `on_progress(count, path)` is called after each file is processed, if
    provided, so callers can show progress for large libraries.
    """
    if not os.path.isdir(root):
        raise NotADirectoryError(f"Not a directory: {root}")

    results: List[MP3File] = []
    for count, path in enumerate(find_mp3_files(root), start=1):
        results.append(_build_record(path, compute_audio_hash))
        if on_progress is not None:
            on_progress(count, path)
    return results


def _build_record(path: str, compute_audio_hash: bool) -> MP3File:
    try:
        size = os.path.getsize(path)
    except OSError as exc:
        return MP3File(path=path, size=-1, error=str(exc))

    record = MP3File(path=path, size=size)
    try:
        tags = read_tags(path)
        record.artist = tags["artist"]
        record.title = tags["title"]
        record.album = tags["album"]
        record.track_number = tags["track_number"]
        record.duration = tags["duration"]
        record.bitrate = tags["bitrate"]
    except Exception as exc:  # pragma: no cover - defensive, read_tags already guards
        record.error = f"tag read failed: {exc}"

    try:
        record.file_hash = hash_file(path)
    except OSError as exc:
        record.error = f"file hash failed: {exc}"
        return record

    if compute_audio_hash:
        try:
            record.audio_hash = hash_audio(path)
        except OSError as exc:
            record.error = f"audio hash failed: {exc}"

    return record
