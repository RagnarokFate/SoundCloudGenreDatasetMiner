"""SoundCloud API wrapper using web scraping approach.

This module uses `soundcloud-v2` to access public SoundCloud tracks without requiring
official API credentials. This is a legal web scraping approach for public data.

Note: This accesses only public tracks. Private or restricted tracks cannot be
accessed without proper authentication.
"""
from __future__ import annotations

import logging
from typing import Dict, List, Optional

try:
    from soundcloud import SoundCloud
except ImportError:
    raise ImportError(
        "soundcloud-v2 is required for web scraping. Install it with: pip install soundcloud-v2"
    )

from .config import config

logger = logging.getLogger(__name__)


class SoundCloudAPI:
    """SoundCloud API wrapper using soundcloud-v2 for web scraping.

    This uses the soundcloud-v2 library which accesses public SoundCloud data through
    web scraping, eliminating the need for official API credentials.
    """

    def __init__(self, client_id: Optional[str] = None, base_url: Optional[str] = None) -> None:
        """Initialize the API wrapper.
        
        Args are kept for backward compatibility but soundcloud-v2 doesn't need them.
        """
        self.sc = SoundCloud()
        logger.info("Initialized SoundCloud API with soundcloud-v2 (web scraping)")

    def search_tracks(self, genre: str, limit: int = 50, offset: int = 0) -> List[Dict]:
        """Search for tracks by genre using web scraping.

        Returns a list of track dicts with normalized fields:
        - id: track ID
        - title: track title
        - duration: duration in milliseconds
        - genre: genre tag
        - stream_url: streaming URL (if available)
        - permalink_url: SoundCloud track URL
        - artist: artist/uploader name
        """
        try:
            # Search using genre as query
            logger.info("Searching for genre=%s (limit=%d, offset=%d)", genre, limit, offset)
            
            # soundcloud-v2 search returns track objects
            # IMPORTANT: The library's search iterator is lazy and will continue fetching
            # We need to explicitly limit how many we fetch to avoid infinite pagination
            search_results = self.sc.search_tracks(query=genre, limit=limit, offset=offset)
            
            if not search_results:
                logger.warning("No tracks found for genre=%s", genre)
                return []
            
            # Convert soundcloud-v2 Track objects to normalized dicts
            # Force evaluation of only the requested number of tracks
            tracks = []
            count = 0
            for track in search_results:
                if count >= limit:  # Stop after collecting requested limit
                    break
                    
                try:
                    track_dict = self._normalize_track(track, genre)
                    tracks.append(track_dict)
                    count += 1
                        
                except Exception as exc:
                    logger.warning("Failed to normalize track: %s", exc)
                    continue
            
            logger.info("Found %d tracks for genre=%s", len(tracks), genre)
            return tracks
            
        except Exception as exc:
            logger.exception("Search failed for genre=%s: %s", genre, exc)
            return []

    def _normalize_track(self, track, genre: str) -> Dict:
        """Convert soundcloud-v2 Track object to normalized dict."""
        # Get streaming URL
        stream_url = None
        try:
            # soundcloud-v2 provides progressive_url for streaming
            if hasattr(track, 'get_prog_url'):
                stream_url = track.get_prog_url()
            elif hasattr(track, 'stream_url'):
                stream_url = track.stream_url
        except Exception as exc:
            logger.debug("Could not get stream URL for track %s: %s", track.id, exc)
        
        return {
            "id": track.id if hasattr(track, 'id') else None,
            "title": (track.title if hasattr(track, 'title') and track.title else "Unknown"),
            "duration": track.duration if hasattr(track, 'duration') else 0,
            "genre": (track.genre if hasattr(track, 'genre') and track.genre else genre),
            "stream_url": stream_url,
            "permalink_url": track.permalink_url if hasattr(track, 'permalink_url') else None,
            "artist": track.artist if hasattr(track, 'artist') else (track.user.username if hasattr(track, 'user') and hasattr(track.user, 'username') else "Unknown"),
            "downloadable": track.downloadable if hasattr(track, 'downloadable') else False,  # NEW: Track if downloadable
            "streamable": track.streamable if hasattr(track, 'streamable') else False,  # NEW: Track if streamable
            "license": (track.license if hasattr(track, 'license') and track.license else 'unknown'),
        }
