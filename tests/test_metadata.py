from mp3dedupe.metadata import hash_audio, hash_file, read_tags

from .conftest import requires_ffmpeg, set_tags


@requires_ffmpeg
def test_hash_file_differs_after_retagging_but_hash_audio_stays_same(tone_factory):
    path = tone_factory("tone.mp3", frequency=440, duration=1.0)
    original_file_hash = hash_file(path)
    original_audio_hash = hash_audio(path)

    set_tags(path, artist="Artist A", title="Title A")

    assert hash_file(path) != original_file_hash, "ID3 tag write should change file bytes"
    assert hash_audio(path) == original_audio_hash, "audio hash should ignore tag changes"


@requires_ffmpeg
def test_hash_audio_differs_for_different_audio_content(tone_factory):
    path_a = tone_factory("a.mp3", frequency=440, duration=1.0)
    path_b = tone_factory("b.mp3", frequency=880, duration=1.0)
    assert hash_audio(path_a) != hash_audio(path_b)


@requires_ffmpeg
def test_hash_audio_same_for_byte_identical_copies(tone_factory, tmp_path):
    import shutil

    path_a = tone_factory("a.mp3", frequency=440, duration=1.0)
    path_b = str(tmp_path / "copy.mp3")
    shutil.copyfile(path_a, path_b)
    assert hash_audio(path_a) == hash_audio(path_b)
    assert hash_file(path_a) == hash_file(path_b)


@requires_ffmpeg
def test_read_tags_returns_artist_title_and_duration(tone_factory):
    path = tone_factory("tone.mp3", frequency=440, duration=1.0)
    set_tags(path, artist="My Artist", title="My Title", album="My Album")

    tags = read_tags(path)
    assert tags["artist"] == "My Artist"
    assert tags["title"] == "My Title"
    assert tags["album"] == "My Album"
    assert tags["duration"] is not None and tags["duration"] > 0
    assert tags["bitrate"] is not None and tags["bitrate"] > 0


def test_read_tags_handles_nonexistent_file_gracefully(tmp_path):
    missing = str(tmp_path / "missing.mp3")
    tags = read_tags(missing)
    assert tags["artist"] == ""
    assert tags["duration"] is None
