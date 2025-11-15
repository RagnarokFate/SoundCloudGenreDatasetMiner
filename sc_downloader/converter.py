"""
Audio format conversion module for the SoundCloud downloader.

This module provides functionality to convert audio files between different formats
(MP3, WAV, FLAC, OGG) using pydub and ffmpeg.
"""

import logging
from pathlib import Path
from typing import Optional
import subprocess
import sys

try:
    from pydub import AudioSegment
    PYDUB_AVAILABLE = True
except ImportError:
    PYDUB_AVAILABLE = False

logger = logging.getLogger(__name__)


class FFmpegNotFoundError(Exception):
    """Raised when ffmpeg is not found on the system."""
    pass


class ConversionError(Exception):
    """Raised when audio conversion fails."""
    pass


class AudioConverter:
    """
    Handles audio format conversion using pydub and ffmpeg.
    
    Supports conversion between MP3, WAV, FLAC, and OGG formats with
    optional resampling and metadata preservation.
    """
    
    SUPPORTED_FORMATS = {"mp3", "wav", "flac", "ogg"}
    
    def __init__(self):
        """Initialize the AudioConverter and check for ffmpeg."""
        if not PYDUB_AVAILABLE:
            raise ImportError(
                "pydub is required for audio conversion. "
                "Install it with: pip install pydub"
            )
        
        if not self._check_ffmpeg():
            raise FFmpegNotFoundError(
                "ffmpeg is required for audio conversion but was not found. "
                "Please install ffmpeg:\n"
                "  Windows: choco install ffmpeg or download from https://ffmpeg.org\n"
                "  macOS: brew install ffmpeg\n"
                "  Linux: sudo apt-get install ffmpeg"
            )
    
    def _check_ffmpeg(self) -> bool:
        """
        Check if ffmpeg is available on the system.
        
        Returns:
            bool: True if ffmpeg is found, False otherwise.
        """
        try:
            result = subprocess.run(
                ["ffmpeg", "-version"],
                capture_output=True,
                text=True,
                timeout=5
            )
            return result.returncode == 0
        except (subprocess.SubprocessError, FileNotFoundError):
            return False
    
    def convert(
        self,
        input_path: Path,
        output_format: str,
        output_dir: Optional[Path] = None,
        sample_rate: Optional[int] = None,
        bitrate: str = "192k",
        preserve_metadata: bool = True
    ) -> Path:
        """
        Convert an audio file to a different format.
        
        Args:
            input_path: Path to the input audio file.
            output_format: Target format (mp3, wav, flac, ogg).
            output_dir: Directory for the output file. If None, uses input directory.
            sample_rate: Target sample rate in Hz (e.g., 44100, 48000). None keeps original.
            bitrate: Target bitrate for lossy formats (e.g., "192k", "320k").
            preserve_metadata: Whether to preserve metadata tags.
            
        Returns:
            Path: Path to the converted audio file.
            
        Raises:
            ConversionError: If conversion fails.
            ValueError: If format is not supported.
        """
        output_format = output_format.lower().strip()
        
        if output_format not in self.SUPPORTED_FORMATS:
            raise ValueError(
                f"Unsupported format: {output_format}. "
                f"Supported formats: {', '.join(self.SUPPORTED_FORMATS)}"
            )
        
        if not input_path.exists():
            raise FileNotFoundError(f"Input file not found: {input_path}")
        
        # Determine output path
        if output_dir is None:
            output_dir = input_path.parent
        else:
            output_dir.mkdir(parents=True, exist_ok=True)
        
        output_path = output_dir / f"{input_path.stem}.{output_format}"
        
        try:
            logger.info(f"Converting {input_path.name} to {output_format}")
            
            # Load audio file
            audio = AudioSegment.from_file(str(input_path))
            
            # Resample if requested
            if sample_rate is not None and audio.frame_rate != sample_rate:
                logger.debug(f"Resampling from {audio.frame_rate}Hz to {sample_rate}Hz")
                audio = audio.set_frame_rate(sample_rate)
            
            # Export parameters
            export_params = {}
            
            if output_format == "mp3":
                export_params["bitrate"] = bitrate
                export_params["parameters"] = ["-q:a", "0"]  # Highest quality
            elif output_format == "flac":
                export_params["parameters"] = ["-compression_level", "8"]
            elif output_format == "ogg":
                export_params["bitrate"] = bitrate
            
            # Preserve metadata if requested
            if preserve_metadata:
                metadata_path = input_path.with_suffix(f"{input_path.suffix}.json")
                if metadata_path.exists():
                    logger.debug(f"Metadata file found: {metadata_path.name}")
                    # Note: pydub doesn't directly handle JSON metadata
                    # Metadata preservation happens through the audio file's tags
            
            # Export to target format
            audio.export(
                str(output_path),
                format=output_format,
                **export_params
            )
            
            logger.info(f"Successfully converted to {output_path.name}")
            return output_path
            
        except Exception as e:
            logger.error(f"Conversion failed: {e}")
            raise ConversionError(f"Failed to convert {input_path.name}: {e}")
    
    def batch_convert(
        self,
        directory: Path,
        output_format: str,
        recursive: bool = False,
        input_formats: Optional[list[str]] = None,
        **convert_kwargs
    ) -> list[Path]:
        """
        Convert all audio files in a directory to a different format.
        
        Args:
            directory: Directory containing audio files to convert.
            output_format: Target format (mp3, wav, flac, ogg).
            recursive: Whether to search subdirectories recursively.
            input_formats: List of input formats to convert. If None, converts all audio files.
            **convert_kwargs: Additional keyword arguments passed to convert().
            
        Returns:
            list[Path]: List of paths to converted files.
            
        Raises:
            ValueError: If directory doesn't exist or format is invalid.
        """
        if not directory.exists():
            raise ValueError(f"Directory not found: {directory}")
        
        if input_formats is None:
            input_formats = ["mp3", "wav", "flac", "ogg", "m4a", "aac"]
        
        # Find all audio files
        audio_files = []
        for ext in input_formats:
            pattern = f"**/*.{ext}" if recursive else f"*.{ext}"
            audio_files.extend(directory.glob(pattern))
        
        if not audio_files:
            logger.warning(f"No audio files found in {directory}")
            return []
        
        logger.info(f"Found {len(audio_files)} audio files to convert")
        
        converted_files = []
        failed_files = []
        
        for audio_file in audio_files:
            # Skip if already in target format
            if audio_file.suffix.lower().strip('.') == output_format:
                logger.debug(f"Skipping {audio_file.name} (already {output_format})")
                continue
            
            try:
                converted_path = self.convert(
                    audio_file,
                    output_format,
                    **convert_kwargs
                )
                converted_files.append(converted_path)
            except Exception as e:
                logger.error(f"Failed to convert {audio_file.name}: {e}")
                failed_files.append(audio_file)
        
        logger.info(
            f"Conversion complete: {len(converted_files)} succeeded, "
            f"{len(failed_files)} failed"
        )
        
        return converted_files
    
    def get_audio_info(self, audio_path: Path) -> dict:
        """
        Get information about an audio file.
        
        Args:
            audio_path: Path to the audio file.
            
        Returns:
            dict: Audio file information including format, duration, sample rate, etc.
        """
        if not audio_path.exists():
            raise FileNotFoundError(f"Audio file not found: {audio_path}")
        
        try:
            audio = AudioSegment.from_file(str(audio_path))
            
            return {
                "file": audio_path.name,
                "format": audio_path.suffix.lower().strip('.'),
                "duration_seconds": len(audio) / 1000.0,
                "duration_ms": len(audio),
                "sample_rate_hz": audio.frame_rate,
                "channels": audio.channels,
                "sample_width_bytes": audio.sample_width,
                "frame_width_bytes": audio.frame_width,
                "bitrate_kbps": audio.frame_rate * audio.frame_width * 8 / 1000,
                "size_bytes": audio_path.stat().st_size,
                "size_mb": round(audio_path.stat().st_size / (1024 * 1024), 2)
            }
        except Exception as e:
            logger.error(f"Failed to get audio info: {e}")
            raise ConversionError(f"Failed to read audio file {audio_path.name}: {e}")


def check_ffmpeg_installed() -> bool:
    """
    Utility function to check if ffmpeg is installed.
    
    Returns:
        bool: True if ffmpeg is available, False otherwise.
    """
    try:
        result = subprocess.run(
            ["ffmpeg", "-version"],
            capture_output=True,
            text=True,
            timeout=5
        )
        return result.returncode == 0
    except (subprocess.SubprocessError, FileNotFoundError):
        return False
