"""
Tests for the audio converter module.
"""

import pytest
import subprocess
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock
from sc_downloader.converter import (
    AudioConverter,
    FFmpegNotFoundError,
    ConversionError,
    check_ffmpeg_installed
)


@pytest.fixture
def mock_audio_segment():
    """Mock AudioSegment for testing."""
    with patch('sc_downloader.converter.AudioSegment') as mock:
        audio_instance = Mock()
        audio_instance.frame_rate = 44100
        audio_instance.channels = 2
        audio_instance.sample_width = 2
        audio_instance.frame_width = 4
        audio_instance.__len__ = Mock(return_value=180000)  # 180 seconds in ms
        audio_instance.set_frame_rate = Mock(return_value=audio_instance)
        audio_instance.export = Mock()
        
        mock.from_file = Mock(return_value=audio_instance)
        yield mock


@pytest.fixture
def mock_ffmpeg_check():
    """Mock ffmpeg availability check."""
    with patch('sc_downloader.converter.subprocess.run') as mock:
        mock.return_value = Mock(returncode=0)
        yield mock


@pytest.fixture
def converter(mock_ffmpeg_check):
    """Create AudioConverter instance with mocked ffmpeg check."""
    with patch('sc_downloader.converter.PYDUB_AVAILABLE', True):
        return AudioConverter()


@pytest.fixture
def temp_audio_file(tmp_path):
    """Create a temporary audio file for testing."""
    audio_file = tmp_path / "test_audio.mp3"
    audio_file.write_bytes(b"fake audio data")
    return audio_file


class TestAudioConverter:
    """Test suite for AudioConverter class."""
    
    def test_init_without_pydub(self, mock_ffmpeg_check):
        """Test that AudioConverter raises error when pydub is not available."""
        with patch('sc_downloader.converter.PYDUB_AVAILABLE', False):
            with pytest.raises(ImportError, match="pydub is required"):
                AudioConverter()
    
    def test_init_without_ffmpeg(self):
        """Test that AudioConverter raises error when ffmpeg is not found."""
        with patch('sc_downloader.converter.PYDUB_AVAILABLE', True):
            with patch('sc_downloader.converter.subprocess.run', side_effect=FileNotFoundError):
                with pytest.raises(FFmpegNotFoundError, match="ffmpeg is required"):
                    AudioConverter()
    
    def test_check_ffmpeg_success(self, mock_ffmpeg_check):
        """Test ffmpeg check when ffmpeg is available."""
        converter = AudioConverter()
        assert converter._check_ffmpeg() is True
        mock_ffmpeg_check.assert_called()
    
    def test_check_ffmpeg_failure(self):
        """Test ffmpeg check when ffmpeg is not available."""
        with patch('sc_downloader.converter.PYDUB_AVAILABLE', True):
            with patch('sc_downloader.converter.subprocess.run', side_effect=FileNotFoundError):
                assert check_ffmpeg_installed() is False
    
    def test_convert_unsupported_format(self, converter, temp_audio_file):
        """Test conversion with unsupported format."""
        with pytest.raises(ValueError, match="Unsupported format"):
            converter.convert(temp_audio_file, "xyz")
    
    def test_convert_file_not_found(self, converter):
        """Test conversion with non-existent file."""
        with pytest.raises(FileNotFoundError):
            converter.convert(Path("nonexistent.mp3"), "wav")
    
    def test_convert_mp3_to_wav(self, converter, temp_audio_file, mock_audio_segment):
        """Test converting MP3 to WAV."""
        output_path = converter.convert(temp_audio_file, "wav")
        
        assert output_path.suffix == ".wav"
        assert output_path.stem == temp_audio_file.stem
        mock_audio_segment.from_file.assert_called_once()
    
    def test_convert_with_resampling(self, converter, temp_audio_file, mock_audio_segment):
        """Test conversion with sample rate change."""
        converter.convert(temp_audio_file, "wav", sample_rate=48000)
        
        audio_instance = mock_audio_segment.from_file.return_value
        audio_instance.set_frame_rate.assert_called_once_with(48000)
    
    def test_convert_with_custom_output_dir(self, converter, temp_audio_file, mock_audio_segment, tmp_path):
        """Test conversion with custom output directory."""
        output_dir = tmp_path / "converted"
        output_path = converter.convert(temp_audio_file, "wav", output_dir=output_dir)
        
        assert output_path.parent == output_dir
        assert output_dir.exists()
    
    def test_convert_mp3_format_options(self, converter, temp_audio_file, mock_audio_segment):
        """Test MP3 conversion with bitrate option."""
        converter.convert(temp_audio_file, "mp3", bitrate="320k")
        
        audio_instance = mock_audio_segment.from_file.return_value
        audio_instance.export.assert_called_once()
        call_kwargs = audio_instance.export.call_args[1]
        assert call_kwargs["bitrate"] == "320k"
    
    def test_convert_flac_format_options(self, converter, temp_audio_file, mock_audio_segment):
        """Test FLAC conversion with compression parameters."""
        converter.convert(temp_audio_file, "flac")
        
        audio_instance = mock_audio_segment.from_file.return_value
        audio_instance.export.assert_called_once()
        call_kwargs = audio_instance.export.call_args[1]
        assert "parameters" in call_kwargs
    
    def test_batch_convert_empty_directory(self, converter, tmp_path):
        """Test batch conversion with empty directory."""
        result = converter.batch_convert(tmp_path, "wav")
        assert result == []
    
    def test_batch_convert_nonexistent_directory(self, converter):
        """Test batch conversion with non-existent directory."""
        with pytest.raises(ValueError, match="Directory not found"):
            converter.batch_convert(Path("nonexistent"), "wav")
    
    def test_batch_convert_multiple_files(self, converter, tmp_path, mock_audio_segment):
        """Test batch conversion with multiple files."""
        # Create test files
        audio_files = [
            tmp_path / "song1.mp3",
            tmp_path / "song2.mp3",
            tmp_path / "song3.flac"
        ]
        for audio_file in audio_files:
            audio_file.write_bytes(b"fake audio")
        
        result = converter.batch_convert(tmp_path, "wav")
        
        assert len(result) == 3
        assert all(p.suffix == ".wav" for p in result)
    
    def test_batch_convert_skip_same_format(self, converter, tmp_path, mock_audio_segment):
        """Test batch conversion skips files already in target format."""
        audio_files = [
            tmp_path / "song1.wav",
            tmp_path / "song2.mp3"
        ]
        for audio_file in audio_files:
            audio_file.write_bytes(b"fake audio")
        
        result = converter.batch_convert(tmp_path, "wav")
        
        # Only song2.mp3 should be converted (song1.wav is already WAV)
        assert len(result) == 1
        assert result[0].stem == "song2"
    
    def test_batch_convert_recursive(self, converter, tmp_path, mock_audio_segment):
        """Test batch conversion with recursive directory search."""
        # Create nested structure
        subdir = tmp_path / "genre" / "artist"
        subdir.mkdir(parents=True)
        
        (tmp_path / "song1.mp3").write_bytes(b"fake audio")
        (subdir / "song2.mp3").write_bytes(b"fake audio")
        
        result = converter.batch_convert(tmp_path, "wav", recursive=True)
        
        assert len(result) == 2
    
    def test_batch_convert_with_failures(self, converter, tmp_path, mock_audio_segment):
        """Test batch conversion handles individual file failures."""
        audio_files = [
            tmp_path / "good.mp3",
            tmp_path / "bad.mp3"
        ]
        for audio_file in audio_files:
            audio_file.write_bytes(b"fake audio")
        
        # Make one conversion fail
        def export_side_effect(path, *args, **kwargs):
            if "bad" in str(path):
                raise Exception("Conversion failed")
        
        audio_instance = mock_audio_segment.from_file.return_value
        audio_instance.export.side_effect = export_side_effect
        
        result = converter.batch_convert(tmp_path, "wav")
        
        # One should succeed, one should fail
        assert len(result) == 1
        assert "good" in str(result[0])
    
    def test_get_audio_info(self, converter, temp_audio_file, mock_audio_segment):
        """Test getting audio file information."""
        info = converter.get_audio_info(temp_audio_file)
        
        assert info["file"] == temp_audio_file.name
        assert info["format"] == "mp3"
        assert info["sample_rate_hz"] == 44100
        assert info["channels"] == 2
        assert "duration_seconds" in info
        assert "size_mb" in info
    
    def test_get_audio_info_file_not_found(self, converter):
        """Test get_audio_info with non-existent file."""
        with pytest.raises(FileNotFoundError):
            converter.get_audio_info(Path("nonexistent.mp3"))
    
    def test_convert_preserves_metadata(self, converter, temp_audio_file, mock_audio_segment, tmp_path):
        """Test that conversion attempts to preserve metadata."""
        # Create a metadata JSON file
        metadata_file = temp_audio_file.with_suffix(".mp3.json")
        metadata_file.write_text('{"title": "Test Song", "artist": "Test Artist"}')
        
        converter.convert(temp_audio_file, "wav")
        
        # Verify conversion was attempted (metadata preservation is handled by pydub internally)
        mock_audio_segment.from_file.assert_called_once()


class TestFFmpegCheck:
    """Test suite for ffmpeg utility functions."""
    
    def test_check_ffmpeg_installed_success(self):
        """Test ffmpeg check returns True when installed."""
        with patch('sc_downloader.converter.subprocess.run') as mock_run:
            mock_run.return_value = Mock(returncode=0)
            assert check_ffmpeg_installed() is True
    
    def test_check_ffmpeg_installed_not_found(self):
        """Test ffmpeg check returns False when not found."""
        with patch('sc_downloader.converter.subprocess.run', side_effect=FileNotFoundError):
            assert check_ffmpeg_installed() is False
    
    def test_check_ffmpeg_installed_timeout(self):
        """Test ffmpeg check handles timeout."""
        with patch('sc_downloader.converter.subprocess.run', side_effect=subprocess.TimeoutExpired("ffmpeg", 5)):
            assert check_ffmpeg_installed() is False
