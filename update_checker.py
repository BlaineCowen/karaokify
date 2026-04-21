"""Check GitHub releases for a newer version. No UI dependency."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from typing import Optional

_CACHE_KEY_TIME = "last_update_check_time"
_CACHE_KEY_LATEST = "last_update_check_latest"
_CHECK_INTERVAL = 86400  # 24 hours


def _parse_version(v: str) -> tuple[int, ...]:
    v = v.lstrip("v").strip()
    try:
        return tuple(int(x) for x in v.split("."))
    except ValueError:
        return (0,)


def check_for_update(
    current_version: str,
    repo: str = "BlaineCowen/yt-playlist",
    timeout: float = 3.0,
    settings=None,
) -> tuple[bool, str]:
    """Return (update_available, latest_tag).

    Uses QSettings cache to avoid hitting the API more than once per day.
    Pass a QSettings instance to enable caching; omit for a direct one-shot check.
    Returns (False, '') on any error so the caller never needs to handle exceptions.
    """
    cached_latest: Optional[str] = None

    if settings is not None:
        last_check = float(settings.value(_CACHE_KEY_TIME, 0))
        if time.time() - last_check < _CHECK_INTERVAL:
            cached_latest = settings.value(_CACHE_KEY_LATEST, "")
            if cached_latest:
                update_available = _parse_version(cached_latest) > _parse_version(current_version)
                return update_available, cached_latest

    try:
        url = f"https://api.github.com/repos/{repo}/releases/latest"
        req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode())
        latest_tag = data.get("tag_name", "").strip()
        if not latest_tag:
            return False, ""

        if settings is not None:
            settings.setValue(_CACHE_KEY_TIME, time.time())
            settings.setValue(_CACHE_KEY_LATEST, latest_tag)

        update_available = _parse_version(latest_tag) > _parse_version(current_version)
        return update_available, latest_tag

    except Exception:
        return False, ""


def get_current_version() -> str:
    """Read version from installed package metadata, falling back to pyproject.toml."""
    try:
        from importlib.metadata import version
        return version("yt-karaoke")
    except Exception:
        pass
    try:
        import re
        from pathlib import Path
        text = (Path(__file__).parent / "pyproject.toml").read_text()
        m = re.search(r'^version\s*=\s*"([^"]+)"', text, re.MULTILINE)
        if m:
            return m.group(1)
    except Exception:
        pass
    return "0.0.0"
