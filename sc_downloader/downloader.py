"""Downloading logic using yt-dlp for reliable SoundCloud downloads."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

import yt_dlp

from .utils import make_uuid, write_metadata, normalize_genre

logger = logging.getLogger(__name__)


def download_track(track: dict, output_dir: Path, filename_uuid: Optional[str] = None) -> Path:
    """Download a SoundCloud track using yt-dlp.

    yt-dlp handles SoundCloud authentication, stream resolution, and download automatically.
    This is more reliable than trying to manually resolve stream URLs.
    
    Args:
        track: Track metadata dict with at least 'permalink_url' or 'id'
        output_dir: Base output directory
        filename_uuid: Optional UUID for filename (auto-generated if not provided)
    
    Returns:
        Path to downloaded MP3 file
        
    Raises:
        ValueError: If track URL is invalid or download fails
    """
    track_id = track.get("id")
    permalink = track.get("permalink_url")
    title = track.get("title", "Unknown")
    
    if not permalink:
        if track_id:
            permalink = f"https://api.soundcloud.com/tracks/{track_id}"
        else:
            raise ValueError(f"No track URL or ID found for track: {title}")

    # Normalize genre to standard categories
    raw_genre = track.get("genre", "unknown") or "unknown"
    genre = normalize_genre(raw_genre)
    
    # Skip tracks with unrecognized genres
    if genre is None:
        logger.warning(
            "⚠ Skipping track '%s' - Genre '%s' does not match any standard genre. "
            "Track cannot fulfill dataset requirements.",
            title, raw_genre
        )
        raise ValueError(f"Unrecognized genre: '{raw_genre}'. Track skipped.")
    
    uuid_str = filename_uuid or make_uuid()
    out_dir = output_dir / genre
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{uuid_str}.mp3"

    logger.info("Downloading track: %s", title)
    logger.debug("Track URL: %s", permalink)
    logger.debug("Genre normalization: '%s' -> '%s'", raw_genre, genre)
    
    # Use yt-dlp Python API to download the track
    # yt-dlp handles SoundCloud's authentication and stream resolution automatically
    ydl_opts = {
        'format': 'bestaudio/best',
        'outtmpl': str(out_path),
        'quiet': True,
        'no_warnings': True,
        'nocheckcertificate': True,
        'no_playlist': True,
        'ignoreerrors': False,
        # Skip post-processing if ffmpeg not available - download native format
        'postprocessors': [],  # Empty to skip conversion
    }
    
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            logger.debug("Starting yt-dlp download...")
            info = ydl.extract_info(permalink, download=True)
            
            if not info:
                raise ValueError("yt-dlp could not extract track information")
        
        # Check if file was actually created
        if not out_path.exists():
            raise ValueError(f"Download succeeded but file not found at {out_path}")
        
        logger.info("✓ Downloaded: %s", out_path.name)
        
    except yt_dlp.utils.DownloadError as exc:
        logger.error("yt-dlp download error for %s: %s", title, exc)
        raise ValueError(f"Failed to download track: {exc}")
    except Exception as exc:
        logger.error("Failed to download track %s: %s", title, exc)
        raise

    # Write comprehensive metadata
    metadata = {
        "id": track.get("id"),
        "title": title,
        "artist": track.get("artist", "Unknown"),
        "source_url": permalink,
        "uuid": uuid_str,
        "genre": genre,  # Normalized genre
        "original_genre": raw_genre,  # Keep original for reference
        "duration": track.get("duration"),
        "duration_sec": round((track.get("duration", 0) or 0) / 1000, 2),
        "license": track.get("license", "unknown"),
        "downloadable": track.get("downloadable", False),
        "streamable": track.get("streamable", False),
    }
    write_metadata(out_path, metadata)
    return out_path
