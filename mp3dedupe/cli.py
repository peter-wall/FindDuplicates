"""Command-line interface for mp3dedupe."""

from __future__ import annotations

import argparse
import sys

from .actions import KEEP_STRATEGIES, delete_duplicates, move_duplicates
from .duplicates import find_duplicates
from .report import to_csv, to_json, to_text
from .scanner import scan


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="find_duplicates",
        description=(
            "Recursively scan a folder for MP3 files and report duplicates, "
            "using exact file hashes, audio-content hashes (tags ignored), "
            "and ID3 tag + duration matching."
        ),
    )
    parser.add_argument("folder", help="Root folder to scan (searched recursively)")
    parser.add_argument(
        "-o",
        "--output",
        choices=["text", "json", "csv"],
        default="text",
        help="Report format (default: text)",
    )
    parser.add_argument(
        "--out-file",
        metavar="PATH",
        help="Write the report to this file instead of stdout",
    )
    parser.add_argument(
        "--no-audio-hash",
        action="store_true",
        help="Skip audio-content hashing (faster, but misses re-tagged duplicates "
        "with identical audio); exact-file and tag-based matching still run",
    )
    parser.add_argument(
        "--duration-tolerance",
        type=float,
        default=2.0,
        metavar="SECONDS",
        help="Max duration difference allowed when matching by tags (default: 2.0)",
    )
    parser.add_argument(
        "--progress",
        action="store_true",
        help="Print progress to stderr while scanning",
    )

    action_group = parser.add_mutually_exclusive_group()
    action_group.add_argument(
        "--move-to",
        metavar="DIR",
        help="Move duplicate files (all but the keeper in each group) into DIR",
    )
    action_group.add_argument(
        "--delete",
        action="store_true",
        help="Delete duplicate files (all but the keeper in each group)",
    )
    parser.add_argument(
        "--keep",
        choices=KEEP_STRATEGIES,
        default="largest",
        help="Which file in a group to keep when using --move-to/--delete "
        "(default: largest)",
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Actually perform --move-to/--delete. Without this flag, actions "
        "run in dry-run mode and only print what would happen",
    )
    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    def progress(count: int, path: str) -> None:
        print(f"\rScanned {count} files...", end="", file=sys.stderr)

    try:
        files = scan(
            args.folder,
            compute_audio_hash=not args.no_audio_hash,
            on_progress=progress if args.progress else None,
        )
    except NotADirectoryError as exc:
        parser.error(str(exc))
        return 2

    if args.progress:
        print(file=sys.stderr)

    errors = [f for f in files if f.error]
    groups = find_duplicates(files, duration_tolerance=args.duration_tolerance)

    report_fn = {"text": to_text, "json": to_json, "csv": to_csv}[args.output]
    report = report_fn(groups)
    if args.out_file:
        with open(args.out_file, "w", encoding="utf-8") as f:
            f.write(report)
    else:
        print(report)

    if errors:
        print(f"\n{len(errors)} file(s) could not be fully read:", file=sys.stderr)
        for f in errors[:20]:
            print(f"  {f.path}: {f.error}", file=sys.stderr)
        if len(errors) > 20:
            print(f"  ... and {len(errors) - 20} more", file=sys.stderr)

    if args.move_to:
        moves = move_duplicates(
            groups, args.move_to, strategy=args.keep, dry_run=not args.execute
        )
        verb = "Moved" if args.execute else "Would move"
        print(f"\n{verb} {len(moves)} duplicate file(s) to {args.move_to}:", file=sys.stderr)
        for src, dst in moves:
            print(f"  {src} -> {dst}", file=sys.stderr)
        if not args.execute and moves:
            print("\nRe-run with --execute to actually move these files.", file=sys.stderr)
    elif args.delete:
        deleted = delete_duplicates(groups, strategy=args.keep, dry_run=not args.execute)
        verb = "Deleted" if args.execute else "Would delete"
        print(f"\n{verb} {len(deleted)} duplicate file(s):", file=sys.stderr)
        for path in deleted:
            print(f"  {path}", file=sys.stderr)
        if not args.execute and deleted:
            print("\nRe-run with --execute to actually delete these files.", file=sys.stderr)

    return 0


if __name__ == "__main__":
    sys.exit(main())
