import os

from mp3dedupe.actions import delete_duplicates, move_duplicates, pick_keeper
from mp3dedupe.models import DuplicateGroup, MP3File


def make_real_file(tmp_path, name, content, mtime=None):
    path = tmp_path / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    if mtime is not None:
        os.utime(path, (mtime, mtime))
    return str(path)


def test_pick_keeper_largest(tmp_path):
    a = make_real_file(tmp_path, "a.mp3", b"x" * 100)
    b = make_real_file(tmp_path, "b.mp3", b"x" * 500)
    group = DuplicateGroup(reason="exact-file", files=[MP3File(path=a, size=100), MP3File(path=b, size=500)])
    keeper, others = pick_keeper(group, strategy="largest")
    assert keeper.path == b
    assert [f.path for f in others] == [a]


def test_pick_keeper_highest_bitrate(tmp_path):
    a = make_real_file(tmp_path, "a.mp3", b"x" * 500)
    b = make_real_file(tmp_path, "b.mp3", b"x" * 100)
    group = DuplicateGroup(
        reason="exact-file",
        files=[
            MP3File(path=a, size=500, bitrate=128000),
            MP3File(path=b, size=100, bitrate=320000),
        ],
    )
    keeper, _others = pick_keeper(group, strategy="highest-bitrate")
    assert keeper.path == b


def test_pick_keeper_first(tmp_path):
    a = make_real_file(tmp_path, "a.mp3", b"x" * 100)
    b = make_real_file(tmp_path, "b.mp3", b"x" * 500)
    group = DuplicateGroup(reason="exact-file", files=[MP3File(path=a, size=100), MP3File(path=b, size=500)])
    keeper, _others = pick_keeper(group, strategy="first")
    assert keeper.path == a


def test_pick_keeper_newest(tmp_path):
    a = make_real_file(tmp_path, "a.mp3", b"x" * 100, mtime=1000)
    b = make_real_file(tmp_path, "b.mp3", b"x" * 100, mtime=2000)
    group = DuplicateGroup(reason="exact-file", files=[MP3File(path=a, size=100), MP3File(path=b, size=100)])
    keeper, _others = pick_keeper(group, strategy="newest")
    assert keeper.path == b


def test_move_duplicates_dry_run_does_not_touch_files(tmp_path):
    a = make_real_file(tmp_path, "a.mp3", b"x" * 100)
    b = make_real_file(tmp_path, "b.mp3", b"x" * 500)
    group = DuplicateGroup(reason="exact-file", files=[MP3File(path=a, size=100), MP3File(path=b, size=500)])
    dest = str(tmp_path / "dupes")

    moves = move_duplicates([group], dest, strategy="largest", dry_run=True)

    assert moves == [(a, os.path.join(dest, "a.mp3"))]
    assert os.path.exists(a)  # untouched in dry-run
    assert not os.path.isdir(dest)


def test_move_duplicates_executes_and_keeps_largest(tmp_path):
    a = make_real_file(tmp_path, "a.mp3", b"x" * 100)
    b = make_real_file(tmp_path, "b.mp3", b"x" * 500)
    group = DuplicateGroup(reason="exact-file", files=[MP3File(path=a, size=100), MP3File(path=b, size=500)])
    dest = str(tmp_path / "dupes")

    moves = move_duplicates([group], dest, strategy="largest", dry_run=False)

    assert not os.path.exists(a)  # moved away
    assert os.path.exists(b)  # kept in place
    assert os.path.exists(moves[0][1])


def test_move_duplicates_disambiguates_name_collisions(tmp_path):
    a = make_real_file(tmp_path, "a.mp3", b"x" * 100)
    b = make_real_file(tmp_path, "sub/a.mp3", b"x" * 100)
    dest = tmp_path / "dupes"
    dest.mkdir()
    (dest / "a.mp3").write_bytes(b"existing")

    group = DuplicateGroup(
        reason="exact-file", files=[MP3File(path=a, size=100), MP3File(path=b, size=100)]
    )
    moves = move_duplicates([group], str(dest), strategy="first", dry_run=True)
    # Keeper is "first" == a, so only b should be slated to move, and since
    # "a.mp3" already exists in dest it must get a disambiguated name.
    assert len(moves) == 1
    assert moves[0][1] == str(dest / "a (1).mp3")


def test_delete_duplicates_dry_run_does_not_delete(tmp_path):
    a = make_real_file(tmp_path, "a.mp3", b"x" * 100)
    b = make_real_file(tmp_path, "b.mp3", b"x" * 500)
    group = DuplicateGroup(reason="exact-file", files=[MP3File(path=a, size=100), MP3File(path=b, size=500)])

    deleted = delete_duplicates([group], strategy="largest", dry_run=True)

    assert deleted == [a]
    assert os.path.exists(a)


def test_delete_duplicates_executes(tmp_path):
    a = make_real_file(tmp_path, "a.mp3", b"x" * 100)
    b = make_real_file(tmp_path, "b.mp3", b"x" * 500)
    group = DuplicateGroup(reason="exact-file", files=[MP3File(path=a, size=100), MP3File(path=b, size=500)])

    delete_duplicates([group], strategy="largest", dry_run=False)

    assert not os.path.exists(a)
    assert os.path.exists(b)


def test_move_duplicates_handles_overlapping_groups_without_double_moves(tmp_path):
    # Reproduces a real scan scenario: "a" and "b" are byte-identical (exact
    # group), and "a", "b", "c" all share the same audio (same-audio group).
    # The same physical file ("a") appears in both groups; each file must
    # still get exactly one disposition (kept, or moved exactly once).
    a = make_real_file(tmp_path, "a.mp3", b"x" * 500)
    b = make_real_file(tmp_path, "b.mp3", b"x" * 500)
    c = make_real_file(tmp_path, "c.mp3", b"x" * 100)
    fa, fb, fc = MP3File(path=a, size=500), MP3File(path=b, size=500), MP3File(path=c, size=100)
    groups = [
        DuplicateGroup(reason="exact-file", files=[fa, fb]),
        DuplicateGroup(reason="same-audio", files=[fa, fb, fc]),
    ]

    moves = move_duplicates([groups[0], groups[1]], str(tmp_path / "dupes"), strategy="largest", dry_run=False)

    # Exactly one keeper across the whole merged cluster (the largest: a or b),
    # and every other file moved exactly once -- no file moved twice, and no
    # conflicting keep/remove decisions across the overlapping groups.
    moved_sources = [src for src, _dst in moves]
    assert len(moved_sources) == len(set(moved_sources)) == 2
    kept = {a, b, c} - set(moved_sources)
    assert len(kept) == 1
    assert next(iter(kept)) in {a, b}  # keeper must be one of the two largest files
    for src in moved_sources:
        assert not os.path.exists(src)
