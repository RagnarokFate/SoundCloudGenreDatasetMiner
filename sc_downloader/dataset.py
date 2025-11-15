"""Dataset CSV generation and duplicate detection.

This module provides functionality to:
1. Generate CSV files for tracking downloaded songs (per-genre and overall)
2. Detect and prevent duplicate downloads by ID and URL
3. Validate dataset integrity
"""
from __future__ import annotations

import csv
import json
import logging
from pathlib import Path
from typing import Dict, List, Set, Tuple

logger = logging.getLogger(__name__)


class DatasetManager:
    """Manages dataset CSV files and duplicate detection."""

    def __init__(self, output_dir: Path):
        """Initialize dataset manager.
        
        Args:
            output_dir: Base output directory containing genre subdirectories
        """
        self.output_dir = Path(output_dir)
        self.csv_dir = self.output_dir / "datasets"
        self.csv_dir.mkdir(parents=True, exist_ok=True)
        
        # Track seen IDs and URLs across session
        self.seen_ids: Set[str] = set()
        self.seen_urls: Set[str] = set()
        
        logger.info("Initialized DatasetManager at %s", self.output_dir)

    def is_duplicate(self, track_id: str, source_url: str) -> Tuple[bool, str]:
        """Check if a track is a duplicate based on ID or URL.
        
        Args:
            track_id: SoundCloud track ID
            source_url: Track permalink URL
            
        Returns:
            Tuple of (is_duplicate, reason)
        """
        if track_id and track_id in self.seen_ids:
            return True, f"Duplicate ID: {track_id}"
        
        if source_url and source_url in self.seen_urls:
            return True, f"Duplicate URL: {source_url}"
        
        return False, ""

    def mark_downloaded(self, track_id: str, source_url: str) -> None:
        """Mark a track as downloaded to prevent duplicates.
        
        Args:
            track_id: SoundCloud track ID
            source_url: Track permalink URL
        """
        if track_id:
            self.seen_ids.add(track_id)
        if source_url:
            self.seen_urls.add(source_url)

    def load_existing_tracks(self) -> None:
        """Load existing tracks from CSV files to populate seen IDs/URLs."""
        logger.info("Loading existing tracks from CSV files...")
        
        # Load from overall CSV
        overall_csv = self.csv_dir / "dataset_overall.csv"
        if overall_csv.exists():
            with overall_csv.open('r', encoding='utf-8', newline='') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    track_id = row.get('id')
                    source_url = row.get('url')
                    if track_id:
                        self.seen_ids.add(track_id)
                    if source_url:
                        self.seen_urls.add(source_url)
        
        logger.info("Loaded %d IDs and %d URLs from existing datasets", 
                   len(self.seen_ids), len(self.seen_urls))

    def scan_metadata_files(self) -> List[Dict]:
        """Scan all JSON metadata files in genre directories.
        
        Returns:
            List of metadata dictionaries
        """
        metadata_list = []
        
        # Scan all genre directories
        for genre_dir in self.output_dir.iterdir():
            if not genre_dir.is_dir() or genre_dir.name == "datasets" or genre_dir.name == "reports":
                continue
            
            # Find all JSON files
            for json_file in genre_dir.glob("*.json"):
                try:
                    with json_file.open('r', encoding='utf-8') as f:
                        metadata = json.load(f)
                        metadata['_audio_file'] = json_file.with_suffix('.mp3').name
                        metadata['_genre_dir'] = genre_dir.name
                        metadata_list.append(metadata)
                except Exception as exc:
                    logger.warning("Failed to read metadata from %s: %s", json_file, exc)
        
        logger.info("Found %d metadata files", len(metadata_list))
        return metadata_list

    def generate_csv(self, genre: str = None) -> Path:
        """Generate CSV dataset file for a specific genre or overall.
        
        Args:
            genre: Genre name (None for overall dataset)
            
        Returns:
            Path to generated CSV file
        """
        if genre:
            csv_file = self.csv_dir / f"dataset_{genre.lower()}.csv"
            genre_dir = self.output_dir / genre
            
            if not genre_dir.exists():
                logger.warning("Genre directory not found: %s", genre_dir)
                return csv_file
            
            # Collect metadata from this genre
            metadata_list = []
            for json_file in genre_dir.glob("*.json"):
                try:
                    with json_file.open('r', encoding='utf-8') as f:
                        metadata = json.load(f)
                        metadata['_audio_file'] = json_file.with_suffix('.mp3').name
                        metadata_list.append(metadata)
                except Exception as exc:
                    logger.warning("Failed to read %s: %s", json_file, exc)
        
        else:
            # Overall dataset - scan all genres
            csv_file = self.csv_dir / "dataset_overall.csv"
            metadata_list = self.scan_metadata_files()
        
        if not metadata_list:
            logger.warning("No metadata found for genre=%s", genre or "overall")
            return csv_file
        
        # Write CSV
        fieldnames = ['id', 'title', 'artist', 'genre', 'duration', 'duration_sec', 
                     'url', 'license', 'uuid', 'audio_file']
        
        with csv_file.open('w', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            
            for metadata in metadata_list:
                row = {
                    'id': metadata.get('id', ''),
                    'title': metadata.get('title', ''),
                    'artist': metadata.get('artist', 'Unknown'),
                    'genre': metadata.get('genre', metadata.get('_genre_dir', 'unknown')),
                    'duration': metadata.get('duration', 0),
                    'duration_sec': metadata.get('duration_sec', 
                                                 round((metadata.get('duration', 0) or 0) / 1000, 2)),
                    'url': metadata.get('source_url', ''),
                    'license': metadata.get('license', 'unknown'),
                    'uuid': metadata.get('uuid', ''),
                    'audio_file': metadata.get('_audio_file', ''),
                }
                writer.writerow(row)
        
        logger.info("Generated CSV dataset: %s (%d tracks)", csv_file, len(metadata_list))
        return csv_file

    def generate_all_csvs(self) -> Dict[str, Path]:
        """Generate CSV files for all genres and overall dataset.
        
        Returns:
            Dictionary mapping genre names to CSV file paths
        """
        csv_files = {}
        
        # Generate per-genre CSVs
        for genre_dir in self.output_dir.iterdir():
            if not genre_dir.is_dir() or genre_dir.name == "datasets" or genre_dir.name == "reports":
                continue
            
            genre = genre_dir.name
            csv_path = self.generate_csv(genre=genre)
            csv_files[genre] = csv_path
        
        # Generate overall CSV
        overall_csv = self.generate_csv(genre=None)
        csv_files['_overall'] = overall_csv
        
        logger.info("Generated %d CSV files", len(csv_files))
        return csv_files

    def validate_dataset(self) -> Dict[str, any]:
        """Validate dataset integrity.
        
        Returns:
            Dictionary with validation results
        """
        metadata_list = self.scan_metadata_files()
        
        # Check for duplicates
        ids_seen = set()
        urls_seen = set()
        duplicates_by_id = []
        duplicates_by_url = []
        
        for metadata in metadata_list:
            track_id = metadata.get('id')
            source_url = metadata.get('source_url')
            
            if track_id:
                if track_id in ids_seen:
                    duplicates_by_id.append(track_id)
                ids_seen.add(track_id)
            
            if source_url:
                if source_url in urls_seen:
                    duplicates_by_url.append(source_url)
                urls_seen.add(source_url)
        
        # Check for missing audio files
        missing_audio = []
        for metadata in metadata_list:
            audio_file = self.output_dir / metadata.get('_genre_dir', '') / metadata.get('_audio_file', '')
            if not audio_file.exists():
                missing_audio.append(str(audio_file))
        
        results = {
            'total_tracks': len(metadata_list),
            'unique_ids': len(ids_seen),
            'unique_urls': len(urls_seen),
            'duplicates_by_id': len(duplicates_by_id),
            'duplicates_by_url': len(duplicates_by_url),
            'missing_audio_files': len(missing_audio),
            'duplicate_ids': duplicates_by_id[:10],  # First 10
            'duplicate_urls': duplicates_by_url[:10],  # First 10
            'missing_files': missing_audio[:10],  # First 10
        }
        
        logger.info("Dataset validation: %d tracks, %d unique IDs, %d duplicates", 
                   results['total_tracks'], results['unique_ids'], results['duplicates_by_id'])
        
        return results
