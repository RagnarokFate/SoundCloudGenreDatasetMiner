"""Tests for genre search functionality."""
import pytest

from sc_downloader.search import search_genre_urls, search_multiple_genres, GenreSearchResult


class MockAPI:
    """Mock SoundCloud API for testing."""

    def search_tracks(self, genre: str, limit: int = 50, offset: int = 0):
        # Return test tracks with various characteristics
        return [
            {
                "id": "track1",
                "title": "Valid Track 1",
                "duration": 120_000,  # 2 minutes
                "genre": genre,
                "stream_url": "http://example.com/track1.mp3",
                "license": "cc-by",
            },
            {
                "id": "track2",
                "title": "Too Short Track",
                "duration": 15_000,  # 15 seconds
                "genre": genre,
                "stream_url": "http://example.com/track2.mp3",
                "license": "cc-by",
            },
            {
                "id": "track3",
                "title": "Valid Track 2",
                "duration": 180_000,  # 3 minutes
                "genre": genre,
                "download_url": "http://example.com/track3.mp3",
                "license": "cc0",
            },
            {
                "id": "track4",
                "title": "No URL Track",
                "duration": 120_000,
                "genre": genre,
                "license": "cc-by",
            },
            {
                "id": "track1",  # Duplicate
                "title": "Duplicate Track",
                "duration": 120_000,
                "genre": genre,
                "stream_url": "http://example.com/track1.mp3",
                "license": "cc-by",
            },
        ]


def test_genre_search_result():
    """Test GenreSearchResult container."""
    result = GenreSearchResult("ROCK")
    assert result.genre == "ROCK"
    assert result.validated_count == 0
    assert len(result.urls) == 0

    track = {"id": "t1", "title": "Test", "stream_url": "http://example.com/test.mp3"}
    result.add_track(track)
    assert result.validated_count == 1
    assert len(result.urls) == 1
    assert "ROCK" in result.summary()


def test_search_genre_urls_basic():
    """Test basic genre search with URL collection."""
    api = MockAPI()
    result = search_genre_urls(genre="ROCK", api=api)

    # Should have results
    assert result.genre == "ROCK"
    assert result.validated_count > 0
    assert len(result.tracks) > 0
    assert len(result.urls) > 0


def test_search_genre_urls_duration_filter():
    """Test duration filtering in genre search."""
    api = MockAPI()

    # Filter out tracks shorter than 30 seconds
    result = search_genre_urls(genre="ROCK", min_duration=30, api=api)

    # track2 (15 seconds) should be filtered out
    track_ids = [t["id"] for t in result.tracks]
    assert "track2" not in track_ids
    assert result.filtered_count > 0


def test_search_genre_urls_max_duration_filter():
    """Test maximum duration filtering."""
    api = MockAPI()

    # Only accept tracks under 2 minutes
    result = search_genre_urls(genre="ROCK", min_duration=30, max_duration=120, api=api)

    # track1 should pass (120 seconds = 2 minutes), track3 should be filtered (3 minutes)
    track_ids = [t["id"] for t in result.tracks]
    assert "track1" in track_ids
    assert "track3" not in track_ids


def test_search_genre_urls_deduplication():
    """Test that duplicate track IDs are filtered out."""
    api = MockAPI()
    result = search_genre_urls(genre="ROCK", api=api)

    # Should not have duplicate track1
    track_ids = [t["id"] for t in result.tracks]
    assert track_ids.count("track1") == 1
    assert result.filtered_count > 0  # Duplicate should be counted as filtered


def test_search_genre_urls_no_url():
    """Test that tracks without URLs are filtered out."""
    api = MockAPI()
    result = search_genre_urls(genre="ROCK", api=api)

    # track4 has no URL and should be filtered
    track_ids = [t["id"] for t in result.tracks]
    assert "track4" not in track_ids


def test_search_genre_urls_license_filter():
    """Test license filtering."""
    api = MockAPI()
    result = search_genre_urls(genre="ROCK", allowed_licenses=["cc0"], api=api)

    # Only track3 has cc0 license
    track_ids = [t["id"] for t in result.tracks]
    assert "track3" in track_ids
    assert "track1" not in track_ids  # cc-by license


def test_search_multiple_genres():
    """Test searching multiple genres."""
    api = MockAPI()
    results = search_multiple_genres(["ROCK", "POP"], min_duration=30, api=api)

    assert "ROCK" in results
    assert "POP" in results
    assert isinstance(results["ROCK"], GenreSearchResult)
    assert isinstance(results["POP"], GenreSearchResult)
    assert results["ROCK"].genre == "ROCK"
    assert results["POP"].genre == "POP"


def test_search_genre_empty_results():
    """Test handling of empty API results."""

    class EmptyAPI:
        def search_tracks(self, genre, limit=50, offset=0):
            return []

    api = EmptyAPI()
    result = search_genre_urls(genre="UNKNOWN", api=api)

    assert result.validated_count == 0
    assert len(result.tracks) == 0
    assert len(result.urls) == 0


def test_search_genre_api_failure():
    """Test handling of API failures."""

    class FailingAPI:
        def search_tracks(self, genre, limit=50, offset=0):
            raise Exception("API Error")

    api = FailingAPI()
    result = search_genre_urls(genre="ROCK", api=api)

    # Should return empty result, not raise exception
    assert result.validated_count == 0
    assert len(result.tracks) == 0
