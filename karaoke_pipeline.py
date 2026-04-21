"""Karaoke / guide track pipeline: Demucs split, loudnorm, ffmpeg remux or audio export."""

from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

from demucs_track_splitter import check_demucs_installed, split_audio_tracks_demucs

LogFn = Callable[[str], None]


def _default_log(msg: str) -> None:
    print(msg)


def sanitize_job_slug(name: str, max_len: int = 120) -> str:
    """Filesystem-safe single path segment."""
    s = re.sub(r'[^\w\- .()[\]]+', "_", name, flags=re.UNICODE)
    s = s.strip(" .")
    if not s:
        s = "job"
    return s[:max_len]


def media_has_video(path: Path) -> bool:
    """True if ffprobe finds a video stream."""
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-show_entries",
        "stream=codec_type",
        "-of",
        "csv=p=0",
        str(path),
    ]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, check=False)
    except FileNotFoundError:
        return False
    out = (r.stdout or "").strip()
    return bool(out)


def extract_audio_from_video(video_path: Path, output_audio_path: Path, log: LogFn) -> bool:
    ffmpeg_command = [
        "ffmpeg",
        "-i",
        str(video_path),
        "-vn",
        "-acodec",
        "libmp3lame",
        "-q:a",
        "0",
        "-y",
        str(output_audio_path),
    ]
    log("Extracting audio from video...")
    process = subprocess.run(ffmpeg_command, capture_output=True, text=True, check=False)
    if process.returncode != 0:
        log(f"Error extracting audio: {process.stderr}")
        return False
    return True


def normalize_audio(input_path: Path, output_path: Path, log: LogFn) -> bool:
    ffmpeg_command = [
        "ffmpeg",
        "-i",
        str(input_path),
        "-af",
        "loudnorm=I=-16:TP=-1.5:LRA=11",
        "-acodec",
        "libmp3lame",
        "-q:a",
        "0",
        "-y",
        str(output_path),
    ]
    process = subprocess.run(ffmpeg_command, capture_output=True, text=True, check=False)
    if process.returncode != 0:
        log(f"Error normalizing audio: {process.stderr}")
        return False
    return True


def mix_audio_tracks(
    accompaniment_path: Path,
    vocals_path: Path,
    output_path: Path,
    log: LogFn,
    vocal_volume_percent: int = 15,
) -> bool:
    vocal_volume = vocal_volume_percent / 100.0
    temp_mixed = output_path.with_suffix(output_path.suffix + ".temp_mixed.mp3")
    ffmpeg_command = [
        "ffmpeg",
        "-i",
        str(accompaniment_path),
        "-i",
        str(vocals_path),
        "-filter_complex",
        f"[1:a]volume={vocal_volume}[v];[0:a][v]amix=inputs=2:duration=first:dropout_transition=2[a]",
        "-map",
        "[a]",
        "-acodec",
        "libmp3lame",
        "-q:a",
        "0",
        "-y",
        str(temp_mixed),
    ]
    log(f"Mixing audio tracks (vocals at {vocal_volume_percent}%)...")
    process = subprocess.run(ffmpeg_command, capture_output=True, text=True, check=False)
    if process.returncode != 0:
        log(f"Error mixing audio: {process.stderr}")
        if temp_mixed.exists():
            temp_mixed.unlink(missing_ok=True)
        return False
    log("Normalizing mixed audio...")
    if not normalize_audio(temp_mixed, output_path, log):
        if temp_mixed.exists():
            temp_mixed.unlink(missing_ok=True)
        return False
    if temp_mixed.exists():
        temp_mixed.unlink(missing_ok=True)
    return True


def replace_video_audio(
    video_path: Path, audio_path: Path, output_video_path: Path, log: LogFn
) -> bool:
    ffmpeg_command = [
        "ffmpeg",
        "-i",
        str(video_path),
        "-i",
        str(audio_path),
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-shortest",
        "-y",
        str(output_video_path),
    ]
    log("Replacing audio in video...")
    process = subprocess.run(ffmpeg_command, capture_output=True, text=True, check=False)
    if process.returncode != 0:
        log(f"Error replacing audio: {process.stderr}")
        return False
    return True


def audio_to_mp3(source: Path, output_mp3: Path, log: LogFn) -> bool:
    """Convert any audio file to MP3 for Demucs input."""
    cmd = [
        "ffmpeg",
        "-i",
        str(source),
        "-acodec",
        "libmp3lame",
        "-q:a",
        "0",
        "-y",
        str(output_mp3),
    ]
    log(f"Converting audio to MP3 for processing: {source.name}")
    r = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if r.returncode != 0:
        log(f"Error converting to MP3: {r.stderr}")
        return False
    return True


@dataclass
class KaraokeJobOptions:
    output_root: Path
    output_karaoke_video: bool = True
    output_guide_video: bool = False
    output_karaoke_audio: bool = False
    output_guide_audio: bool = False
    guide_vocal_percent: int = 15
    keep_intermediates: bool = False
    # If set, subdirectory under output_root; else derived from source filename.
    job_subdir: Optional[str] = None


@dataclass
class JobResult:
    ok: bool
    job_dir: Path
    outputs: list[Path] = field(default_factory=list)
    error: Optional[str] = None


def run_karaoke_job(
    source_path: Path,
    options: KaraokeJobOptions,
    log: Optional[LogFn] = None,
) -> JobResult:
    """
    Run full karaoke/guide pipeline in ``options.output_root / job_subdir``.

    ``source_path`` is copied into the job directory first so batch jobs never
    collide on ``split/`` or stem names.
    """
    log_fn = log or _default_log
    source_path = source_path.resolve()

    if not source_path.is_file():
        return JobResult(False, Path(), [], f"Source not found: {source_path}")

    if shutil.which("ffmpeg") is None:
        return JobResult(False, Path(), [], "ffmpeg not found in PATH.")

    if not check_demucs_installed(log=log_fn):
        return JobResult(False, Path(), [], "Demucs check failed.")

    if not any(
        [
            options.output_karaoke_video,
            options.output_guide_video,
            options.output_karaoke_audio,
            options.output_guide_audio,
        ]
    ):
        return JobResult(False, Path(), [], "No outputs selected.")

    work_stem = sanitize_job_slug(source_path.stem)
    subdir = options.job_subdir or work_stem
    subdir = sanitize_job_slug(subdir)
    job_dir = (options.output_root / subdir).resolve()
    job_dir.mkdir(parents=True, exist_ok=True)

    orig_ext = source_path.suffix.lower()
    local_source = job_dir / f"{work_stem}_source{source_path.suffix}"
    shutil.copy2(source_path, local_source)
    has_video = media_has_video(local_source)

    demucs_input = job_dir / f"{work_stem}_original.mp3"
    outputs: list[Path] = []

    try:
        if has_video:
            if not extract_audio_from_video(local_source, demucs_input, log_fn):
                return JobResult(False, job_dir, [], "Audio extraction failed.")
        else:
            if orig_ext == ".mp3":
                shutil.copy2(local_source, demucs_input)
            else:
                if not audio_to_mp3(local_source, demucs_input, log_fn):
                    return JobResult(False, job_dir, [], "Could not prepare MP3 for Demucs.")

        log_fn("Splitting audio with Demucs...")
        if not split_audio_tracks_demucs(str(demucs_input), log=log_fn):
            return JobResult(False, job_dir, [], "Demucs split failed.")

        split_dir = job_dir / "split"
        stem_for_split = f"{work_stem}_original"
        accompaniment_path = split_dir / f"{stem_for_split}_accompaniment.mp3"
        vocals_path = split_dir / f"{stem_for_split}_vocals.mp3"

        if not accompaniment_path.is_file() or not vocals_path.is_file():
            return JobResult(
                False,
                job_dir,
                [],
                f"Missing stems: {accompaniment_path} / {vocals_path}",
            )

        normalized_accompaniment = job_dir / f"{work_stem}_accompaniment_normalized.mp3"
        log_fn("Normalizing accompaniment...")
        if not normalize_audio(accompaniment_path, normalized_accompaniment, log_fn):
            return JobResult(False, job_dir, [], "Loudnorm failed on accompaniment.")

        want_karaoke_audio = options.output_karaoke_audio or (
            options.output_karaoke_video and not has_video
        )
        want_guide_audio = options.output_guide_audio or (
            options.output_guide_video and not has_video
        )

        if options.output_karaoke_video and not has_video:
            log_fn("Skipping karaoke video (no video stream); use karaoke audio or a video file.")

        if options.output_guide_video and not has_video:
            log_fn("Skipping guide video (no video stream); use guide audio or a video file.")

        if options.output_karaoke_video and has_video:
            karaoke_out = job_dir / f"{work_stem}_karaoke.mp4"
            log_fn(f"Creating karaoke video: {karaoke_out.name}")
            if not replace_video_audio(
                local_source, normalized_accompaniment, karaoke_out, log_fn
            ):
                return JobResult(False, job_dir, [], "Karaoke video mux failed.")
            outputs.append(karaoke_out)

        if want_karaoke_audio:
            karaoke_mp3 = job_dir / f"{work_stem}_karaoke.mp3"
            shutil.copy2(normalized_accompaniment, karaoke_mp3)
            outputs.append(karaoke_mp3)

        guide_mp3_path: Optional[Path] = None
        if options.output_guide_video or want_guide_audio:
            guide_mp3_path = job_dir / f"{work_stem}_guide.mp3"
            log_fn(
                f"Creating guide mix ({options.guide_vocal_percent}% vocals): {guide_mp3_path.name}"
            )
            if not mix_audio_tracks(
                accompaniment_path,
                vocals_path,
                guide_mp3_path,
                log_fn,
                vocal_volume_percent=options.guide_vocal_percent,
            ):
                return JobResult(False, job_dir, [], "Guide mix failed.")

        if options.output_guide_video and has_video and guide_mp3_path:
            guide_out = job_dir / f"{work_stem}_guide.mp4"
            log_fn(f"Creating guide video: {guide_out.name}")
            if not replace_video_audio(local_source, guide_mp3_path, guide_out, log_fn):
                return JobResult(False, job_dir, [], "Guide video mux failed.")
            outputs.append(guide_out)

        if want_guide_audio and guide_mp3_path and guide_mp3_path.is_file():
            outputs.append(guide_mp3_path)

        if normalized_accompaniment.exists():
            normalized_accompaniment.unlink(missing_ok=True)

        if not options.keep_intermediates:
            if demucs_input.exists():
                demucs_input.unlink(missing_ok=True)
            if local_source.exists():
                try:
                    local_source.unlink()
                except OSError:
                    pass
            split_cleanup = job_dir / "split"
            if split_cleanup.is_dir():
                shutil.rmtree(split_cleanup, ignore_errors=True)
            for p in job_dir.glob(f"{work_stem}_*_demucs_temp_output"):
                if p.is_dir():
                    shutil.rmtree(p, ignore_errors=True)
        else:
            log_fn("Keeping intermediates (stems, source copy, _original.mp3 if present).")

        log_fn(f"Done. Outputs: {[p.name for p in outputs]}")
        return JobResult(True, job_dir, outputs, None)

    except Exception as e:
        log_fn(str(e))
        import traceback

        log_fn(traceback.format_exc())
        return JobResult(False, job_dir, outputs, str(e))
