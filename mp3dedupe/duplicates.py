"""Grouping logic for identifying duplicate MP3 files.

Files are classified into duplicate groups using three confidence levels.
Each level is computed over *all* files (not just ones unmatched by a
stronger level), because a looser match can reveal genuinely new
duplicates beyond a stronger one (e.g. two byte-identical files plus a
third copy with the same audio but different tags). To avoid reporting
the same information twice, a group is only skipped if its exact set of
member files is identical to a group already reported at a stronger
level -- a looser-level group that adds new members is still reported.

1. ``exact-file``  - identical file_hash (byte-for-byte identical files).
2. ``same-audio``  - identical audio_hash (same audio, different tags/
   metadata/container bytes).
3. ``same-tags``   - same normalized (artist, title) and a close duration
   (default: within 2 seconds). This catches the same song re-encoded at
   a different bitrate/format, where the audio bytes themselves differ.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Dict, FrozenSet, Hashable, List, Sequence

from .models import DuplicateGroup, MP3File


def _group_by(files: Sequence[MP3File], key_func) -> Dict[Hashable, List[MP3File]]:
    groups: Dict[Hashable, List[MP3File]] = defaultdict(list)
    for f in files:
        key = key_func(f)
        if key is None:
            continue
        groups[key].append(f)
    return {k: v for k, v in groups.items() if len(v) > 1}


def _member_set(file_list: List[MP3File]) -> FrozenSet[int]:
    return frozenset(id(f) for f in file_list)


def find_duplicates(
    files: Sequence[MP3File],
    duration_tolerance: float = 2.0,
) -> List[DuplicateGroup]:
    """Classify files into duplicate groups.

    `duration_tolerance` (seconds) controls how close two files' durations
    must be to be considered the same recording when matching on tags.
    """
    groups: List[DuplicateGroup] = []
    seen_member_sets: set = set()
    valid = [f for f in files if f.error is None]

    # Level 1: exact file hash.
    exact = _group_by(valid, lambda f: f.file_hash)
    for file_list in exact.values():
        groups.append(DuplicateGroup(reason="exact-file", files=file_list))
        seen_member_sets.add(_member_set(file_list))

    # Level 2: audio-only hash (tags/metadata may differ).
    audio = _group_by(valid, lambda f: f.audio_hash)
    for file_list in audio.values():
        members = _member_set(file_list)
        if members in seen_member_sets:
            continue
        groups.append(DuplicateGroup(reason="same-audio", files=file_list))
        seen_member_sets.add(members)

    # Level 3: same normalized artist/title with a close enough duration.
    by_tag = _group_by(valid, lambda f: f.tag_key)
    for file_list in by_tag.values():
        for cluster in _cluster_by_duration(file_list, duration_tolerance):
            if len(cluster) <= 1:
                continue
            members = _member_set(cluster)
            if members in seen_member_sets:
                continue
            groups.append(DuplicateGroup(reason="same-tags", files=cluster))
            seen_member_sets.add(members)

    return groups


def _cluster_by_duration(
    files: Sequence[MP3File], tolerance: float
) -> List[List[MP3File]]:
    """Group files (already sharing a tag_key) into clusters with close durations.

    Files with unknown duration are excluded (they are not considered
    duplicates purely on tag match, to avoid false positives when duration
    can't be verified).
    """
    known = sorted(
        (f for f in files if f.duration is not None), key=lambda f: f.duration
    )
    clusters: List[List[MP3File]] = []
    current: List[MP3File] = []
    for f in known:
        if current and f.duration - current[-1].duration > tolerance:
            clusters.append(current)
            current = []
        current.append(f)
    if current:
        clusters.append(current)
    return clusters


def merge_overlapping_groups(groups: Sequence[DuplicateGroup]) -> List[List[MP3File]]:
    """Collapse groups that share any file into connected components.

    Because the three confidence levels in `find_duplicates` are allowed to
    overlap (the same file can appear in an "exact-file" group and a
    "same-tags" group, say), code that needs to act on the result -- e.g.
    deciding which single file to keep and moving/deleting the rest -- must
    not treat those groups independently, or the same physical file could be
    picked as the keeper in one group and slated for removal in another.
    This merges all groups into disjoint clusters (via union-find on file
    path) so each file gets exactly one disposition.
    """
    parent: Dict[str, str] = {}
    file_by_path: Dict[str, MP3File] = {}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: str, b: str) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb

    for group in groups:
        for f in group.files:
            parent.setdefault(f.path, f.path)
            file_by_path.setdefault(f.path, f)
        first_path = group.files[0].path
        for f in group.files[1:]:
            union(f.path, first_path)

    components: Dict[str, List[MP3File]] = defaultdict(list)
    for path in parent:
        components[find(path)].append(file_by_path[path])

    return [files for files in components.values() if len(files) > 1]
