"""
Audio analysis and metadata enrichment module.

This module provides functionality to extract advanced audio features
such as BPM, musical key, energy, and spectral characteristics.
"""

import logging
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Optional
import json

try:
    import librosa
    import numpy as np
    LIBROSA_AVAILABLE = True
except ImportError:
    LIBROSA_AVAILABLE = False

logger = logging.getLogger(__name__)


@dataclass
class AudioFeatures:
    """Container for extracted audio features."""
    bpm: float
    key: str
    key_confidence: float
    energy: float
    loudness_db: float
    spectral_centroid: float
    spectral_rolloff: float
    zero_crossing_rate: float
    
    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return asdict(self)


class AudioAnalyzer:
    """
    Analyzes audio files to extract musical features.
    
    Supports extraction of tempo (BPM), key, energy metrics,
    and spectral characteristics using librosa.
    """
    
    # Musical key mapping (0-11 corresponds to C, C#, D, ..., B)
    KEY_NAMES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']
    
    def __init__(self, sample_rate: int = 22050):
        """
        Initialize the audio analyzer.
        
        Args:
            sample_rate: Target sample rate for analysis (default: 22050 Hz).
        
        Raises:
            ImportError: If librosa is not available.
        """
        if not LIBROSA_AVAILABLE:
            raise ImportError(
                "librosa is required for audio analysis. "
                "Install with: pip install librosa"
            )
        
        self.sample_rate = sample_rate
    
    def analyze(self, audio_path: Path) -> AudioFeatures:
        """
        Extract comprehensive audio features from a file.
        
        Args:
            audio_path: Path to the audio file.
            
        Returns:
            AudioFeatures: Extracted features.
            
        Raises:
            FileNotFoundError: If audio file doesn't exist.
            Exception: If analysis fails.
        """
        if not audio_path.exists():
            raise FileNotFoundError(f"Audio file not found: {audio_path}")
        
        logger.info(f"Analyzing audio features: {audio_path.name}")
        
        try:
            # Load audio file
            y, sr = librosa.load(str(audio_path), sr=self.sample_rate)
            
            # Extract BPM (tempo)
            tempo, beat_frames = librosa.beat.beat_track(y=y, sr=sr)
            bpm = float(tempo)
            
            # Estimate musical key with confidence
            key_str, key_conf = self._estimate_key(y, sr)
            
            # Calculate energy (RMS)
            rms = librosa.feature.rms(y=y)[0]
            energy = float(np.mean(rms))
            
            # Calculate loudness (in dB)
            loudness_db = float(librosa.amplitude_to_db(rms).mean())
            
            # Spectral features
            spectral_centroids = librosa.feature.spectral_centroid(y=y, sr=sr)[0]
            spectral_centroid = float(np.mean(spectral_centroids))
            
            spectral_rolloff_vals = librosa.feature.spectral_rolloff(y=y, sr=sr)[0]
            spectral_rolloff = float(np.mean(spectral_rolloff_vals))
            
            zcr = librosa.feature.zero_crossing_rate(y)[0]
            zero_crossing_rate = float(np.mean(zcr))
            
            features = AudioFeatures(
                bpm=round(bpm, 2),
                key=key_str,
                key_confidence=round(key_conf, 4),
                energy=round(energy, 6),
                loudness_db=round(loudness_db, 2),
                spectral_centroid=round(spectral_centroid, 2),
                spectral_rolloff=round(spectral_rolloff, 2),
                zero_crossing_rate=round(zero_crossing_rate, 6)
            )
            
            logger.info(f"Analysis complete: BPM={features.bpm}, Key={features.key}")
            return features
            
        except Exception as e:
            logger.error(f"Failed to analyze {audio_path.name}: {e}")
            raise
    
    def _estimate_key(self, y: np.ndarray, sr: int) -> tuple[str, float]:
        """
        Estimate the musical key of the audio.
        
        Uses chroma features and pitch class profile matching.
        
        Args:
            y: Audio time series.
            sr: Sample rate.
            
        Returns:
            tuple: (key_name, confidence) where key is like 'C', 'G#', etc.
        """
        try:
            # Compute chroma features
            chroma = librosa.feature.chroma_cqt(y=y, sr=sr)
            
            # Average chroma across time
            chroma_mean = np.mean(chroma, axis=1)
            
            # Find the pitch class with maximum energy
            key_idx = int(np.argmax(chroma_mean))
            
            # Calculate confidence (ratio of max to mean)
            max_val = chroma_mean[key_idx]
            mean_val = np.mean(chroma_mean)
            confidence = float(max_val / mean_val) if mean_val > 0 else 0.0
            # Normalize confidence to 0-1 range
            confidence = min(1.0, confidence / 2.0)
            
            # Map to key name
            key_name = self.KEY_NAMES[key_idx]
            
            return key_name, confidence
            
        except Exception as e:
            logger.debug(f"Key estimation failed: {e}")
            return "Unknown", 0.0
    
    def analyze_batch(self, directory: Path, recursive: bool = False) -> dict[str, AudioFeatures]:
        """
        Analyze all audio files in a directory.
        
        Args:
            directory: Directory containing audio files.
            recursive: Whether to search subdirectories.
            
        Returns:
            dict: Mapping of file paths to extracted features.
        """
        if not directory.exists():
            raise ValueError(f"Directory not found: {directory}")
        
        audio_extensions = {'.mp3', '.wav', '.flac', '.ogg', '.m4a'}
        results = {}
        
        # Find all audio files
        if recursive:
            audio_files = [f for ext in audio_extensions for f in directory.rglob(f'*{ext}')]
        else:
            audio_files = [f for ext in audio_extensions for f in directory.glob(f'*{ext}')]
        
        logger.info(f"Found {len(audio_files)} audio files to analyze")
        
        for audio_file in audio_files:
            try:
                features = self.analyze(audio_file)
                results[str(audio_file)] = features
            except Exception as e:
                logger.error(f"Failed to analyze {audio_file.name}: {e}")
                continue
        
        logger.info(f"Batch analysis complete: {len(results)}/{len(audio_files)} successful")
        return results
    
    def enrich_metadata(self, audio_path: Path, features: Optional[AudioFeatures] = None) -> Path:
        """
        Add extracted features to the track's metadata JSON file.
        
        Args:
            audio_path: Path to the audio file.
            features: Pre-computed features (will analyze if None).
            
        Returns:
            Path: Path to the updated metadata file.
        """
        # Find or create metadata file
        metadata_path = audio_path.with_suffix(f"{audio_path.suffix}.json")
        
        # Extract features if not provided
        if features is None:
            features = self.analyze(audio_path)
        
        # Load existing metadata or create new
        if metadata_path.exists():
            with open(metadata_path, 'r', encoding='utf-8') as f:
                metadata = json.load(f)
        else:
            metadata = {"file": audio_path.name}
        
        # Add audio features
        metadata['audio_features'] = features.to_dict()
        
        # Write updated metadata
        with open(metadata_path, 'w', encoding='utf-8') as f:
            json.dump(metadata, f, indent=2)
        
        logger.info(f"Enriched metadata: {metadata_path.name}")
        return metadata_path


def analyze_audio_file(audio_path: Path, sample_rate: int = 22050) -> AudioFeatures:
    """
    Convenience function to analyze a single audio file.
    
    Args:
        audio_path: Path to the audio file.
        sample_rate: Target sample rate for analysis.
        
    Returns:
        AudioFeatures: Extracted features.
    """
    analyzer = AudioAnalyzer(sample_rate=sample_rate)
    return analyzer.analyze(audio_path)
