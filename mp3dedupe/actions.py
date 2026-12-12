"""Deciding which file to keep in a duplicate group, and acting on the rest."""

from __future__ import annotations

import os
import shutil
from typing import List, Tuple

from .duplicates import merge_overlapping_groups
from .models import DuplicateGroup, MP3File

KEEP_STRATEGIES = ("largest", "highest-bitrate", "newest", "first")


def pick_keeper(group: DuplicateGroup, strategy: str = "largest") -> Tuple[MP3File, List[MP3File]]:
    """Return (keeper, duplicates_to_remove) for a group, per `strategy`.

    - largest: keep the biggest file (most likely highest quality/complete).
    - highest-bitrate: keep the file with the highest bitrate (falls back to
      size if bitrate is unknown).
    - newest: keep the most recently modified file on disk.
    - first: keep the first file as originally ordered (stable/no-op choice).
    """
    if strategy not in KEEP_STRATEGIES:
        raise ValueError(f"Unknown keep strategy: {strategy!r}")

    files = group.files
    if strategy == "first":
        keeper = files[0]
    elif strategy == "largest":
        keeper = max(files, key=lambda f: f.size)
    elif strategy == "highest-bitrate":
        keeper = max(files, key=lambda f: (f.bitrate or 0, f.size))
    else:  # newest
        keeper = max(files, key=lambda f: _mtime(f.path))

    others = [f for f in files if f.path != keeper.path]
    return keeper, others


def _mtime(path: str) -> float:
    try:
        return os.path.getmtime(path)
    except OSError:
        return 0.0


def move_duplicates(
    groups: List[DuplicateGroup],
    destination: str,
    strategy: str = "largest",
    dry_run: bool = True,
) -> List[Tuple[str, str]]:
    """Move every non-keeper file into `destination`, one keeper per cluster.

    `groups` may contain overlapping reporting groups (the same file can be
    in more than one, e.g. both an "exact-file" and a "same-tags" group); they
    are first merged into disjoint clusters so each physical file gets
    exactly one disposition (kept, or moved exactly once).

    Returns a list of (source, destination) pairs for files that were (or,
    in dry-run mode, would be) moved. Filenames are disambiguated with a
    numeric suffix if a name collision occurs in the destination folder.
    """
    moves: List[Tuple[str, str]] = []
    if not dry_run:
        os.makedirs(destination, exist_ok=True)

    for component in merge_overlapping_groups(groups):
        _keeper, duplicates = pick_keeper(
            DuplicateGroup(reason="merged", files=component), strategy
        )
        for dup in duplicates:
            target = _unique_destination(destination, dup.path)
            moves.append((dup.path, target))
            if not dry_run:
                shutil.move(dup.path, target)

    return moves


def delete_duplicates(
    groups: List[DuplicateGroup],
    strategy: str = "largest",
    dry_run: bool = True,
) -> List[str]:
    """Delete every non-keeper file, one keeper per cluster.

    See `move_duplicates` for why overlapping `groups` are merged into
    disjoint clusters before acting.

    Returns the list of paths that were (or, in dry-run mode, would be)
    deleted.
    """
    deleted: List[str] = []
    for component in merge_overlapping_groups(groups):
        _keeper, duplicates = pick_keeper(
            DuplicateGroup(reason="merged", files=component), strategy
        )
        for dup in duplicates:
            deleted.append(dup.path)
            if not dry_run:
                os.remove(dup.path)
    return deleted


def _unique_destination(destination: str, source_path: str) -> str:
    base_name = os.path.basename(source_path)
    candidate = os.path.join(destination, base_name)
    if not os.path.exists(candidate):
        return candidate

    stem, ext = os.path.splitext(base_name)
    n = 1
    while True:
        candidate = os.path.join(destination, f"{stem} ({n}){ext}")
        if not os.path.exists(candidate):
            return candidate
        n += 1
