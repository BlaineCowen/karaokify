"""Download a single YouTube video into a job directory (yt-dlp)."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Callable, Optional
from urllib.parse import parse_qs, urlparse

LogFn = Optional[Callable[[str], None]]

VIDEO_EXTENSIONS = {".mp4", ".mkv", ".webm", ".mov", ".m4v"}


def canonicalize_youtube_url(url: str) -> str:
    """
    Strip playlist / mix / radio query args so yt-dlp targets one video.

    e.g. watch?v=VIDEO&list=RD...&start_radio=1 -> https://www.youtube.com/watch?v=VIDEO
    """
    raw = url.strip()
    if not raw:
        return raw
    parsed = urlparse(raw)
    host = (parsed.netloc or "").lower()

    if "youtu.be" in host:
        vid = parsed.path.strip("/").split("/")[0]
        vid = vid.split("?")[0] if vid else ""
        if re.fullmatch(r"[A-Za-z0-9_-]{11}", vid or ""):
            return f"https://www.youtube.com/watch?v={vid}"
        return raw

    if "youtube.com" in host or "youtube-nocookie.com" in host:
        path = parsed.path or ""
        if path == "/watch" or path.startswith("/watch"):
            qs = parse_qs(parsed.query)
            v_list = qs.get("v", [])
            v = v_list[0] if v_list else ""
            if v and re.fullmatch(r"[A-Za-z0-9_-]{11}", v):
                return f"https://www.youtube.com/watch?v={v}"
        m = re.match(r"/(?:shorts|live|embed)/([A-Za-z0-9_-]{11})", path)
        if m:
            return f"https://www.youtube.com/watch?v={m.group(1)}"
        m = re.match(r"/v/([A-Za-z0-9_-]{11})", path)
        if m:
            return f"https://www.youtube.com/watch?v={m.group(1)}"

    return raw


def yt_dlp_argv0() -> list[str]:
    """
    How to invoke yt-dlp when launched from a .app (minimal PATH): prefer this
    interpreter's venv ``yt-dlp`` binary, else PATH, else ``python -m yt_dlp``.
    """
    bindir = Path(sys.executable).resolve().parent
    bundled = bindir / "yt-dlp"
    if bundled.is_file():
        return [str(bundled)]
    if shutil.which("yt-dlp"):
        return ["yt-dlp"]
    return [sys.executable, "-m", "yt_dlp"]


def download_youtube_video(
    url: str,
    job_dir: Path,
    log: LogFn = None,
) -> Optional[Path]:
    """
    Download one video into ``job_dir`` using the same strategy as yt-video-download.py.
    Returns path to the merged video file, or None on failure.
    """
    log_fn = log or print
    ytdlp = yt_dlp_argv0()
    ver = subprocess.run(
        ytdlp + ["--version"],
        capture_output=True,
        text=True,
        check=False,
    )
    if ver.returncode != 0:
        log_fn("ERROR: yt-dlp is not available.")
        log_fn(f"Tried: {ytdlp!r} --version")
        log_fn((ver.stderr or ver.stdout or "").strip() or "(no output)")
        log_fn("Fix: use the project venv and run: python3 -m pip install -r requirements.txt")
        return None
    log_fn(f"yt-dlp: {ver.stdout.strip() if ver.stdout else 'ok'} ({ytdlp[0]})")

    clean_url = canonicalize_youtube_url(url)
    if clean_url != url.strip():
        log_fn(f"Using single-video URL (playlist/radio params stripped):\n{clean_url}")
    url = clean_url

    job_dir = job_dir.resolve()
    job_dir.mkdir(parents=True, exist_ok=True)
    before = {p.resolve() for p in job_dir.iterdir() if p.is_file()}

    out_tmpl = str(job_dir / "%(title)s.%(ext)s")

    def base_cmd() -> list[str]:
        return [
            *ytdlp,
            "--fragment-retries",
            "50",
            "--retries",
            "10",
            "--file-access-retries",
            "10",
            "--sleep-requests",
            "1",
            "--sleep-interval",
            "1",
            "--extractor-args",
            "youtube:player_client=android",
            "--no-playlist",
            "-o",
            out_tmpl,
            "--no-warnings",
        ]

    primary = base_cmd() + [
        "-f",
        "bestvideo*+bestaudio/best",
        "--merge-output-format",
        "mp4",
        "--embed-thumbnail",
        url,
    ]
    log_fn("Downloading with yt-dlp (best video+audio)...")
    r = subprocess.run(primary, capture_output=True, text=True, check=False)

    if r.returncode != 0:
        log_fn("First attempt failed; trying fallback clients / simpler format...")
        clients = ["android", "ios", "web"]
        for client in clients:
            fallback = base_cmd() + [
                "-f",
                "best[height<=720]/best",
                "--merge-output-format",
                "mp4",
                "--embed-thumbnail",
                "--sleep-requests",
                "2",
                "--extractor-args",
                f"youtube:player_client={client}",
                url,
            ]
            log_fn(f"Trying player_client={client}...")
            r = subprocess.run(fallback, capture_output=True, text=True, check=False)
            if r.returncode == 0:
                break
        else:
            log_fn("yt-dlp failed after all methods.")
            err = (r.stderr or "").strip().split("\n")
            out = (r.stdout or "").strip().split("\n")
            if err and err[0]:
                log_fn("stderr (last 40 lines):")
                log_fn("\n".join(err[-40:]))
            if out and out[0]:
                log_fn("stdout (last 20 lines):")
                log_fn("\n".join(out[-20:]))
            return None

    after = {p.resolve() for p in job_dir.iterdir() if p.is_file()}
    new_files = sorted(after - before, key=lambda p: p.stat().st_mtime, reverse=True)
    for p in new_files:
        if p.suffix.lower() in VIDEO_EXTENSIONS and p.stat().st_size > 0:
            log_fn(f"Downloaded: {p.name}")
            return p

    log_fn("yt-dlp reported success but no new video file was found in the job folder.")
    return None
