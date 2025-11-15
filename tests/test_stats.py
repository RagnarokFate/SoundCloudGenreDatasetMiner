"""
Tests for the dataset statistics module.
"""

import pytest
import json
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock
from sc_downloader.stats import (
    DatasetStats,
    StatsGenerator
)


@pytest.fixture
def sample_stats():
    """Create sample statistics for testing."""
    return DatasetStats(
        total_tracks=100,
        total_size_bytes=524288000,  # 500 MB
        total_duration_seconds=18000,  # 5 hours
        genres={'rock': 40, 'jazz': 30, 'electronic': 20, 'classical': 10},
        duration_stats={
            'min': 30.0,
            'max': 600.0,
            'mean': 180.0,
            'median': 175.0,
            'std': 45.5
        },
        license_distribution={'cc-by': 60, 'cc-by-sa': 30, 'unknown': 10},
        sample_rate_distribution={44100: 80, 48000: 20},
        format_distribution={'mp3': 70, 'wav': 20, 'flac': 10}
    )


@pytest.fixture
def temp_dataset(tmp_path):
    """Create a temporary dataset with audio files and metadata."""
    # Create directory structure
    rock_dir = tmp_path / "output" / "rock"
    jazz_dir = tmp_path / "output" / "jazz"
    rock_dir.mkdir(parents=True)
    jazz_dir.mkdir(parents=True)
    
    # Create fake audio files with metadata
    for i in range(3):
        # Rock track
        audio_file = rock_dir / f"track{i}.mp3"
        audio_file.write_bytes(b"fake audio data" * 1000)
        
        metadata_file = audio_file.with_suffix(".mp3.json")
        metadata = {
            "id": f"rock_{i}",
            "title": f"Rock Song {i}",
            "genre": "rock",
            "duration_ms": 180000 + (i * 10000),
            "license": "cc-by"
        }
        metadata_file.write_text(json.dumps(metadata))
        
        # Jazz track
        audio_file = jazz_dir / f"track{i}.mp3"
        audio_file.write_bytes(b"fake audio data" * 800)
        
        metadata_file = audio_file.with_suffix(".mp3.json")
        metadata = {
            "id": f"jazz_{i}",
            "title": f"Jazz Song {i}",
            "genre": "jazz",
            "duration_ms": 200000 + (i * 5000),
            "license": "cc-by-sa"
        }
        metadata_file.write_text(json.dumps(metadata))
    
    return tmp_path / "output"


class TestDatasetStats:
    """Test suite for DatasetStats class."""
    
    def test_total_size_mb(self, sample_stats):
        """Test MB size calculation."""
        assert sample_stats.total_size_mb == 500.0
    
    def test_total_size_gb(self, sample_stats):
        """Test GB size calculation."""
        assert sample_stats.total_size_gb == pytest.approx(0.49, rel=0.1)
    
    def test_total_duration_hours(self, sample_stats):
        """Test duration hours calculation."""
        assert sample_stats.total_duration_hours == 5.0
    
    def test_avg_track_size_mb(self, sample_stats):
        """Test average track size calculation."""
        assert sample_stats.avg_track_size_mb == 5.0
    
    def test_avg_track_duration_seconds(self, sample_stats):
        """Test average duration calculation."""
        assert sample_stats.avg_track_duration_seconds == 180.0
    
    def test_to_dict(self, sample_stats):
        """Test conversion to dictionary."""
        data = sample_stats.to_dict()
        
        assert data['total_tracks'] == 100
        assert data['total_size_mb'] == 500.0
        assert data['total_duration_hours'] == 5.0
        assert 'genres' in data
        assert 'duration_stats' in data
    
    def test_summary(self, sample_stats):
        """Test summary text generation."""
        summary = sample_stats.summary()
        
        assert "DATASET STATISTICS SUMMARY" in summary
        assert "Total Tracks: 100" in summary
        assert "rock: 40 tracks" in summary
        assert "cc-by: 60 tracks" in summary
    
    def test_empty_dataset_averages(self):
        """Test average calculations with zero tracks."""
        stats = DatasetStats(
            total_tracks=0,
            total_size_bytes=0,
            total_duration_seconds=0,
            genres={},
            duration_stats={},
            license_distribution={},
            sample_rate_distribution={},
            format_distribution={}
        )
        
        assert stats.avg_track_size_mb == 0.0
        assert stats.avg_track_duration_seconds == 0.0


class TestStatsGenerator:
    """Test suite for StatsGenerator class."""
    
    def test_init_with_valid_directory(self, temp_dataset):
        """Test initialization with valid directory."""
        generator = StatsGenerator(temp_dataset)
        assert generator.output_dir == temp_dataset
    
    def test_init_with_invalid_directory(self):
        """Test initialization with invalid directory."""
        with pytest.raises(ValueError, match="Output directory not found"):
            StatsGenerator(Path("nonexistent"))
    
    def test_generate_stats(self, temp_dataset):
        """Test statistics generation."""
        generator = StatsGenerator(temp_dataset)
        stats = generator.generate_stats()
        
        assert stats.total_tracks == 6  # 3 rock + 3 jazz
        assert 'rock' in stats.genres
        assert 'jazz' in stats.genres
        assert stats.genres['rock'] == 3
        assert stats.genres['jazz'] == 3
        assert 'cc-by' in stats.license_distribution
        assert 'cc-by-sa' in stats.license_distribution
        assert stats.total_size_bytes > 0
        assert stats.total_duration_seconds > 0
    
    def test_generate_stats_duration_calculations(self, temp_dataset):
        """Test duration statistics calculations."""
        generator = StatsGenerator(temp_dataset)
        stats = generator.generate_stats()
        
        assert stats.duration_stats['min'] > 0
        assert stats.duration_stats['max'] > stats.duration_stats['min']
        assert stats.duration_stats['mean'] > 0
        assert stats.duration_stats['median'] > 0
    
    def test_generate_stats_empty_directory(self, tmp_path):
        """Test statistics generation with empty directory."""
        empty_dir = tmp_path / "empty"
        empty_dir.mkdir()
        
        generator = StatsGenerator(empty_dir)
        stats = generator.generate_stats()
        
        assert stats.total_tracks == 0
        assert stats.total_size_bytes == 0
        assert len(stats.genres) == 0
    
    def test_generate_stats_without_metadata(self, tmp_path):
        """Test statistics generation when metadata files are missing."""
        audio_dir = tmp_path / "output"
        audio_dir.mkdir()
        
        # Create audio files without metadata
        for i in range(3):
            audio_file = audio_dir / f"track{i}.mp3"
            audio_file.write_bytes(b"fake audio data" * 1000)
        
        generator = StatsGenerator(audio_dir)
        stats = generator.generate_stats()
        
        assert stats.total_tracks == 3
        assert stats.total_size_bytes > 0
        # Without metadata, should still count files but have limited info
    
    def test_export_json(self, temp_dataset, sample_stats, tmp_path):
        """Test JSON export."""
        generator = StatsGenerator(temp_dataset)
        output_path = tmp_path / "stats.json"
        
        result_path = generator.export_json(sample_stats, output_path)
        
        assert result_path.exists()
        assert result_path == output_path
        
        # Verify JSON content
        with open(result_path) as f:
            data = json.load(f)
        
        assert data['total_tracks'] == 100
        assert 'genres' in data
        assert 'duration_stats' in data
    
    def test_export_csv_with_pandas(self, temp_dataset, sample_stats, tmp_path):
        """Test CSV export when pandas is available."""
        try:
            import pandas as pd
            
            generator = StatsGenerator(temp_dataset)
            output_path = tmp_path / "stats.csv"
            
            result_path = generator.export_csv(sample_stats, output_path)
            
            assert result_path.exists()
            assert result_path == output_path
            
            # Verify CSV can be read
            df = pd.read_csv(result_path)
            assert len(df) > 0
            assert 'Metric' in df.columns
            assert 'Value' in df.columns
        except ImportError:
            pytest.skip("pandas not available")
    
    def test_export_csv_without_pandas(self, temp_dataset, sample_stats, tmp_path):
        """Test CSV export raises error when pandas is not available."""
        with patch('sc_downloader.stats.PANDAS_AVAILABLE', False):
            generator = StatsGenerator(temp_dataset)
            output_path = tmp_path / "stats.csv"
            
            with pytest.raises(ImportError, match="pandas is required"):
                generator.export_csv(sample_stats, output_path)
    
    def test_export_html_with_jinja2(self, temp_dataset, sample_stats, tmp_path):
        """Test HTML export when jinja2 is available."""
        try:
            import jinja2
            
            generator = StatsGenerator(temp_dataset)
            output_path = tmp_path / "stats.html"
            
            result_path = generator.export_html(sample_stats, output_path)
            
            assert result_path.exists()
            assert result_path == output_path
            
            # Verify HTML content
            content = result_path.read_text(encoding='utf-8')
            assert '<!DOCTYPE html>' in content
            assert 'Dataset Statistics Report' in content
            assert 'Total Tracks' in content
        except ImportError:
            pytest.skip("jinja2 not available")
    
    def test_export_html_without_jinja2(self, temp_dataset, sample_stats, tmp_path):
        """Test HTML export raises error when jinja2 is not available."""
        with patch('sc_downloader.stats.JINJA2_AVAILABLE', False):
            generator = StatsGenerator(temp_dataset)
            output_path = tmp_path / "stats.html"
            
            with pytest.raises(ImportError, match="jinja2 is required"):
                generator.export_html(sample_stats, output_path)
    
    def test_plot_distribution_with_matplotlib(self, temp_dataset, sample_stats, tmp_path):
        """Test plot generation when matplotlib is available."""
        try:
            import matplotlib.pyplot as plt
            
            generator = StatsGenerator(temp_dataset)
            plot_dir = tmp_path / "plots"
            
            plot_files = generator.plot_distribution(sample_stats, plot_dir)
            
            assert len(plot_files) > 0
            for plot_file in plot_files:
                assert plot_file.exists()
                assert plot_file.suffix == '.png'
        except ImportError:
            pytest.skip("matplotlib not available")
    
    def test_plot_distribution_without_matplotlib(self, temp_dataset, sample_stats, tmp_path):
        """Test plot generation raises error when matplotlib is not available."""
        with patch('sc_downloader.stats.MATPLOTLIB_AVAILABLE', False):
            generator = StatsGenerator(temp_dataset)
            plot_dir = tmp_path / "plots"
            
            with pytest.raises(ImportError, match="matplotlib is required"):
                generator.plot_distribution(sample_stats, plot_dir)
    
    def test_export_creates_parent_directories(self, temp_dataset, sample_stats, tmp_path):
        """Test that export functions create parent directories if needed."""
        generator = StatsGenerator(temp_dataset)
        nested_path = tmp_path / "deep" / "nested" / "path" / "stats.json"
        
        result_path = generator.export_json(sample_stats, nested_path)
        
        assert result_path.exists()
        assert result_path.parent.exists()
    
    def test_format_distribution_tracking(self, tmp_path):
        """Test tracking of different audio formats."""
        dataset_dir = tmp_path / "output"
        dataset_dir.mkdir()
        
        # Create files with different formats
        (dataset_dir / "track1.mp3").write_bytes(b"fake audio")
        (dataset_dir / "track2.wav").write_bytes(b"fake audio")
        (dataset_dir / "track3.flac").write_bytes(b"fake audio")
        
        generator = StatsGenerator(dataset_dir)
        stats = generator.generate_stats()
        
        assert 'mp3' in stats.format_distribution
        assert 'wav' in stats.format_distribution
        assert 'flac' in stats.format_distribution
        assert stats.format_distribution['mp3'] == 1
        assert stats.format_distribution['wav'] == 1
        assert stats.format_distribution['flac'] == 1
