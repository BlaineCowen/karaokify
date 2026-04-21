"""
Download a YouTube video as audio (or use a local file) and split into stems
(vocals, bass, drums, other) using Demucs. Creates a folder per song under Downloads.

Usage:
  python yt-stems-download.py                    # prompt for YouTube URL
  python yt-stems-download.py --file path/to.mp3  # use local audio file
  python yt-stems-download.py -f path/to.mp3     # same

Stems: vocals, bass, drums, other (Demucs does not separate guitar; it's included in "other").
"""

import argparse
import os
import re
import shutil
import subprocess
import sys

def sanitize_folder_name(name):
    """Make a string safe for use as a folder name."""
    name = name.strip()
    name = re.sub(r'[<>:"/\\|?*]', "", name)
    name = re.sub(r"\s+", " ", name)
    return name[:200].strip() or "untitled"

def get_video_title(video_url):
    """Get video title from YouTube URL using yt-dlp."""
    cmd = [
        "yt-dlp",
        "--get-title",
        "--no-warnings",
        "--no-playlist",
        video_url,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if result.returncode != 0 or not result.stdout.strip():
        return None
    return result.stdout.strip()

def download_audio_to_folder(video_url, song_folder):
    """Download audio only from YouTube into song_folder. Returns path to audio file or None."""
    os.makedirs(song_folder, exist_ok=True)
    template = os.path.join(song_folder, "%(title)s.%(ext)s")
    cmd = [
        "yt-dlp",
        "-x",
        "--audio-format", "mp3",
        "--audio-quality", "0",
        "--no-warnings",
        "--no-playlist",  # Only this video, not the whole playlist
        "--fragment-retries", "50",
        "--retries", "10",
        "--extractor-args", "youtube:player_client=android",
        "-o", template,
        video_url,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        print("Download failed:")
        print(result.stderr[-2000:] if result.stderr else result.stdout[-2000:])
        return None
    # Find the downloaded file
    for f in os.listdir(song_folder):
        if f.endswith(".mp3"):
            return os.path.join(song_folder, f)
    return None

def run_demucs_four_stems(input_audio_path, output_parent_dir):
    """
    Run Demucs for 4 stems (no --two-stems). Puts stems in output_parent_dir.
    Returns (success, list of (stem_name, path)) e.g. [('vocals', path), ...].
    """
    input_abs = os.path.abspath(input_audio_path)
    input_dir = os.path.dirname(input_abs)
    input_basename = os.path.splitext(os.path.basename(input_abs))[0]
    temp_out = os.path.join(output_parent_dir, "_demucs_temp")
    if os.path.exists(temp_out):
        shutil.rmtree(temp_out)
    os.makedirs(temp_out, exist_ok=True)

    cmd = [
        sys.executable,
        "-m", "demucs",
        "--mp3",
        "-o", temp_out,
        input_abs,
    ]
    print("Running Demucs (4 stems: vocals, bass, drums, other)...")
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        print("Demucs failed:")
        print(proc.stderr[-1500:] if proc.stderr else proc.stdout[-1500:])
        return False, []

    # Find model dir (htdemucs, htdemucs_ft, etc.)
    model_dir = None
    for item in os.listdir(temp_out):
        path = os.path.join(temp_out, item)
        if os.path.isdir(path):
            track_dir = os.path.join(path, input_basename)
            if os.path.isdir(track_dir):
                model_dir = path
                break
    if not model_dir:
        print("Could not find Demucs output directory under", temp_out)
        return False, []

    track_dir = os.path.join(model_dir, input_basename)
    stem_names = ["vocals", "bass", "drums", "other"]
    results = []
    for name in stem_names:
        src = os.path.join(track_dir, f"{name}.mp3")
        if os.path.isfile(src):
            dest = os.path.join(output_parent_dir, f"{name}.mp3")
            shutil.copy2(src, dest)
            results.append((name, dest))
        else:
            print(f"Warning: stem not found: {src}")
    try:
        shutil.rmtree(temp_out)
    except OSError as e:
        print(f"Warning: could not remove temp dir: {e}")
    return True, results

def main():
    parser = argparse.ArgumentParser(
        description="Split a YouTube video or local audio file into stems (vocals, bass, drums, other)."
    )
    parser.add_argument(
        "-f", "--file",
        metavar="PATH",
        help="Use this local audio file instead of downloading from YouTube",
    )
    args = parser.parse_args()

    use_local_file = bool(args.file)

    if not use_local_file:
        if shutil.which("yt-dlp") is None:
            print("ERROR: yt-dlp not found. Install with: pip install yt-dlp")
            sys.exit(1)
    if shutil.which("ffmpeg") is None:
        print("ERROR: ffmpeg not found. Install ffmpeg and ensure it's in PATH.")
        sys.exit(1)
    try:
        subprocess.run(
            [sys.executable, "-c", "import demucs; print(demucs.__version__)"],
            capture_output=True, check=True,
        )
    except (subprocess.CalledProcessError, FileNotFoundError):
        print("ERROR: Demucs not found. Install with: pip install demucs")
        sys.exit(1)

    downloads_root = os.path.abspath("./Downloads")

    if use_local_file:
        audio_path = os.path.abspath(args.file)
        if not os.path.isfile(audio_path):
            print(f"ERROR: File not found: {audio_path}")
            sys.exit(1)
        # Folder name from filename (no extension)
        base_name = os.path.splitext(os.path.basename(audio_path))[0]
        folder_name = sanitize_folder_name(base_name)
        song_folder = os.path.join(downloads_root, folder_name)
        os.makedirs(song_folder, exist_ok=True)
        print(f"Using local file: {audio_path}")
        print(f"Song folder: {song_folder}")
    else:
        video_url = input("YouTube URL: ").strip()
        if not video_url:
            print("No URL provided.")
            sys.exit(1)
        print("Getting video title...")
        title = get_video_title(video_url)
        if not title:
            print("Could not get video title. Using 'untitled'.")
            title = "untitled"
        folder_name = sanitize_folder_name(title)
        song_folder = os.path.join(downloads_root, folder_name)
        print(f"Song folder: {song_folder}")
        audio_path = download_audio_to_folder(video_url, song_folder)
        if not audio_path:
            print("Download failed.")
            sys.exit(1)
        print(f"Downloaded: {os.path.basename(audio_path)}")

    ok, stems = run_demucs_four_stems(audio_path, song_folder)
    if not ok or not stems:
        print("Stem separation failed.")
        sys.exit(1)
    print("Stems saved in:", song_folder)
    for name, path in stems:
        print(f"  - {name}: {os.path.basename(path)}")
    print("Done. (Note: 'other' includes guitar, keys, synths, etc.)")

if __name__ == "__main__":
    main()
