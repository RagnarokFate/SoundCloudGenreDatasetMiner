"""Utility helpers."""
from __future__ import annotations

import uuid
import json
import re
from pathlib import Path
from typing import Any, Dict


# Standard genre categories - STRICT LIST
# Only tracks matching these genres will be accepted
STANDARD_GENRES = {
    "ROCK": ["rock", "alternative", "hard rock"],
    "POP": ["pop", "synth pop", "electropop"],
    "ELECTRONIC": ["electronic", "edm", "techno", "house", "trance", "dubstep", "electro", "dance", "dnb", "drum and bass"],
    "JAZZ": ["jazz", "bebop", "swing", "fusion"],
    "FOLK": ["folk", "americana", "bluegrass", "singer songwriter"],
    "CLASSICAL": ["classical", "orchestra", "symphonic", "piano", "violin"],
    "BLUES": ["blues", "delta blues", "chicago blues"],
    "COUNTRY": ["country", "nashville", "honky tonk"],
    "HIPHOP": ["hip hop", "hip-hop", "rap", "trap", "drill"],
    "REGGAE": ["reggae", "dancehall", "dub", "ska"],
    "AMBIENT": ["ambient", "drone", "soundscape", "chillout", "downtempo"],
    "EXPERIMENTAL": ["experimental", "avant garde", "noise", "abstract"],
    "INDIE": ["indie", "independent", "indie pop", "indie rock"],
    "METAL": ["metal", "heavy metal", "death metal", "black metal", "thrash"],
    "FUNK": ["funk", "soul", "r&b", "rnb"],
}


def normalize_genre(raw_genre: str) -> str | None:
    """Normalize a SoundCloud genre tag to a standard genre category.
    
    Uses substring matching to map inconsistent SoundCloud tags to standard genres.
    Returns None if no match is found (track should be skipped).
    
    Examples:
        "Hip-hop & Rap" -> "HIPHOP"
        "FREE DOWNLOAD ELECTRONIC" -> "ELECTRONIC"
        "Hip-hop e Rap" -> "HIPHOP"
        "Electronic / House" -> "ELECTRONIC"
        "marceljanovsky" -> None (skip - artist name)
        "some random text" -> None (skip - not a genre)
    
    Args:
        raw_genre: Raw genre string from SoundCloud
        
    Returns:
        Normalized genre string (uppercase) or None if no match
    """
    if not raw_genre or len(raw_genre.strip()) == 0:
        return None
    
    # Clean and lowercase for matching
    clean = raw_genre.lower().strip()
    
    # Remove common non-genre prefixes/suffixes
    clean = re.sub(r'\b(free download|download|official|music|remix|mix|original)\b', '', clean)
    clean = re.sub(r'[&/\-_]+', ' ', clean)  # Replace separators with space
    clean = clean.strip()
    
    # If nothing left after cleaning, it wasn't a real genre
    if not clean or len(clean) < 3:
        return None
    
    # Try to match against standard genres using substring matching
    for standard_genre, variations in STANDARD_GENRES.items():
        for variation in variations:
            # Check if the variation is IN the cleaned tag, or vice versa
            if variation in clean or clean in variation:
                return standard_genre
    
    # No match found - this track should be skipped
    return None


def make_uuid() -> str:
    """Return a random UUID4 hex string."""
    return uuid.uuid4().hex


def write_metadata(dest: Path, metadata: Dict[str, Any]) -> None:
    """Write metadata JSON alongside downloaded file.

    `dest` is the audio file path; metadata will be written to
    `<dest>.json`.
    """
    meta_path = dest.with_suffix(dest.suffix + ".json")
    with meta_path.open("w", encoding="utf8") as fh:
        json.dump(metadata, fh, ensure_ascii=False, indent=2)
