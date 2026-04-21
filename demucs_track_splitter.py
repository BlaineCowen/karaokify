import os
import subprocess
import shutil
import sys
from typing import Callable, Optional

LogFn = Optional[Callable[[str], None]]


def check_demucs_installed(log: LogFn = None) -> bool:
    """Checks if Demucs command is available and ffmpeg is present."""
    log_fn = log or print
    python_executable = sys.executable # Use sys.executable for current interpreter
    if not python_executable:
        log_fn("ERROR: Python executable (sys.executable) not found.")
        return False

    log_fn(f"Attempting to import Demucs and check version using interpreter: {python_executable}")
    try:
        # Try to import demucs and get its version directly from Python
        # This is a more robust way to check if the library is usable by this Python environment
        cmd = [python_executable, "-c", "import demucs; print(demucs.__version__)"]
        result = subprocess.run(cmd, capture_output=True, text=True, check=False)

        if result.returncode == 0 and result.stdout.strip():
            log_fn(f"Demucs library found, version: {result.stdout.strip()}")
        else:
            log_fn("ERROR: Failed to import Demucs or determine its version via Python import.")
            log_fn(f"  Interpreter: {python_executable}")
            log_fn(f"  Command: {' '.join(cmd)}")
            log_fn(f"  Return Code: {result.returncode}")
            log_fn(f"  Stdout:\n{result.stdout}")
            log_fn(f"  Stderr:\n{result.stderr}")
            log_fn("Please ensure Demucs is installed correctly in this Python environment (pip install demucs).")
            log_fn("If Demucs is installed but this check fails, it might indicate an issue with the Demucs installation itself.")
            return False
            
    except FileNotFoundError: 
        log_fn(f"ERROR: Python executable not found at {python_executable}.") # Should not happen
        return False
    
    # Check for ffmpeg (Demucs might need it for certain file types)
    if shutil.which("ffmpeg") is None:
        log_fn("WARNING: ffmpeg not found in PATH. Demucs might need it for some audio formats, especially MP3 output.")

    return True

def split_audio_tracks_demucs(input_file_path, log: LogFn = None) -> bool:
    """
    Splits the given audio file into vocals and accompaniment using Demucs, outputting MP3s.
    Outputs are saved into <input_dir>/split/<input_filename_no_ext>_vocals.mp3 and <input_filename_no_ext>_accompaniment.mp3
    """
    log_fn = log or print
    if not os.path.isfile(input_file_path):
        log_fn(f"Error: Input file not found at {input_file_path}")
        return False

    input_file_abs_path = os.path.abspath(input_file_path)
    input_dir = os.path.dirname(input_file_abs_path)
    input_filename_no_ext = os.path.splitext(os.path.basename(input_file_abs_path))[0]

    # Temporary directory where Demucs will dump its full output structure
    temp_demucs_output_parent_dir = os.path.join(input_dir, f"{input_filename_no_ext}_demucs_temp_output")
    
    # Final user-visible output directory for the split files
    target_split_dir = os.path.join(input_dir, "split")

    # Ensure temp and final parent directories exist
    try:
        if os.path.exists(temp_demucs_output_parent_dir):
            shutil.rmtree(temp_demucs_output_parent_dir) # Clean up if exists from previous failed run
        os.makedirs(temp_demucs_output_parent_dir)
        
        if not os.path.exists(target_split_dir):
             os.makedirs(target_split_dir) # Creates 'split' dir if not exists
        
        log_fn(f"Created temporary directory: {temp_demucs_output_parent_dir}")
        log_fn(f"Final output will be in: {target_split_dir} (as MP3s)")
    except OSError as e:
        log_fn(f"Error creating directories: {e}")
        return False

    log_fn(f"Processing {input_file_abs_path} with Demucs (outputting MP3s)...")

    demucs_command = [
        sys.executable, 
        "-m", "demucs",
        "--two-stems", "vocals",
        "--mp3",  # Add MP3 output flag
        # You can also add --mp3-bitrate here, e.g., "--mp3-bitrate", "320"
        "-o", temp_demucs_output_parent_dir, 
        input_file_abs_path
    ]

    successful_cleanup = False # Initialize flag

    try:
        log_fn(f"Executing command: {' '.join(demucs_command)}")
        process = subprocess.run(demucs_command, capture_output=True, text=True, check=False)

        if process.returncode == 0:
            log_fn("\nDemucs processing reported success (exit code 0)!")

            # Dynamically detect the model directory name
            demucs_model_name_used = None
            if os.path.exists(temp_demucs_output_parent_dir):
                # Look for model directories (htdemucs, htdemucs_ft, etc.)
                for item in os.listdir(temp_demucs_output_parent_dir):
                    item_path = os.path.join(temp_demucs_output_parent_dir, item)
                    if os.path.isdir(item_path):
                        # Check if this directory contains the expected output structure
                        potential_output = os.path.join(item_path, input_filename_no_ext)
                        if os.path.exists(potential_output):
                            demucs_model_name_used = item
                            break
            
            if not demucs_model_name_used:
                log_fn(f"Error: Could not find model output directory in {temp_demucs_output_parent_dir}")
                log_fn("Available directories:")
                if os.path.exists(temp_demucs_output_parent_dir):
                    for item in os.listdir(temp_demucs_output_parent_dir):
                        log_fn(f"  - {item}")
                return False
            
            log_fn(f"Detected model directory: {demucs_model_name_used}")
            
            # Path where Demucs saves its output (inside the temp directory)
            demucs_output_subfolder = os.path.join(temp_demucs_output_parent_dir, demucs_model_name_used, input_filename_no_ext)

            source_vocals_path = os.path.join(demucs_output_subfolder, "vocals.mp3")
            source_accompaniment_path = os.path.join(demucs_output_subfolder, "no_vocals.mp3")
            
            # Define final paths directly in the target_split_dir, prefixed with original filename
            final_vocals_path = os.path.join(target_split_dir, f"{input_filename_no_ext}_vocals.mp3")
            final_accompaniment_path = os.path.join(target_split_dir, f"{input_filename_no_ext}_accompaniment.mp3")

            moved_vocals = False
            moved_accompaniment = False

            if os.path.exists(source_vocals_path):
                shutil.move(source_vocals_path, final_vocals_path)
                log_fn(f"Moved vocals to: {final_vocals_path}")
                moved_vocals = True
            else:
                log_fn(f"Error: Expected vocals file not found at {source_vocals_path}")
                log_fn(f"Please check the contents of: {demucs_output_subfolder}")

            if os.path.exists(source_accompaniment_path):
                shutil.move(source_accompaniment_path, final_accompaniment_path)
                log_fn(f"Moved accompaniment to: {final_accompaniment_path}")
                moved_accompaniment = True
            else:
                log_fn(f"Error: Expected accompaniment file not found at {source_accompaniment_path}")
                log_fn(f"Please check the contents of: {demucs_output_subfolder}")
            
            if moved_vocals and moved_accompaniment:
                log_fn("Successfully found and moved both vocal and accompaniment MP3 tracks.")
                successful_cleanup = True # Mark for cleanup
            else:
                log_fn("Error: Could not find or move one or both output MP3 files from Demucs.")
                log_fn(f"Expected files in: {demucs_output_subfolder}")
                if os.path.exists(demucs_output_subfolder):
                    log_fn(f"Actual contents of {demucs_output_subfolder}:")
                    try:
                        for item in os.listdir(demucs_output_subfolder):
                            log_fn(f"  - {item}")
                    except OSError as e:
                        log_fn(f"    Could not list contents: {e}")
                else:
                    log_fn(f"The directory {demucs_output_subfolder} itself does not exist.")
                
                log_fn(f"Also checking parent temp directory: {temp_demucs_output_parent_dir}")
                if os.path.exists(temp_demucs_output_parent_dir):
                    log_fn(f"Actual contents of {temp_demucs_output_parent_dir}:")
                    try:
                        for item in os.listdir(temp_demucs_output_parent_dir):
                            log_fn(f"  - {item}")
                    except OSError as e:
                        log_fn(f"    Could not list contents: {e}")
                else:
                     log_fn(f"The parent temp directory {temp_demucs_output_parent_dir} does not exist.")

        else:
            log_fn("\nDemucs processing failed.")
            log_fn(f"Return Code: {process.returncode}")
            log_fn("Demucs stdout:")
            log_fn(process.stdout)
            log_fn("Demucs stderr:")
            log_fn(process.stderr)
            # No cleanup if demucs itself failed

    except FileNotFoundError:
        log_fn("ERROR: Python executable or Demucs module not found during execution.")
        log_fn("Ensure Python is in PATH and Demucs is installed.")
    except Exception as e:
        log_fn(f"An unexpected error occurred during Demucs processing: {e}")
        import traceback
        log_fn(traceback.format_exc())
    finally:
        if successful_cleanup and os.path.exists(temp_demucs_output_parent_dir):
            try:
                shutil.rmtree(temp_demucs_output_parent_dir)
                log_fn(f"Cleaned up temporary directory: {temp_demucs_output_parent_dir}")
            except OSError as e:
                log_fn(f"Error cleaning up temporary directory {temp_demucs_output_parent_dir}: {e}")
        elif os.path.exists(temp_demucs_output_parent_dir): # Not successful_cleanup but dir exists
            log_fn(f"Temporary directory {temp_demucs_output_parent_dir} was NOT cleaned up for inspection.")

    return successful_cleanup

if __name__ == "__main__":
    if not check_demucs_installed():
        sys.exit(1)

    input_file = input("Please enter the path to the audio file you want to split with Demucs: ").strip()
    
    if not input_file:
        print("No input file provided. Exiting.")
        sys.exit(1)
        
    split_audio_tracks_demucs(input_file)
    print("\nTrack splitting process finished.") 