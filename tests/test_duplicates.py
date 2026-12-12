from mp3dedupe.duplicates import find_duplicates
from mp3dedupe.models import MP3File


def make(path, size=1000, file_hash=None, audio_hash=None, artist="", title="", duration=None):
    return MP3File(
        path=path,
        size=size,
        file_hash=file_hash,
        audio_hash=audio_hash,
        artist=artist,
        title=title,
        duration=duration,
    )


def test_exact_file_hash_duplicates_detected():
    files = [
        make("a.mp3", file_hash="H1", audio_hash="A1"),
        make("b.mp3", file_hash="H1", audio_hash="A1"),
        make("c.mp3", file_hash="H2", audio_hash="A2"),
    ]
    groups = find_duplicates(files)
    assert len(groups) == 1
    assert groups[0].reason == "exact-file"
    assert {f.path for f in groups[0].files} == {"a.mp3", "b.mp3"}


def test_same_audio_different_tags_detected_when_file_hash_differs():
    files = [
        make("a.mp3", file_hash="H1", audio_hash="SAME"),
        make("b.mp3", file_hash="H2", audio_hash="SAME"),
    ]
    groups = find_duplicates(files)
    assert len(groups) == 1
    assert groups[0].reason == "same-audio"


def test_exact_group_not_redundantly_reported_as_audio_group():
    # a & b are byte-identical and share no audio-hash match with anything else:
    # the audio-level group would have the exact same members, so it should
    # be skipped as redundant, leaving only the exact-file group.
    files = [
        make("a.mp3", file_hash="H1", audio_hash="SAME"),
        make("b.mp3", file_hash="H1", audio_hash="SAME"),
    ]
    groups = find_duplicates(files)
    assert len(groups) == 1
    assert groups[0].reason == "exact-file"


def test_audio_group_reported_when_it_adds_a_new_member_beyond_exact_pair():
    # a & b are byte-identical; c shares the same audio but different file
    # bytes/tags, so the audio-level grouping {a, b, c} is strictly bigger
    # than the exact-level grouping {a, b} and carries new information.
    files = [
        make("a.mp3", file_hash="H1", audio_hash="SAME"),
        make("b.mp3", file_hash="H1", audio_hash="SAME"),
        make("c.mp3", file_hash="H2", audio_hash="SAME"),
    ]
    groups = find_duplicates(files)
    reasons = {g.reason for g in groups}
    assert reasons == {"exact-file", "same-audio"}
    exact_group = next(g for g in groups if g.reason == "exact-file")
    audio_group = next(g for g in groups if g.reason == "same-audio")
    assert {f.path for f in exact_group.files} == {"a.mp3", "b.mp3"}
    assert {f.path for f in audio_group.files} == {"a.mp3", "b.mp3", "c.mp3"}


def test_same_tags_duplicates_detected_with_close_duration():
    files = [
        make("a.mp3", file_hash="H1", audio_hash="A1", artist="Artist", title="Song", duration=180.0),
        make("b.mp3", file_hash="H2", audio_hash="A2", artist="Artist", title="Song", duration=181.0),
    ]
    groups = find_duplicates(files, duration_tolerance=2.0)
    assert len(groups) == 1
    assert groups[0].reason == "same-tags"


def test_same_tags_not_duplicates_when_duration_differs_too_much():
    files = [
        make("a.mp3", file_hash="H1", audio_hash="A1", artist="Artist", title="Song", duration=120.0),
        make("b.mp3", file_hash="H2", audio_hash="A2", artist="Artist", title="Song", duration=240.0),
    ]
    groups = find_duplicates(files, duration_tolerance=2.0)
    assert groups == []


def test_same_tags_not_duplicates_when_duration_unknown():
    files = [
        make("a.mp3", file_hash="H1", audio_hash="A1", artist="Artist", title="Song", duration=None),
        make("b.mp3", file_hash="H2", audio_hash="A2", artist="Artist", title="Song", duration=None),
    ]
    groups = find_duplicates(files)
    assert groups == []


def test_no_tags_means_no_tag_based_grouping():
    files = [
        make("a.mp3", file_hash="H1", audio_hash="A1", artist="", title="", duration=180.0),
        make("b.mp3", file_hash="H2", audio_hash="A2", artist="", title="", duration=180.0),
    ]
    groups = find_duplicates(files)
    assert groups == []


def test_files_with_errors_are_ignored():
    files = [
        MP3File(path="a.mp3", size=100, file_hash="H1", error="could not read"),
        MP3File(path="b.mp3", size=100, file_hash="H1"),
    ]
    groups = find_duplicates(files)
    assert groups == []


def test_unique_files_produce_no_groups():
    files = [
        make("a.mp3", file_hash="H1", audio_hash="A1"),
        make("b.mp3", file_hash="H2", audio_hash="A2"),
    ]
    assert find_duplicates(files) == []


def test_merge_overlapping_groups_collapses_shared_files_into_one_cluster():
    from mp3dedupe.duplicates import merge_overlapping_groups
    from mp3dedupe.models import DuplicateGroup

    a = make("a.mp3", file_hash="H1", audio_hash="SAME")
    b = make("b.mp3", file_hash="H1", audio_hash="SAME")
    c = make("c.mp3", file_hash="H2", audio_hash="SAME")
    groups = [
        DuplicateGroup(reason="exact-file", files=[a, b]),
        DuplicateGroup(reason="same-audio", files=[a, b, c]),
    ]
    components = merge_overlapping_groups(groups)
    assert len(components) == 1
    assert {f.path for f in components[0]} == {"a.mp3", "b.mp3", "c.mp3"}


def test_merge_overlapping_groups_keeps_disjoint_clusters_separate():
    from mp3dedupe.duplicates import merge_overlapping_groups
    from mp3dedupe.models import DuplicateGroup

    a = make("a.mp3", file_hash="H1")
    b = make("b.mp3", file_hash="H1")
    c = make("c.mp3", file_hash="H2")
    d = make("d.mp3", file_hash="H2")
    groups = [
        DuplicateGroup(reason="exact-file", files=[a, b]),
        DuplicateGroup(reason="exact-file", files=[c, d]),
    ]
    components = merge_overlapping_groups(groups)
    assert len(components) == 2
    path_sets = {frozenset(f.path for f in comp) for comp in components}
    assert path_sets == {frozenset({"a.mp3", "b.mp3"}), frozenset({"c.mp3", "d.mp3"})}
