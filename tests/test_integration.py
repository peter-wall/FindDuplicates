import os
import shutil

from mp3dedupe.duplicates import find_duplicates
from mp3dedupe.scanner import scan

from .conftest import make_tone_mp3, requires_ffmpeg, set_tags


@requires_ffmpeg
def test_end_to_end_scan_detects_all_three_kinds_of_duplicates(tmp_path):
    sub = tmp_path / "artist" / "album"
    sub.mkdir(parents=True)

    # Exact duplicate: byte-for-byte copy in a different subfolder.
    original = str(sub / "song.mp3")
    make_tone_mp3(original, frequency=440, duration=1.0)
    set_tags(original, artist="Artist", title="Song", album="Album")
    exact_copy = str(tmp_path / "song_copy.mp3")
    shutil.copyfile(original, exact_copy)

    # Same audio, different tags (re-tagged rip of the same recording).
    retagged = str(tmp_path / "song_retagged.mp3")
    shutil.copyfile(original, retagged)
    set_tags(retagged, artist="Someone Else", title="Different Title")

    # Same song re-encoded at a different bitrate -> different audio bytes,
    # but same tags and (near) duration.
    reencoded = str(tmp_path / "song_reencoded.mp3")
    make_tone_mp3(reencoded, frequency=440, duration=1.0, bitrate="320k")
    set_tags(reencoded, artist="Artist", title="Song", album="Album")

    # An unrelated track that should not be flagged.
    unrelated = str(tmp_path / "other.mp3")
    make_tone_mp3(unrelated, frequency=880, duration=2.0)
    set_tags(unrelated, artist="Other Artist", title="Other Song")

    files = scan(str(tmp_path))
    assert len(files) == 5
    assert all(f.error is None for f in files)

    groups = find_duplicates(files)
    reasons = {g.reason for g in groups}
    assert reasons == {"exact-file", "same-audio", "same-tags"}

    exact_group = next(g for g in groups if g.reason == "exact-file")
    assert {os.path.basename(f.path) for f in exact_group.files} == {"song.mp3", "song_copy.mp3"}

    audio_group = next(g for g in groups if g.reason == "same-audio")
    assert "song_retagged.mp3" in {os.path.basename(f.path) for f in audio_group.files}

    tags_group = next(g for g in groups if g.reason == "same-tags")
    tags_paths = {os.path.basename(f.path) for f in tags_group.files}
    assert "song_reencoded.mp3" in tags_paths

    all_flagged = {os.path.basename(f.path) for g in groups for f in g.files}
    assert "other.mp3" not in all_flagged


@requires_ffmpeg
def test_scan_finds_files_recursively_in_subfolders(tmp_path):
    (tmp_path / "a" / "b" / "c").mkdir(parents=True)
    make_tone_mp3(str(tmp_path / "top.mp3"), duration=0.5)
    make_tone_mp3(str(tmp_path / "a" / "mid.mp3"), duration=0.5)
    make_tone_mp3(str(tmp_path / "a" / "b" / "c" / "deep.mp3"), duration=0.5)

    files = scan(str(tmp_path))
    names = {os.path.basename(f.path) for f in files}
    assert names == {"top.mp3", "mid.mp3", "deep.mp3"}


def test_scan_raises_for_missing_folder(tmp_path):
    import pytest

    with pytest.raises(NotADirectoryError):
        scan(str(tmp_path / "does_not_exist"))


def test_scan_ignores_non_mp3_files(tmp_path):
    (tmp_path / "notes.txt").write_text("hello")
    (tmp_path / "cover.jpg").write_bytes(b"\xff\xd8\xff")
    files = scan(str(tmp_path))
    assert files == []
