"""Integration: verify Demucs can split a generated audio file into stems.

Run with: pytest tests/test_demucs_integration.py --run-integration
Requires: demucs installed, ffmpeg on PATH, ~830 MB model downloaded on first run.
"""

import subprocess

import pytest

from demucs_track_splitter import split_audio_tracks_demucs


@pytest.mark.integration
def test_demucs_splits_sine_wave(tmp_path):
    sine = tmp_path / "sine.mp3"
    subprocess.run(
        [
            "ffmpeg", "-f", "lavfi",
            "-i", "sine=frequency=440:duration=3",
            "-acodec", "libmp3lame", "-q:a", "5",
            "-y", str(sine),
        ],
        check=True,
        capture_output=True,
    )
    assert sine.exists(), "ffmpeg did not produce sine.mp3"

    ok = split_audio_tracks_demucs(str(sine), log=print)
    assert ok, "split_audio_tracks_demucs returned False"

    split_dir = tmp_path / "split"
    vocals = split_dir / "sine_vocals.mp3"
    accompaniment = split_dir / "sine_accompaniment.mp3"
    assert vocals.exists(), f"Vocals stem not found: {vocals}"
    assert accompaniment.exists(), f"Accompaniment stem not found: {accompaniment}"
    assert vocals.stat().st_size > 0
    assert accompaniment.stat().st_size > 0
