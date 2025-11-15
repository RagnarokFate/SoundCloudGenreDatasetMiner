"""Genre-based search with URL collection and validation.

This module provides functionality to search for tracks by genre,
collect their URLs, validate duration requirements, and prepare
them for download.
"""
from __future__ import annotations

import logging
from typing import Dict, List, Optional, Set

from .api import SoundCloudAPI
from .filter import duration_filter, license_filter

logger = logging.getLogger(__name__)


class GenreSearchResult:
    """Container for genre search results with URLs and metadata."""

    def __init__(self, genre: str):
        self.genre = genre
        self.tracks: List[Dict] = []
        self.urls: List[str] = []
        self.validated_count = 0
        self.filtered_count = 0

    def add_track(self, track: Dict) -> None:
        """Add a validated track to results."""
        self.tracks.append(track)
        # Extract URL from track
        url = track.get("stream_url") or track.get("download_url") or track.get("permalink_url")
        if url:
            self.urls.append(url)
            self.validated_count += 1

    def summary(self) -> str:
        """Return a summary string of the search results."""
        return (
            f"Genre: {self.genre}\n"
            f"  Validated tracks: {self.validated_count}\n"
            f"  Filtered out: {self.filtered_count}\n"
            f"  URLs collected: {len(self.urls)}"
        )


def search_genre_urls(
    genre: str,
    min_duration: Optional[int] = None,
    max_duration: Optional[int] = None,
    limit: int = 100,
    allowed_licenses: Optional[List[str]] = None,
    api: Optional[SoundCloudAPI] = None,
) -> GenreSearchResult:
    """Search for tracks by genre and collect validated URLs.

    Args:
        genre: Genre to search for (e.g., "ROCK", "POP")
        min_duration: Minimum track duration in seconds
        max_duration: Maximum track duration in seconds
        limit: Maximum number of tracks to fetch from API
        allowed_licenses: List of allowed license types
        api: SoundCloudAPI instance (creates new if None)

    Returns:
        GenreSearchResult with validated tracks and URLs
    """
    api = api or SoundCloudAPI()
    result = GenreSearchResult(genre)

    logger.info("Searching for genre=%s with duration range [%s, %s]", genre, min_duration, max_duration)

    # Fetch tracks from API
    try:
        tracks = api.search_tracks(genre=genre, limit=limit)
        logger.info("API returned %d tracks for genre=%s", len(tracks), genre)
    except Exception as exc:
        logger.exception("Failed to fetch tracks for genre=%s: %s", genre, exc)
        return result

    # Validate and filter each track
    seen_ids: Set = set()
    for track in tracks:
        track_id = track.get("id")
        if not track_id:
            logger.debug("Skipping track without id: %s", track.get("title"))
            result.filtered_count += 1
            continue

        # Deduplicate
        if track_id in seen_ids:
            logger.debug("Skipping duplicate track id=%s", track_id)
            result.filtered_count += 1
            continue
        seen_ids.add(track_id)

        # Duration filter
        if not duration_filter(track, min_duration, max_duration):
            logger.debug("Filtered out track id=%s (duration)", track_id)
            result.filtered_count += 1
            continue

        # License filter
        if not license_filter(track, allowed_licenses):
            logger.debug("Filtered out track id=%s (license)", track_id)
            result.filtered_count += 1
            continue

        # URL validation
        url = track.get("stream_url") or track.get("download_url") or track.get("permalink_url")
        if not url:
            logger.debug("Filtered out track id=%s (no URL)", track_id)
            result.filtered_count += 1
            continue

        # Track is valid, add to results
        result.add_track(track)
        logger.debug("Validated track: %s (id=%s, url=%s)", track.get("title"), track_id, url[:50])

    logger.info("Search complete: %s", result.summary())
    return result


def search_multiple_genres(
    genres: List[str],
    **kwargs,
) -> Dict[str, GenreSearchResult]:
    """Search for multiple genres and return results dictionary.

    Args:
        genres: List of genre names
        **kwargs: Additional arguments passed to search_genre_urls

    Returns:
        Dictionary mapping genre name to GenreSearchResult
    """
    results = {}
    for genre in genres:
        results[genre] = search_genre_urls(genre, **kwargs)
    return results
