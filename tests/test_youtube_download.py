"""Unit tests for youtube_download.py — no network required."""

import shutil
import sys
from pathlib import Path
from unittest.mock import patch

from youtube_download import canonicalize_youtube_url, yt_dlp_argv0


# ── canonicalize_youtube_url ──────────────────────────────────────────────────

VIDEO_ID = "dQw4w9WgXcW"
CANONICAL = f"https://www.youtube.com/watch?v={VIDEO_ID}"


def test_canon_plain_watch():
    url = f"https://www.youtube.com/watch?v={VIDEO_ID}"
    assert canonicalize_youtube_url(url) == CANONICAL


def test_canon_strips_playlist_params():
    url = f"https://www.youtube.com/watch?v={VIDEO_ID}&list=RD{VIDEO_ID}&start_radio=1"
    assert canonicalize_youtube_url(url) == CANONICAL


def test_canon_strips_index_param():
    url = f"https://www.youtube.com/watch?v={VIDEO_ID}&list=PLsomelist&index=3"
    assert canonicalize_youtube_url(url) == CANONICAL


def test_canon_youtu_be():
    url = f"https://youtu.be/{VIDEO_ID}"
    assert canonicalize_youtube_url(url) == CANONICAL


def test_canon_youtu_be_with_params():
    url = f"https://youtu.be/{VIDEO_ID}?si=sometrackingparam&t=10"
    assert canonicalize_youtube_url(url) == CANONICAL


def test_canon_shorts():
    url = f"https://www.youtube.com/shorts/{VIDEO_ID}"
    assert canonicalize_youtube_url(url) == CANONICAL


def test_canon_live():
    url = f"https://www.youtube.com/live/{VIDEO_ID}"
    assert canonicalize_youtube_url(url) == CANONICAL


def test_canon_embed():
    url = f"https://www.youtube.com/embed/{VIDEO_ID}"
    assert canonicalize_youtube_url(url) == CANONICAL


def test_canon_empty():
    assert canonicalize_youtube_url("") == ""


def test_canon_whitespace_only():
    assert canonicalize_youtube_url("   ") == ""


def test_canon_non_youtube_unchanged():
    url = "https://vimeo.com/123456789"
    assert canonicalize_youtube_url(url) == url


def test_canon_non_youtube_unchanged_other():
    url = "https://example.com/video.mp4"
    assert canonicalize_youtube_url(url) == url


# ── yt_dlp_argv0 ──────────────────────────────────────────────────────────────

def test_yt_dlp_argv0_bundled(tmp_path, monkeypatch):
    # Simulate having a bundled yt-dlp in the venv bin dir next to the Python executable
    fake_bin = tmp_path / "yt-dlp"
    fake_bin.write_text("#!/bin/sh\n")
    fake_bin.chmod(0o755)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "python3"))
    result = yt_dlp_argv0()
    assert result == [str(fake_bin)]


def test_yt_dlp_argv0_system(tmp_path, monkeypatch):
    # No bundled binary; falls back to system yt-dlp on PATH
    monkeypatch.setattr(sys, "executable", str(tmp_path / "nonexistent" / "python3"))
    monkeypatch.setattr(shutil, "which", lambda cmd: "/usr/local/bin/yt-dlp" if cmd == "yt-dlp" else None)
    result = yt_dlp_argv0()
    assert result == ["yt-dlp"]


def test_yt_dlp_argv0_fallback_to_module(tmp_path, monkeypatch):
    # No bundled binary, not on PATH — falls back to python -m yt_dlp
    monkeypatch.setattr(sys, "executable", str(tmp_path / "nonexistent" / "python3"))
    monkeypatch.setattr(shutil, "which", lambda cmd: None)
    result = yt_dlp_argv0()
    assert result == [sys.executable, "-m", "yt_dlp"]
