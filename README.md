# YT Karaoke

**All-in-one YouTube downloader and karaoke maker for Mac.**

Paste a YouTube URL (or drop a local video/audio file), and YT Karaoke produces a karaoke video with vocals removed, a guide track with quiet vocals for singers to follow, or both — all from a simple desktop app.

---

## Features

- Download any YouTube video (single video or playlist audio)
- Remove vocals with [Demucs](https://github.com/facebookresearch/demucs) AI stem separation
- Output options: karaoke video, guide video, karaoke MP3, guide MP3
- Batch: queue multiple URLs and local files in one run
- In-app update notifications when a new release is available

---

## Requirements

- macOS 12+ (Apple Silicon or Intel)
- [Homebrew](https://brew.sh) — the installer handles the rest

---

## Install

```bash
curl -fsSL https://raw.githubusercontent.com/BlaineCowen/yt-playlist/master/install.sh | bash
```

Then open **KaraokeGUI** from your Applications folder, or run:

```bash
open -a KaraokeGUI
```

> **Note:** Demucs downloads its AI model (~830 MB) the first time you process a file. This is a one-time download.

---

## Update

When a new version is available, the app shows a banner at the bottom of the window. To update, re-run the installer:

```bash
curl -fsSL https://raw.githubusercontent.com/BlaineCowen/yt-playlist/master/install.sh | bash
```

---

## Usage

1. Paste one or more YouTube URLs (one per line), or click **Add files…** to pick local video/audio files
2. Choose output types (karaoke video, guide video, audio-only, or a mix)
3. Set the **Guide vocal level** — how audible the original vocals should be in the guide track (default 15%)
4. Choose an output folder
5. Click **Start**

Outputs are saved in per-song subfolders under your chosen output folder.

---

## Command-line tools

| Script | What it does |
|---|---|
| `python karaoke_gui.py` | Launch the GUI directly |
| `python create_karaoke_video.py` | Interactive CLI — pick a file from `./Downloads/` |
| `python yt-stems-download.py` | Download audio and split into 4 stems (vocals, bass, drums, other) |
| `python yt-video-download.py` | Download a single YouTube video + MP3 |
| `python yt-playlist-download.py` | Download a full playlist as MP3s |

---

## Development

```bash
git clone https://github.com/BlaineCowen/yt-playlist.git
cd yt-playlist
bash install.sh
```

### Tests

```bash
# Fast unit tests (no network, no GPU required)
.venv/bin/pytest tests/ -v

# Integration tests (requires yt-dlp, ffmpeg, demucs, network)
.venv/bin/pytest tests/ -v --run-integration

# GUI tests (requires display)
.venv/bin/pytest tests/ -v --run-gui
```

### Dependencies

All Python dependencies are declared in `pyproject.toml`. Install with:

```bash
.venv/bin/pip install -e ".[dev]"
```

External dependencies (handled by `install.sh`):
- **ffmpeg** — audio extraction, normalization, muxing
- **Homebrew** — used to install ffmpeg and Python if needed
