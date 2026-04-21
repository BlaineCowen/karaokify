# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

Originally a pytube-based YouTube playlist → MP3 downloader. Has since grown into a karaoke / guide-track generator that takes a YouTube URL or local media file, splits vocals from accompaniment with Demucs, loudnorms the result, and emits a karaoke video (instrumental), a guide video (instrumental + quiet vocals), and/or the corresponding MP3s.

The README still describes only the original playlist downloader (`yt-playlist-download.py`). The current primary surface is the karaoke pipeline and its PySide6 GUI.

## External dependencies (not all in requirements.txt)

`requirements.txt` only lists PySide6 and yt-dlp. Two more are required at runtime and must be installed separately:

- **ffmpeg** on `PATH` (loudnorm, mux, MP3 encode, audio extraction, ffprobe). Assumed at `/opt/homebrew/bin` when launched as a Mac .app.
- **demucs** Python package (`pip install demucs`). Invoked as `python -m demucs --two-stems vocals --mp3 ...` using `sys.executable`, so it must be installed into the same interpreter that runs the GUI/pipeline.

If you add new pipeline features, don't assume demucs is present via `requirements.txt` — `karaoke_pipeline.run_karaoke_job` gates on `check_demucs_installed()` and `shutil.which("ffmpeg")`.

## Commands

```bash
# GUI (primary entry point)
python3 karaoke_gui.py

# CLI: interactive Downloads-folder picker -> karaoke + optional guide
python3 create_karaoke_video.py

# Single YouTube URL -> 4-stem Demucs split (vocals, bass, drums, other)
python3 yt-stems-download.py
python3 yt-stems-download.py -f path/to.mp3   # local file instead

# Legacy single-video download (video + MP3)
python3 yt-video-download.py

# Original playlist downloader (still depends on pytube, which is NOT in requirements.txt)
python3 yt-playlist-download.py

# Install the Mac .app to /Applications pointed at this repo
./install_mac_app.sh
```

No tests, no linter, no build step. There is no `pytest` / `ruff` / `mypy` configured — don't invent commands for them.

## Architecture

### Single choke-point: `karaoke_pipeline.run_karaoke_job`

Every karaoke/guide path (GUI, `create_karaoke_video.py`, future scripts) funnels through `run_karaoke_job(source_path, KaraokeJobOptions, log)` in `karaoke_pipeline.py`. It returns a `JobResult(ok, job_dir, outputs, error)`. If you add a new output type or option, add it here — callers should not reach around this function.

Per-job isolation is load-bearing: the source file is copied into `<output_root>/<sanitized_stem>/` first, then Demucs runs inside that directory and writes to its local `split/`. Batch runs over many inputs would otherwise clobber each other's `split/` folder and `<stem>_original.mp3`. `unique_job_subdir` in `karaoke_gui.py` appends `_2`, `_3`, … to avoid collisions across runs.

Pipeline stages inside `run_karaoke_job`:

1. Copy source into job dir → probe for video stream (`ffprobe`).
2. Produce `<stem>_original.mp3` for Demucs: extract audio from video, copy if already MP3, or transcode.
3. `demucs_track_splitter.split_audio_tracks_demucs` → `split/<stem>_vocals.mp3` + `split/<stem>_accompaniment.mp3`. Demucs dumps into `<stem>_demucs_temp_output/<model>/<stem>/` and the temp parent is cleaned up only on success so failures are inspectable.
4. `loudnorm=I=-16:TP=-1.5:LRA=11` on the accompaniment.
5. Karaoke = normalized accompaniment (muxed back over the original video, or copied out as MP3 if source is audio-only). Guide = `mix_audio_tracks(accomp, vocals, vocal_volume_percent)` which mixes at `guide_vocal_percent/100` then re-normalizes. Video outputs require a video stream in the source; audio-only sources silently fall through to MP3 output.
6. Cleanup of intermediates unless `keep_intermediates=True`.

### Other modules

- `demucs_track_splitter.py` — wraps `python -m demucs`, discovers the model subdirectory dynamically (`htdemucs`, `htdemucs_ft`, etc. — don't hardcode model names), and moves the two stems into `split/` prefixed by the input stem.
- `youtube_download.py` — `download_youtube_video(url, job_dir, log)` uses `yt-dlp`. `canonicalize_youtube_url` strips `list=`, `start_radio`, etc. so URLs like `watch?v=X&list=RD...` target a single video. `yt_dlp_argv0()` prefers the venv's `yt-dlp` binary, then `PATH`, then `python -m yt_dlp` — this matters under the Mac .app where `PATH` is minimal. Download uses `player_client=android` with fallbacks to `ios` and `web` at lower quality.
- `karaoke_gui.py` — PySide6. `Worker` is a `QObject` moved onto a `QThread`; signals are `log_line`, `job_finished(label, ok)`, `all_done`. URLs are processed first (each in its own temp `yt_*` scratch under the output root), then local files. Cancel is cooperative (checked between items, not mid-job).
- `create_karaoke_video.py` — thin wrapper: picks a file from `./Downloads/` and calls `run_karaoke_job`.
- `yt-stems-download.py` — **separate** pipeline. Runs Demucs with all 4 stems (vocals/bass/drums/other), not `--two-stems`. Does not share code with `karaoke_pipeline.py` beyond the pattern. Touch this file when stem count or `Downloads/` layout changes.
- `yt-playlist-download.py`, `yt-video-download.py` — legacy standalone scripts; `yt-playlist-download.py` still imports `pytube` which is not in `requirements.txt`.

### Mac app bundle

`KaraokeGUI.app/Contents/MacOS/KaraokeGUI` is a bash launcher, not a compiled binary. It:
1. Reads `Contents/Resources/repo_path.txt` (written by `install_mac_app.sh`) to find the checkout, or falls back to its parent folder in dev.
2. Prepends `/opt/homebrew/bin` to `PATH` (ffmpeg lookup) and `$REPO/.venv/bin` (yt-dlp + correct Python).
3. Runs `python3 karaoke_gui.py`, logging to `~/Library/Logs/KaraokeGUI.log`.

When debugging "works in terminal, broken from .app," that log and the PATH shim are the first things to check.
