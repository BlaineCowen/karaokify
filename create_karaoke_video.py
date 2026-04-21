import os
import sys
from pathlib import Path

from karaoke_pipeline import KaraokeJobOptions, run_karaoke_job


def create_karaoke_video(
    video_path,
    create_guide=False,
    guide_vocal_percent: int = 15,
):
    """Creates karaoke version (and optionally guide version) of a video or audio file.

    Writes into a per-job subdirectory under the source file's parent folder
    (named from the sanitized source basename) so batch runs do not clobber ``split/``.
    """
    if not os.path.isfile(video_path):
        print(f"Error: File not found at {video_path}")
        return False

    p = Path(video_path).resolve()
    opts = KaraokeJobOptions(
        output_root=p.parent,
        output_karaoke_video=True,
        output_guide_video=create_guide,
        guide_vocal_percent=guide_vocal_percent,
    )
    res = run_karaoke_job(p, opts)
    if res.error:
        print(res.error)
    return res.ok


def list_and_select_video(downloads_dir="./Downloads"):
    """Lists video files in Downloads folder and lets user select one."""
    downloads_path = os.path.abspath(downloads_dir)

    if not os.path.exists(downloads_path):
        print(f"Downloads folder not found at: {downloads_path}")
        return None

    video_extensions = {'.mp4', '.mkv', '.avi', '.mov', '.webm', '.flv', '.wmv', '.m4v'}

    video_files = []
    for item in os.listdir(downloads_path):
        item_path = os.path.join(downloads_path, item)
        if os.path.isfile(item_path):
            _, ext = os.path.splitext(item)
            if ext.lower() in video_extensions:
                video_files.append(item)

    if not video_files:
        print(f"No video files found in {downloads_path}")
        return None

    video_files.sort(key=lambda x: os.path.getmtime(os.path.join(downloads_path, x)), reverse=True)

    print(f"\nVideos found in {downloads_path}:")
    print("-" * 60)
    for i, video in enumerate(video_files, 1):
        print(f"  {i}. {video}")
    print("-" * 60)

    while True:
        try:
            choice = input(f"\nSelect a video (1-{len(video_files)}) or 'q' to quit: ").strip()
            if choice.lower() == 'q':
                return None
            choice_num = int(choice)
            if 1 <= choice_num <= len(video_files):
                selected_video = os.path.join(downloads_path, video_files[choice_num - 1])
                print(f"\nSelected: {video_files[choice_num - 1]}")
                return selected_video
            else:
                print(f"Please enter a number between 1 and {len(video_files)}")
        except ValueError:
            print("Please enter a valid number or 'q' to quit")

if __name__ == "__main__":
    video_path = list_and_select_video()

    if not video_path:
        print("No video selected. Exiting.")
        sys.exit(1)

    guide_choice = input("Create guide version with 15% vocals? (y/n, default=n): ").strip().lower()
    create_guide = guide_choice in ['y', 'yes']

    if create_karaoke_video(video_path, create_guide=create_guide):
        print("\n✓ Karaoke video creation finished successfully!")
    else:
        print("\n✗ Karaoke video creation failed.")
        sys.exit(1)
