"""Integration: verify yt-dlp can download a real YouTube video.

Run with: pytest tests/test_ytdlp_smoke.py --run-integration
Requires: yt-dlp installed, network access.
"""

import pytest

from youtube_download import download_youtube_video

# Big Buck Bunny — 60 s clip, public domain, reliably available
_TEST_URL = "https://www.youtube.com/watch?v=aqz-KE-bpKQ"


@pytest.mark.integration
def test_ytdlp_downloads_short_clip(tmp_path):
    result = download_youtube_video(_TEST_URL, tmp_path)
    assert result is not None, "download_youtube_video returned None"
    assert result.exists(), f"Downloaded file does not exist: {result}"
    assert result.stat().st_size > 0, "Downloaded file is empty"
