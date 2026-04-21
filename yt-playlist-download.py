import os, shutil, subprocess
from urllib.error import HTTPError # Import HTTPError
from pytube import Playlist # We only need Playlist from pytube now
# Removed YouTube and PytubeError as yt-dlp will handle individual video processing

def run(pl):
    filepath = input("Downloads destination (optional): ").strip()
    download_dir = os.path.abspath(filepath if filepath else "./Downloads")

    if not os.path.exists(download_dir):
        os.makedirs(download_dir)
        print(f"Created download directory: {download_dir}")

    try:
        links = pl.video_urls
        if not links:
            print("Playlist is empty or couldn't fetch video URLs.")
            return
    except Exception as e:
        print(f"Error fetching playlist videos using pytube: {e}")
        return

    print(f"Found {len(links)} videos in playlist.")

    for i, video_url in enumerate(links):
        if os.name == 'nt': # For Windows
            os.system("cls")
        else: # For macOS and Linux
            os.system("clear")
        
        print(f"Processing video {i+1}/{len(links)}: {video_url}")

        try:
            # yt-dlp command construction
            # -x: extract audio
            # --audio-format mp3: convert to mp3
            # --audio-quality 0: best audio quality (0 for VBR, or specific bitrate like 192K)
            # -o: output template. %(title)s and %(ext)s are yt-dlp fields.
            # --no-playlist: ensures it only downloads the single video_url
            # --progress: show download progress
            # --ffmpeg-location: can be used if ffmpeg is not in PATH, but shutil.which should handle it.
            # --no-warnings: suppress common yt-dlp warnings that aren't fatal
            # --embed-thumbnail: embeds thumbnail into the mp3 file
            # -P: path to download directory
            yt_dlp_command = [
                "yt-dlp",
                "-x", "--audio-format", "mp3", "--audio-quality", "0",
                "--embed-thumbnail",
                "-o", f"{download_dir}/%(title)s.%(ext)s", # yt-dlp handles sanitization
                "--no-playlist",
                "--progress",
                "--no-warnings",
                video_url
            ]
            
            # Alternative output template if you want to control path explicitly:
            # yt_dlp_command = [
            #     "yt-dlp",
            #     "-x", "--audio-format", "mp3", "--audio-quality", "0",
            #     "--embed-thumbnail",
            #     "-P", download_dir, # Specify download path prefix
            #     "-o", "%(title)s.%(ext)s", # Filename template
            #     "--no-playlist",
            #     "--progress",
            #     "--no-warnings",
            #     video_url
            # ]


            print(f"Executing: {' '.join(yt_dlp_command)}")
            
            # Using subprocess.Popen for potentially better real-time output,
            # but run with capture_output=False might also work or use a dedicated thread.
            # For simplicity, sticking with subprocess.run and checking output.
            process = subprocess.run(yt_dlp_command, capture_output=True, text=True, check=False)

            if process.returncode == 0:
                print(f"Successfully downloaded and converted: {video_url}")
                # yt-dlp places the file directly in the download_dir with the correct name.
            else:
                print(f"yt-dlp failed for {video_url} (Code: {process.returncode}):")
                print(f"yt-dlp stdout: {process.stdout}")
                print(f"yt-dlp stderr: {process.stderr}")
                print("Skipping video.")
                continue
        
        except FileNotFoundError:
            print("ERROR: yt-dlp command not found. Please ensure yt-dlp is installed and in your system's PATH.")
            print("You can try installing it with: pip install --upgrade yt-dlp")
            return # Stop if yt-dlp is not found
        except Exception as e:
            print(f"An unexpected error occurred while processing {video_url} with yt-dlp: {e}")
            import traceback
            traceback.print_exc()
            print("Skipping video.")
            continue

    print("\nDownload and conversion process finished.")

if __name__ == "__main__":
    # Check for ffmpeg (yt-dlp uses it for conversion)
    if shutil.which("ffmpeg") is None:
        print("ERROR: ffmpeg not found. Please install ffmpeg and ensure it's in your system's PATH.")
        print("yt-dlp requires ffmpeg for audio extraction and conversion.")
        exit(1)

    # Check for yt-dlp
    if shutil.which("yt-dlp") is None:
        print("ERROR: yt-dlp not found. Please ensure yt-dlp is installed and in your system's PATH.")
        print("You can try installing it with: pip install --upgrade yt-dlp")
        # We attempted installation earlier, but this is a safeguard.
        exit(1)
        
    playlist_url = input("Please enter the URL of the playlist you wish to download: ")
    try:
        print(f"Fetching playlist information for: {playlist_url}")
        pl = Playlist(playlist_url)
        # Accessing a property like title or video_urls can trigger the network request.
        # Let's try to get the video count to confirm playlist access.
        print(f"Playlist Title: {pl.title}") 
        print(f"Number of videos in playlist (according to pytube): {len(pl.video_urls)}")
    except Exception as e:
        print(f"Error initializing playlist (URL: {playlist_url}) using pytube: {e}")
        print("Please check the URL, your internet connection, or try updating pytube (pip install --upgrade pytube).")
        exit(1)
        
    run(pl)
