from mp3dedupe.models import DuplicateGroup, MP3File


def test_normalized_title_and_artist_strip_punctuation_and_parens():
    f = MP3File(path="a.mp3", size=100, artist="The Beatles", title="Hey Jude (Remastered 2015)")
    assert f.normalized_title == "hey jude"
    assert f.normalized_artist == "the beatles"


def test_tag_key_none_when_no_title():
    f = MP3File(path="a.mp3", size=100, artist="Someone", title="")
    assert f.tag_key is None


def test_tag_key_combines_artist_and_title():
    f = MP3File(path="a.mp3", size=100, artist="Artist", title="Song")
    assert f.tag_key == "artist::song"


def test_duration_bucket_groups_close_durations():
    f1 = MP3File(path="a.mp3", size=1, duration=180.4)
    f2 = MP3File(path="b.mp3", size=1, duration=181.0)
    assert f1.duration_bucket() == f2.duration_bucket()


def test_duration_bucket_none_when_duration_unknown():
    f = MP3File(path="a.mp3", size=1, duration=None)
    assert f.duration_bucket() is None


def test_wasted_bytes_is_all_but_largest_file():
    group = DuplicateGroup(
        reason="exact-file",
        files=[
            MP3File(path="a.mp3", size=5_000_000),
            MP3File(path="b.mp3", size=3_000_000),
            MP3File(path="c.mp3", size=5_000_000),
        ],
    )
    assert group.wasted_bytes == 3_000_000 + 5_000_000


def test_wasted_bytes_zero_for_singleton_group():
    group = DuplicateGroup(reason="exact-file", files=[MP3File(path="a.mp3", size=100)])
    assert group.wasted_bytes == 0
