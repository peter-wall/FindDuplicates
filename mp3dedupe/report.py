"""Formatting duplicate-scan results for human and machine consumption."""

from __future__ import annotations

import csv
import io
import json
from typing import List

from .models import DuplicateGroup, MP3File

REASON_LABELS = {
    "exact-file": "Exact duplicate (identical file bytes)",
    "same-audio": "Same audio, different tags/metadata",
    "same-tags": "Likely duplicate (same artist/title, close duration)",
}


def _fmt_size(num_bytes: int) -> str:
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.1f}{unit}" if unit != "B" else f"{int(size)}B"
        size /= 1024
    return f"{size:.1f}GB"


def to_text(groups: List[DuplicateGroup]) -> str:
    if not groups:
        return "No duplicates found.\n"

    lines = []
    total_wasted = sum(g.wasted_bytes for g in groups)
    lines.append(
        f"Found {len(groups)} duplicate group(s); "
        f"~{_fmt_size(total_wasted)} reclaimable.\n"
    )
    for i, group in enumerate(groups, start=1):
        label = REASON_LABELS.get(group.reason, group.reason)
        lines.append(f"Group {i}: {label} ({len(group.files)} files)")
        for f in sorted(group.files, key=lambda x: -x.size):
            tag_info = f"{f.artist} - {f.title}".strip(" -") or "(no tags)"
            duration = f"{f.duration:.0f}s" if f.duration is not None else "?"
            bitrate = f"{f.bitrate // 1000}kbps" if f.bitrate else "?"
            lines.append(
                f"  [{_fmt_size(f.size):>8}] {duration:>5} {bitrate:>7}  "
                f"{tag_info}  -  {f.path}"
            )
        lines.append("")
    return "\n".join(lines)


def to_json(groups: List[DuplicateGroup]) -> str:
    data = []
    for group in groups:
        data.append(
            {
                "reason": group.reason,
                "wasted_bytes": group.wasted_bytes,
                "files": [_file_dict(f) for f in group.files],
            }
        )
    return json.dumps(data, indent=2)


def to_csv(groups: List[DuplicateGroup]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        ["group", "reason", "path", "size", "artist", "title", "album", "duration", "bitrate"]
    )
    for i, group in enumerate(groups, start=1):
        for f in group.files:
            writer.writerow(
                [i, group.reason, f.path, f.size, f.artist, f.title, f.album, f.duration, f.bitrate]
            )
    return buf.getvalue()


def _file_dict(f: MP3File) -> dict:
    return {
        "path": f.path,
        "size": f.size,
        "artist": f.artist,
        "title": f.title,
        "album": f.album,
        "duration": f.duration,
        "bitrate": f.bitrate,
    }
