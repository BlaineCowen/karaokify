import os, shutil, subprocess
import sys # Needed for exit

def download_audio(video_url, filepath):
    """Downloads video and audio from a single YouTube video URL using yt-dlp."""
    download_dir = os.path.abspath(filepath if filepath else "./Downloads")

    if not os.path.exists(download_dir):
        try:
            os.makedirs(download_dir)
            print(f"Created download directory: {download_dir}")
        except OSError as e:
            print(f"Error creating directory {download_dir}: {e}")
            return # Cannot proceed without download directory

    print(f"Processing video: {video_url}")

    try:
        # Download video first - use format that ensures we get video+audio
        # Add retry options to handle 403 errors on longer videos
        # Use Android client to avoid bot detection (no cookies needed)
        video_command = [
            "yt-dlp",
            "-f", "bestvideo*+bestaudio/best",
            "--merge-output-format", "mp4",
            "--embed-thumbnail",
            "--fragment-retries", "50",  # Retry fragments more times
            "--retries", "10",  # Overall retries
            "--file-access-retries", "10",  # Retry file access
            "--sleep-requests", "1",  # Small delay between requests
            "--sleep-interval", "1",  # Sleep interval
            "--extractor-args", "youtube:player_client=android",  # Use Android client (less likely to be blocked, no cookies needed)
            "--no-playlist",  # Only this video, not the whole playlist
            "-o", f"{download_dir}/%(title)s.%(ext)s",
            "--progress",
            "--no-warnings",
            video_url
        ]

        print(f"Downloading video...")
        video_process = subprocess.run(video_command, capture_output=True, text=True, check=False)

        # If download failed, try fallback with different player clients and simpler format
        if video_process.returncode != 0:
            print(f"First attempt failed, trying fallback methods...")
            
            # Try different player clients (no cookies needed)
            clients = ["android", "ios", "web"]
            fallback_success = False
            
            for client in clients:
                print(f"Trying with {client} client...")
                fallback_command = [
                    "yt-dlp",
                    "-f", "best[height<=720]/best",  # Simpler format selection
                    "--merge-output-format", "mp4",
                    "--embed-thumbnail",
                    "--fragment-retries", "50",
                    "--retries", "10",
                    "--file-access-retries", "10",
                    "--sleep-requests", "2",
                    "--extractor-args", f"youtube:player_client={client}",
                    "--no-playlist",
                    "-o", f"{download_dir}/%(title)s.%(ext)s",
                    "--progress",
                    "--no-warnings",
                    video_url
                ]
                video_process = subprocess.run(fallback_command, capture_output=True, text=True, check=False)
                
                if video_process.returncode == 0:
                    fallback_success = True
                    break
            
            if not fallback_success:
                print(f"Video download failed after trying all methods:")
                print(f"yt-dlp stderr (last 20 lines):")
                stderr_lines = video_process.stderr.strip().split('\n')
                print('\n'.join(stderr_lines[-20:]))
                print("\nTip: If you're still getting bot detection errors, you can try:")
                print("  - Wait a few minutes and try again")
                print("  - Or manually export cookies (optional): yt-dlp --cookies-from-browser chrome --cookies cookies.txt <url>")
                return
        
        # Get the actual filename that was downloaded
        # yt-dlp prints the filename, extract it from output
        output_lines = video_process.stdout.split('\n') + video_process.stderr.split('\n')
        video_file = None
        
        # Try to find the downloaded file by looking for newest video file
        if os.path.exists(download_dir):
            video_files = []
            for item in os.listdir(download_dir):
                item_path = os.path.join(download_dir, item)
                if os.path.isfile(item_path):
                    _, ext = os.path.splitext(item)
                    if ext.lower() in ['.mp4', '.mkv', '.webm', '.mov']:
                        # Check if it's recent (within last minute)
                        mtime = os.path.getmtime(item_path)
                        video_files.append((item_path, mtime))
            
            if video_files:
                video_files.sort(key=lambda x: x[1], reverse=True)
                video_file = video_files[0][0]
                print(f"Found downloaded video: {os.path.basename(video_file)}")
        
        if not video_file:
            print("Warning: Could not locate downloaded video file.")
            print("Video may have downloaded. Check the Downloads folder.")
            return
        
        # Check if file has content (not empty)
        if os.path.getsize(video_file) == 0:
            print(f"Error: Downloaded file is empty: {os.path.basename(video_file)}")
            print("This usually means the download failed due to fragment errors.")
            print("Try running the script again, or the video may be unavailable.")
            return
        
        # Extract MP3 from the downloaded video using ffmpeg
        video_basename = os.path.splitext(os.path.basename(video_file))[0]
        mp3_file = os.path.join(download_dir, f"{video_basename}.mp3")
        
        # Skip if MP3 already exists (from a previous run)
        if os.path.exists(mp3_file):
            print(f"MP3 already exists: {os.path.basename(mp3_file)}")
            print(f"Successfully downloaded video and MP3: {video_url}")
            return
        
        ffmpeg_command = [
            "ffmpeg",
            "-i", video_file,
            "-vn",
            "-acodec", "libmp3lame",
            "-q:a", "0",
            "-y",
            mp3_file
        ]
        
        print(f"Extracting MP3 from video...")
        audio_process = subprocess.run(ffmpeg_command, capture_output=True, text=True, check=False)
        
        if audio_process.returncode == 0:
            print(f"Successfully downloaded video and extracted MP3: {video_url}")
        else:
            print(f"MP3 extraction failed (Code: {audio_process.returncode}):")
            if audio_process.stderr:
                # Only show last few lines of stderr to avoid spam
                stderr_lines = audio_process.stderr.strip().split('\n')
                print('\n'.join(stderr_lines[-5:]))

    except FileNotFoundError:
        print("ERROR: yt-dlp command not found. Please ensure yt-dlp is installed and in your system's PATH.")
        print("You can try installing it with: pip install --upgrade yt-dlp")
    except Exception as e:
        print(f"An unexpected error occurred while processing {video_url} with yt-dlp: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    # Check for ffmpeg (yt-dlp uses it for conversion)
    if shutil.which("ffmpeg") is None:
        print("ERROR: ffmpeg not found. Please install ffmpeg and ensure it's in your system's PATH.")
        print("yt-dlp requires ffmpeg for audio extraction and conversion.")
        sys.exit(1)

    # Check for yt-dlp
    if shutil.which("yt-dlp") is None:
        print("ERROR: yt-dlp not found. Please ensure yt-dlp is installed and in your system's PATH.")
        print("You can try installing it with: pip install --upgrade yt-dlp")
        sys.exit(1)

    video_url = input("Please enter the URL of the video you wish to download: ")
    if not video_url:
        print("No URL provided. Exiting.")
        sys.exit(1)
        
    filepath = input("Downloads destination (optional, defaults to ./Downloads): ").strip()
    
    download_audio(video_url, filepath)
    
    print("\nDownload process finished.") 