"""Tests for audio_analysis module"""

import json
from pathlib import Path
from unittest.mock import MagicMock, mock_open, patch

import numpy as np
import pytest

from sc_downloader.audio_analysis import AudioAnalyzer, AudioFeatures


@pytest.fixture
def analyzer():
    """Create AudioAnalyzer instance"""
    return AudioAnalyzer(sample_rate=22050)


@pytest.fixture
def sample_audio_data():
    """Create sample audio data"""
    duration = 2.0  # seconds
    sr = 22050
    samples = int(duration * sr)
    # Generate simple sine wave
    t = np.linspace(0, duration, samples)
    y = np.sin(2 * np.pi * 440 * t)  # 440 Hz (A note)
    return y, sr


@pytest.fixture
def sample_features():
    """Create sample AudioFeatures"""
    return AudioFeatures(
        bpm=120.0,
        key="C",
        key_confidence=0.85,
        energy=0.65,
        loudness_db=-12.5,
        spectral_centroid=2500.0,
        spectral_rolloff=5000.0,
        zero_crossing_rate=0.15,
    )


class TestAudioFeatures:
    """Test AudioFeatures dataclass"""

    def test_create_features(self, sample_features):
        """Test creating AudioFeatures"""
        assert sample_features.bpm == 120.0
        assert sample_features.key == "C"
        assert sample_features.key_confidence == 0.85
        assert sample_features.energy == 0.65

    def test_features_to_dict(self, sample_features):
        """Test converting features to dictionary"""
        from dataclasses import asdict

        features_dict = asdict(sample_features)
        assert features_dict["bpm"] == 120.0
        assert features_dict["key"] == "C"
        assert features_dict["spectral_centroid"] == 2500.0


class TestAudioAnalyzer:
    """Test AudioAnalyzer class"""

    def test_initialization(self):
        """Test AudioAnalyzer initialization"""
        analyzer = AudioAnalyzer(sample_rate=22050)
        assert analyzer.sample_rate == 22050

        # Test default sample rate
        analyzer_default = AudioAnalyzer()
        assert analyzer_default.sample_rate == 22050

    @patch("librosa.load")
    @patch("librosa.beat.beat_track")
    @patch("librosa.feature.chroma_cqt")
    @patch("librosa.feature.rms")
    @patch("librosa.amplitude_to_db")
    @patch("librosa.feature.spectral_centroid")
    @patch("librosa.feature.spectral_rolloff")
    @patch("librosa.feature.zero_crossing_rate")
    def test_analyze(
        self,
        mock_zcr,
        mock_rolloff,
        mock_centroid,
        mock_amp_to_db,
        mock_rms,
        mock_chroma,
        mock_beat,
        mock_load,
        analyzer,
        sample_audio_data,
        tmp_path,
    ):
        """Test analyzing audio file"""
        # Setup mocks
        y, sr = sample_audio_data
        mock_load.return_value = (y, sr)
        mock_beat.return_value = (120.0, np.array([0, 22050]))  # 120 BPM
        mock_chroma.return_value = np.random.rand(12, 100)  # 12 pitch classes
        mock_rms.return_value = np.array([[0.5, 0.6, 0.7]])
        mock_amp_to_db.return_value = np.array([-12.5, -11.0, -10.5])
        mock_centroid.return_value = np.array([[2500.0, 2600.0, 2700.0]])
        mock_rolloff.return_value = np.array([[5000.0, 5100.0, 5200.0]])
        mock_zcr.return_value = np.array([[0.15, 0.16, 0.14]])

        # Create test audio file
        audio_file = tmp_path / "test.mp3"
        audio_file.touch()

        # Analyze
        features = analyzer.analyze(audio_file)

        # Verify results
        assert isinstance(features, AudioFeatures)
        assert features.bpm == 120.0
        assert features.key in [
            "C",
            "C#",
            "D",
            "D#",
            "E",
            "F",
            "F#",
            "G",
            "G#",
            "A",
            "A#",
            "B",
        ]
        assert 0.0 <= features.key_confidence <= 1.0
        assert features.energy > 0
        assert features.loudness_db < 0
        assert features.spectral_centroid > 0
        assert features.spectral_rolloff > 0
        assert 0.0 <= features.zero_crossing_rate <= 1.0

        # Verify librosa calls
        mock_load.assert_called_once_with(str(audio_file), sr=22050)
        mock_beat.assert_called_once()
        mock_chroma.assert_called_once()

    def test_analyze_file_not_found(self, analyzer):
        """Test analyze with non-existent file"""
        with pytest.raises(FileNotFoundError):
            analyzer.analyze(Path("nonexistent.mp3"))

    @patch("librosa.load")
    def test_analyze_invalid_audio(self, mock_load, analyzer, tmp_path):
        """Test analyze with invalid audio file"""
        mock_load.side_effect = Exception("Invalid audio format")

        audio_file = tmp_path / "invalid.mp3"
        audio_file.touch()

        with pytest.raises(Exception):
            analyzer.analyze(audio_file)

    def test_estimate_key(self, analyzer):
        """Test key estimation from chroma features"""
        # Create chroma with strong C major profile
        chroma = np.zeros((12, 100))
        chroma[0, :] = 0.9  # C
        chroma[4, :] = 0.7  # E
        chroma[7, :] = 0.8  # G

        # Create dummy audio for testing
        y = np.random.randn(22050)  # 1 second
        sr = 22050
        
        with patch('librosa.feature.chroma_cqt', return_value=chroma):
            key, confidence = analyzer._estimate_key(y, sr)

        assert key == "C"
        assert 0.0 <= confidence <= 1.0

    def test_estimate_key_all_pitches(self, analyzer):
        """Test key estimation returns valid pitch classes"""
        expected_keys = [
            "C",
            "C#",
            "D",
            "D#",
            "E",
            "F",
            "F#",
            "G",
            "G#",
            "A",
            "A#",
            "B",
        ]

        y = np.random.randn(22050)
        sr = 22050

        for i in range(12):
            chroma = np.zeros((12, 100))
            chroma[i, :] = 1.0  # Strong presence of one pitch
            
            with patch('librosa.feature.chroma_cqt', return_value=chroma):
                key, confidence = analyzer._estimate_key(y, sr)

            assert key in expected_keys
            assert 0.0 <= confidence <= 1.0

    @patch.object(AudioAnalyzer, "analyze")
    def test_analyze_batch(self, mock_analyze, analyzer, tmp_path, sample_features):
        """Test batch analysis"""
        # Create test files
        audio_dir = tmp_path / "audio"
        audio_dir.mkdir()
        (audio_dir / "track1.mp3").touch()
        (audio_dir / "track2.mp3").touch()
        (audio_dir / "track3.wav").touch()
        (audio_dir / "not_audio.txt").touch()  # Should be skipped

        # Mock analyze to return sample features
        mock_analyze.return_value = sample_features

        # Analyze batch
        results = analyzer.analyze_batch(audio_dir)

        # Verify results
        assert len(results) == 3  # Only audio files
        assert all(isinstance(f, AudioFeatures) for f in results.values())
        assert mock_analyze.call_count == 3

    def test_analyze_batch_empty_directory(self, analyzer, tmp_path):
        """Test batch analysis with empty directory"""
        empty_dir = tmp_path / "empty"
        empty_dir.mkdir()

        results = analyzer.analyze_batch(empty_dir)

        assert len(results) == 0

    def test_analyze_batch_no_audio_files(self, analyzer, tmp_path):
        """Test batch analysis with no audio files"""
        dir_path = tmp_path / "no_audio"
        dir_path.mkdir()
        (dir_path / "text.txt").touch()
        (dir_path / "image.jpg").touch()

        results = analyzer.analyze_batch(dir_path)

        assert len(results) == 0

    @patch.object(AudioAnalyzer, "analyze")
    def test_analyze_batch_with_errors(self, mock_analyze, analyzer, tmp_path):
        """Test batch analysis with some files failing"""
        audio_dir = tmp_path / "audio"
        audio_dir.mkdir()
        (audio_dir / "track1.mp3").touch()
        (audio_dir / "track2.mp3").touch()

        # First file succeeds, second fails
        mock_analyze.side_effect = [
            AudioFeatures(
                bpm=120.0,
                key="C",
                key_confidence=0.8,
                energy=0.5,
                loudness_db=-10.0,
                spectral_centroid=2000.0,
                spectral_rolloff=4000.0,
                zero_crossing_rate=0.1,
            ),
            Exception("Analysis failed"),
        ]

        results = analyzer.analyze_batch(audio_dir)

        # Should return only successful analysis
        assert len(results) == 1

    @patch.object(AudioAnalyzer, "analyze")
    def test_enrich_metadata(self, mock_analyze, analyzer, tmp_path, sample_features):
        """Test enriching metadata JSON file"""
        # Create audio file and metadata
        audio_file = tmp_path / "track.mp3"
        audio_file.touch()

        metadata_file = tmp_path / "track.json"
        metadata = {"id": "123", "title": "Test Track", "duration": 180000}
        metadata_file.write_text(json.dumps(metadata, indent=2))

        # Mock analysis
        mock_analyze.return_value = sample_features

        # Enrich metadata
        analyzer.enrich_metadata(audio_file)

        # Verify enriched metadata
        enriched = json.loads(metadata_file.read_text())
        assert "audio_features" in enriched
        assert enriched["audio_features"]["bpm"] == 120.0
        assert enriched["audio_features"]["key"] == "C"
        assert enriched["audio_features"]["energy"] == 0.65

        # Original metadata should be preserved
        assert enriched["id"] == "123"
        assert enriched["title"] == "Test Track"

    def test_enrich_metadata_no_json(self, analyzer, tmp_path):
        """Test enrich_metadata when JSON file doesn't exist"""
        audio_file = tmp_path / "track.mp3"
        audio_file.touch()

        with pytest.raises(FileNotFoundError):
            analyzer.enrich_metadata(audio_file)

    @patch.object(AudioAnalyzer, "analyze")
    def test_enrich_metadata_invalid_json(self, mock_analyze, analyzer, tmp_path):
        """Test enrich_metadata with invalid JSON file"""
        audio_file = tmp_path / "track.mp3"
        audio_file.touch()

        metadata_file = tmp_path / "track.json"
        metadata_file.write_text("{ invalid json }")

        with pytest.raises(json.JSONDecodeError):
            analyzer.enrich_metadata(audio_file)

    @patch.object(AudioAnalyzer, "analyze")
    def test_enrich_metadata_analysis_failure(
        self, mock_analyze, analyzer, tmp_path
    ):
        """Test enrich_metadata when analysis fails"""
        # Create audio file and metadata
        audio_file = tmp_path / "track.mp3"
        audio_file.touch()

        metadata_file = tmp_path / "track.json"
        metadata_file.write_text(json.dumps({"id": "123"}))

        # Mock analysis failure
        mock_analyze.side_effect = Exception("Analysis failed")

        with pytest.raises(Exception):
            analyzer.enrich_metadata(audio_file)

    @patch.object(AudioAnalyzer, "analyze")
    def test_enrich_metadata_preserves_existing_features(
        self, mock_analyze, analyzer, tmp_path, sample_features
    ):
        """Test that enrich_metadata overwrites existing audio_features"""
        audio_file = tmp_path / "track.mp3"
        audio_file.touch()

        metadata_file = tmp_path / "track.json"
        metadata = {
            "id": "123",
            "audio_features": {"old_bpm": 100.0},  # Existing features
        }
        metadata_file.write_text(json.dumps(metadata, indent=2))

        mock_analyze.return_value = sample_features

        analyzer.enrich_metadata(audio_file)

        enriched = json.loads(metadata_file.read_text())
        assert enriched["audio_features"]["bpm"] == 120.0
        assert "old_bpm" not in enriched["audio_features"]


class TestAudioAnalysisIntegration:
    """Integration tests for audio analysis"""

    @patch("librosa.load")
    @patch("librosa.beat.beat_track")
    @patch("librosa.feature.chroma_cqt")
    @patch("librosa.feature.rms")
    @patch("librosa.amplitude_to_db")
    @patch("librosa.feature.spectral_centroid")
    @patch("librosa.feature.spectral_rolloff")
    @patch("librosa.feature.zero_crossing_rate")
    def test_full_analysis_pipeline(
        self,
        mock_zcr,
        mock_rolloff,
        mock_centroid,
        mock_amp_to_db,
        mock_rms,
        mock_chroma,
        mock_beat,
        mock_load,
        tmp_path,
    ):
        """Test complete analysis pipeline"""
        # Setup mocks with realistic values
        y = np.random.randn(44100)  # 2 seconds at 22050 Hz
        sr = 22050
        mock_load.return_value = (y, sr)
        mock_beat.return_value = (128.5, np.array([0, 11025, 22050]))
        mock_chroma.return_value = np.random.rand(12, 100)
        mock_rms.return_value = np.array([[0.3, 0.35, 0.4]])
        mock_amp_to_db.return_value = np.array([-15.0, -14.5, -14.0])
        mock_centroid.return_value = np.array([[3000.0, 3100.0, 3200.0]])
        mock_rolloff.return_value = np.array([[6000.0, 6100.0, 6200.0]])
        mock_zcr.return_value = np.array([[0.12, 0.13, 0.11]])

        # Create test files
        audio_file = tmp_path / "song.mp3"
        audio_file.touch()

        metadata_file = tmp_path / "song.json"
        metadata = {"id": "456", "title": "Test Song", "genre": "Electronic"}
        metadata_file.write_text(json.dumps(metadata, indent=2))

        # Run full pipeline
        analyzer = AudioAnalyzer()
        features = analyzer.analyze(audio_file)
        analyzer.enrich_metadata(audio_file)

        # Verify analysis
        assert features.bpm == 128.5
        assert features.spectral_centroid > 3000

        # Verify enrichment
        enriched = json.loads(metadata_file.read_text())
        assert "audio_features" in enriched
        assert enriched["audio_features"]["bpm"] == 128.5
        assert enriched["title"] == "Test Song"

    def test_key_names_coverage(self):
        """Test that all 12 pitch classes are covered"""
        analyzer = AudioAnalyzer()
        expected_keys = [
            "C",
            "C#",
            "D",
            "D#",
            "E",
            "F",
            "F#",
            "G",
            "G#",
            "A",
            "A#",
            "B",
        ]

        y = np.random.randn(22050)
        sr = 22050

        # Test each key
        for i, expected_key in enumerate(expected_keys):
            chroma = np.zeros((12, 100))
            chroma[i, :] = 1.0

            with patch('librosa.feature.chroma_cqt', return_value=chroma):
                key, _ = analyzer._estimate_key(y, sr)
            assert key == expected_key
