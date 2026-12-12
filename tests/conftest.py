"""Shared pytest fixtures: generate small real MP3 files with ffmpeg."""

from __future__ import annotations

import shutil
import subprocess

import pytest

FFMPEG = shutil.which("ffmpeg")

requires_ffmpeg = pytest.mark.skipif(FFMPEG is None, reason="ffmpeg not available")


def make_tone_mp3(path: str, frequency: int = 440, duration: float = 1.0, bitrate: str = "128k") -> None:
    """Render a sine-wave tone to an MP3 file using ffmpeg."""
    subprocess.run(
        [
            FFMPEG,
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency={frequency}:duration={duration}",
            "-codec:a",
            "libmp3lame",
            "-b:a",
            bitrate,
            path,
        ],
        check=True,
    )


def set_tags(path: str, artist: str = "", title: str = "", album: str = "") -> None:
    from mutagen.easyid3 import EasyID3
    from mutagen.id3 import ID3NoHeaderError

    try:
        tags = EasyID3(path)
    except ID3NoHeaderError:
        tags = EasyID3()
        tags.save(path)
        tags = EasyID3(path)
    if artist:
        tags["artist"] = artist
    if title:
        tags["title"] = title
    if album:
        tags["album"] = album
    tags.save(path)


@pytest.fixture
def tone_factory(tmp_path):
    """Returns a function(name, **kwargs) -> path that renders a tone mp3 in tmp_path."""

    def _make(name: str, **kwargs) -> str:
        path = str(tmp_path / name)
        make_tone_mp3(path, **kwargs)
        return path

    return _make
