"""Unit tests for karaoke_pipeline.py — no network, no ffmpeg, no demucs required."""

import shutil
from pathlib import Path
from unittest.mock import patch

import pytest

from karaoke_pipeline import (
    JobResult,
    KaraokeJobOptions,
    run_karaoke_job,
    sanitize_job_slug,
)


# ── sanitize_job_slug ─────────────────────────────────────────────────────────

def test_sanitize_slug_normal():
    result = sanitize_job_slug("My Song (2024)")
    assert result == "My Song (2024)"


def test_sanitize_slug_special_chars():
    result = sanitize_job_slug("Song 🎵 feat. Artist")
    assert "/" not in result
    assert "\\" not in result
    assert len(result) > 0


def test_sanitize_slug_empty():
    assert sanitize_job_slug("") == "job"
    assert sanitize_job_slug("   ") == "job"
    assert sanitize_job_slug("...") == "job"


def test_sanitize_slug_truncation():
    long_name = "a" * 200
    result = sanitize_job_slug(long_name)
    assert len(result) <= 120


def test_sanitize_slug_preserves_safe_chars():
    result = sanitize_job_slug("hello-world_2024 (v2) [remix]")
    assert result == "hello-world_2024 (v2) [remix]"


# ── run_karaoke_job error paths ───────────────────────────────────────────────

def test_run_job_missing_source(tmp_path):
    opts = KaraokeJobOptions(output_root=tmp_path, output_karaoke_video=True)
    result = run_karaoke_job(tmp_path / "nonexistent.mp4", opts)
    assert isinstance(result, JobResult)
    assert result.ok is False
    assert result.error is not None


def test_run_job_no_outputs_selected(tmp_path):
    # Create a dummy source file so we get past the "file not found" check
    source = tmp_path / "song.mp3"
    source.write_bytes(b"\x00" * 100)
    opts = KaraokeJobOptions(
        output_root=tmp_path,
        output_karaoke_video=False,
        output_guide_video=False,
        output_karaoke_audio=False,
        output_guide_audio=False,
    )
    result = run_karaoke_job(source, opts)
    assert result.ok is False
    assert result.error is not None


def test_run_job_ffmpeg_missing(tmp_path, monkeypatch):
    source = tmp_path / "song.mp3"
    source.write_bytes(b"\x00" * 100)
    opts = KaraokeJobOptions(output_root=tmp_path, output_karaoke_video=True)
    monkeypatch.setattr(shutil, "which", lambda cmd: None)
    result = run_karaoke_job(source, opts)
    assert result.ok is False
    assert "ffmpeg" in (result.error or "").lower()


def test_run_job_demucs_check_fails(tmp_path, monkeypatch):
    source = tmp_path / "song.mp3"
    source.write_bytes(b"\x00" * 100)
    opts = KaraokeJobOptions(output_root=tmp_path, output_karaoke_video=True)
    monkeypatch.setattr(shutil, "which", lambda cmd: "/usr/bin/ffmpeg" if cmd == "ffmpeg" else None)
    with patch("karaoke_pipeline.check_demucs_installed", return_value=False):
        result = run_karaoke_job(source, opts)
    assert result.ok is False
    assert result.error is not None


# ── KaraokeJobOptions defaults ────────────────────────────────────────────────

def test_job_options_defaults(tmp_path):
    opts = KaraokeJobOptions(output_root=tmp_path)
    assert opts.output_karaoke_video is True
    assert opts.output_guide_video is False
    assert opts.output_karaoke_audio is False
    assert opts.output_guide_audio is False
    assert opts.guide_vocal_percent == 15
    assert opts.keep_intermediates is False
    assert opts.job_subdir is None
