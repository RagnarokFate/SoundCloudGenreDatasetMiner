"""
Dataset statistics and reporting module for the SoundCloud downloader.

This module provides functionality to generate comprehensive statistics
and reports about downloaded audio datasets.
"""

import json
import logging
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Optional
import sys

try:
    import pandas as pd
    PANDAS_AVAILABLE = True
except ImportError:
    PANDAS_AVAILABLE = False

try:
    import matplotlib
    matplotlib.use('Agg')  # Non-interactive backend
    import matplotlib.pyplot as plt
    MATPLOTLIB_AVAILABLE = True
except ImportError:
    MATPLOTLIB_AVAILABLE = False

try:
    from jinja2 import Template
    JINJA2_AVAILABLE = True
except ImportError:
    JINJA2_AVAILABLE = False

logger = logging.getLogger(__name__)


@dataclass
class DatasetStats:
    """Container for dataset statistics."""
    total_tracks: int
    total_size_bytes: int
    total_duration_seconds: float
    genres: dict[str, int]  # genre -> count
    duration_stats: dict[str, float]  # min, max, mean, median, std
    license_distribution: dict[str, int]  # license -> count
    sample_rate_distribution: dict[int, int]  # sample_rate -> count
    format_distribution: dict[str, int]  # format -> count
    
    @property
    def total_size_mb(self) -> float:
        """Total size in megabytes."""
        return round(self.total_size_bytes / (1024 * 1024), 2)
    
    @property
    def total_size_gb(self) -> float:
        """Total size in gigabytes."""
        return round(self.total_size_bytes / (1024 * 1024 * 1024), 2)
    
    @property
    def total_duration_hours(self) -> float:
        """Total duration in hours."""
        return round(self.total_duration_seconds / 3600, 2)
    
    @property
    def avg_track_size_mb(self) -> float:
        """Average track size in MB."""
        if self.total_tracks == 0:
            return 0.0
        return round(self.total_size_mb / self.total_tracks, 2)
    
    @property
    def avg_track_duration_seconds(self) -> float:
        """Average track duration in seconds."""
        if self.total_tracks == 0:
            return 0.0
        return round(self.total_duration_seconds / self.total_tracks, 2)
    
    def to_dict(self) -> dict:
        """Convert to dictionary with computed properties."""
        data = asdict(self)
        data['total_size_mb'] = self.total_size_mb
        data['total_size_gb'] = self.total_size_gb
        data['total_duration_hours'] = self.total_duration_hours
        data['avg_track_size_mb'] = self.avg_track_size_mb
        data['avg_track_duration_seconds'] = self.avg_track_duration_seconds
        return data
    
    def summary(self) -> str:
        """Generate a text summary of the statistics."""
        lines = [
            "=" * 60,
            "DATASET STATISTICS SUMMARY",
            "=" * 60,
            f"Total Tracks: {self.total_tracks:,}",
            f"Total Size: {self.total_size_mb:,.2f} MB ({self.total_size_gb:.2f} GB)",
            f"Total Duration: {self.total_duration_hours:.2f} hours",
            f"Average Track Size: {self.avg_track_size_mb:.2f} MB",
            f"Average Track Duration: {self.avg_track_duration_seconds:.1f} seconds",
            "",
            "Duration Statistics:",
            f"  Min: {self.duration_stats.get('min', 0):.1f}s",
            f"  Max: {self.duration_stats.get('max', 0):.1f}s",
            f"  Mean: {self.duration_stats.get('mean', 0):.1f}s",
            f"  Median: {self.duration_stats.get('median', 0):.1f}s",
            f"  Std Dev: {self.duration_stats.get('std', 0):.1f}s",
            "",
            f"Genres ({len(self.genres)}):",
        ]
        
        # Sort genres by count
        sorted_genres = sorted(self.genres.items(), key=lambda x: x[1], reverse=True)
        for genre, count in sorted_genres[:10]:
            lines.append(f"  {genre}: {count:,} tracks")
        if len(sorted_genres) > 10:
            lines.append(f"  ... and {len(sorted_genres) - 10} more")
        
        lines.append("")
        lines.append(f"License Distribution ({len(self.license_distribution)}):")
        sorted_licenses = sorted(self.license_distribution.items(), key=lambda x: x[1], reverse=True)
        for license_type, count in sorted_licenses[:5]:
            lines.append(f"  {license_type}: {count:,} tracks")
        
        lines.append("=" * 60)
        return "\n".join(lines)


class StatsGenerator:
    """
    Generates comprehensive statistics and reports for audio datasets.
    """
    
    def __init__(self, output_dir: Path):
        """
        Initialize the stats generator.
        
        Args:
            output_dir: Root directory containing the dataset.
        """
        self.output_dir = Path(output_dir)
        if not self.output_dir.exists():
            raise ValueError(f"Output directory not found: {self.output_dir}")
    
    def generate_stats(self) -> DatasetStats:
        """
        Generate comprehensive statistics for the dataset.
        
        Returns:
            DatasetStats: Statistics object containing all metrics.
        """
        logger.info(f"Generating statistics for {self.output_dir}")
        
        total_tracks = 0
        total_size_bytes = 0
        total_duration_seconds = 0.0
        genres = {}
        durations = []
        licenses = {}
        sample_rates = {}
        formats = {}
        
        # Scan all audio files and their metadata
        audio_extensions = {'.mp3', '.wav', '.flac', '.ogg', '.m4a'}
        
        for audio_file in self.output_dir.rglob('*'):
            if audio_file.suffix.lower() not in audio_extensions:
                continue
            
            if not audio_file.is_file():
                continue
            
            total_tracks += 1
            total_size_bytes += audio_file.stat().st_size
            
            # Try to read metadata JSON
            metadata_file = audio_file.with_suffix(f"{audio_file.suffix}.json")
            if metadata_file.exists():
                try:
                    with open(metadata_file, 'r', encoding='utf-8') as f:
                        metadata = json.load(f)
                    
                    # Extract metrics from metadata
                    duration = metadata.get('duration_ms', 0) / 1000.0
                    if duration > 0:
                        total_duration_seconds += duration
                        durations.append(duration)
                    
                    genre = metadata.get('genre', 'Unknown')
                    genres[genre] = genres.get(genre, 0) + 1
                    
                    license_type = metadata.get('license', 'unknown')
                    licenses[license_type] = licenses.get(license_type, 0) + 1
                    
                except Exception as e:
                    logger.debug(f"Failed to read metadata for {audio_file.name}: {e}")
            
            # Track file format
            file_format = audio_file.suffix.lower().strip('.')
            formats[file_format] = formats.get(file_format, 0) + 1
            
            # Try to get audio properties (requires pydub)
            try:
                from pydub import AudioSegment
                audio = AudioSegment.from_file(str(audio_file))
                sample_rate = audio.frame_rate
                sample_rates[sample_rate] = sample_rates.get(sample_rate, 0) + 1
            except:
                pass  # Skip if pydub not available or file can't be read
        
        # Calculate duration statistics
        if durations:
            if PANDAS_AVAILABLE:
                df = pd.Series(durations)
                duration_stats = {
                    'min': float(df.min()),
                    'max': float(df.max()),
                    'mean': float(df.mean()),
                    'median': float(df.median()),
                    'std': float(df.std())
                }
            else:
                # Fallback without pandas
                duration_stats = {
                    'min': min(durations),
                    'max': max(durations),
                    'mean': sum(durations) / len(durations),
                    'median': sorted(durations)[len(durations) // 2],
                    'std': 0.0  # Can't calculate without numpy/pandas
                }
        else:
            duration_stats = {
                'min': 0.0,
                'max': 0.0,
                'mean': 0.0,
                'median': 0.0,
                'std': 0.0
            }
        
        stats = DatasetStats(
            total_tracks=total_tracks,
            total_size_bytes=total_size_bytes,
            total_duration_seconds=total_duration_seconds,
            genres=genres,
            duration_stats=duration_stats,
            license_distribution=licenses,
            sample_rate_distribution=sample_rates,
            format_distribution=formats
        )
        
        logger.info(f"Statistics generated: {stats.total_tracks} tracks, {stats.total_size_mb} MB")
        return stats
    
    def export_json(self, stats: DatasetStats, output_path: Path) -> Path:
        """
        Export statistics as JSON.
        
        Args:
            stats: Statistics object.
            output_path: Path for the JSON file.
            
        Returns:
            Path: Path to the created JSON file.
        """
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(stats.to_dict(), f, indent=2)
        
        logger.info(f"JSON report exported to {output_path}")
        return output_path
    
    def export_csv(self, stats: DatasetStats, output_path: Path) -> Path:
        """
        Export statistics as CSV.
        
        Args:
            stats: Statistics object.
            output_path: Path for the CSV file.
            
        Returns:
            Path: Path to the created CSV file.
        """
        if not PANDAS_AVAILABLE:
            raise ImportError("pandas is required for CSV export. Install with: pip install pandas")
        
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Create summary DataFrame
        summary_data = {
            'Metric': [
                'Total Tracks',
                'Total Size (MB)',
                'Total Size (GB)',
                'Total Duration (hours)',
                'Avg Track Size (MB)',
                'Avg Track Duration (s)',
                'Min Duration (s)',
                'Max Duration (s)',
                'Mean Duration (s)',
                'Median Duration (s)',
                'Std Duration (s)',
            ],
            'Value': [
                stats.total_tracks,
                stats.total_size_mb,
                stats.total_size_gb,
                stats.total_duration_hours,
                stats.avg_track_size_mb,
                stats.avg_track_duration_seconds,
                stats.duration_stats['min'],
                stats.duration_stats['max'],
                stats.duration_stats['mean'],
                stats.duration_stats['median'],
                stats.duration_stats['std'],
            ]
        }
        
        df = pd.DataFrame(summary_data)
        df.to_csv(output_path, index=False)
        
        logger.info(f"CSV report exported to {output_path}")
        return output_path
    
    def export_html(self, stats: DatasetStats, output_path: Path) -> Path:
        """
        Export statistics as HTML report.
        
        Args:
            stats: Statistics object.
            output_path: Path for the HTML file.
            
        Returns:
            Path: Path to the created HTML file.
        """
        if not JINJA2_AVAILABLE:
            raise ImportError("jinja2 is required for HTML export. Install with: pip install jinja2")
        
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # HTML template
        template_str = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Dataset Statistics Report</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 20px; background-color: #f5f5f5; }
        .container { max-width: 1200px; margin: 0 auto; background-color: white; padding: 30px; box-shadow: 0 0 10px rgba(0,0,0,0.1); }
        h1 { color: #333; border-bottom: 3px solid #4CAF50; padding-bottom: 10px; }
        h2 { color: #555; margin-top: 30px; }
        .summary-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 20px; margin: 20px 0; }
        .stat-card { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 20px; border-radius: 8px; }
        .stat-card h3 { margin: 0 0 10px 0; font-size: 14px; opacity: 0.9; }
        .stat-card .value { font-size: 32px; font-weight: bold; }
        .stat-card .unit { font-size: 14px; opacity: 0.8; }
        table { width: 100%; border-collapse: collapse; margin: 20px 0; }
        th, td { padding: 12px; text-align: left; border-bottom: 1px solid #ddd; }
        th { background-color: #4CAF50; color: white; }
        tr:hover { background-color: #f5f5f5; }
        .footer { margin-top: 40px; padding-top: 20px; border-top: 1px solid #ddd; color: #777; font-size: 12px; }
    </style>
</head>
<body>
    <div class="container">
        <h1>📊 Dataset Statistics Report</h1>
        <p><strong>Generated:</strong> {{ timestamp }}</p>
        
        <div class="summary-grid">
            <div class="stat-card">
                <h3>Total Tracks</h3>
                <div class="value">{{ "{:,}".format(stats.total_tracks) }}</div>
            </div>
            <div class="stat-card">
                <h3>Total Size</h3>
                <div class="value">{{ stats.total_size_gb }}</div>
                <div class="unit">GB</div>
            </div>
            <div class="stat-card">
                <h3>Total Duration</h3>
                <div class="value">{{ stats.total_duration_hours }}</div>
                <div class="unit">hours</div>
            </div>
            <div class="stat-card">
                <h3>Avg Track Size</h3>
                <div class="value">{{ stats.avg_track_size_mb }}</div>
                <div class="unit">MB</div>
            </div>
        </div>
        
        <h2>Duration Statistics</h2>
        <table>
            <tr>
                <th>Metric</th>
                <th>Value (seconds)</th>
            </tr>
            <tr><td>Minimum</td><td>{{ "%.1f"|format(stats.duration_stats.min) }}</td></tr>
            <tr><td>Maximum</td><td>{{ "%.1f"|format(stats.duration_stats.max) }}</td></tr>
            <tr><td>Mean</td><td>{{ "%.1f"|format(stats.duration_stats.mean) }}</td></tr>
            <tr><td>Median</td><td>{{ "%.1f"|format(stats.duration_stats.median) }}</td></tr>
            <tr><td>Std Deviation</td><td>{{ "%.1f"|format(stats.duration_stats.std) }}</td></tr>
        </table>
        
        <h2>Genre Distribution</h2>
        <table>
            <tr>
                <th>Genre</th>
                <th>Track Count</th>
                <th>Percentage</th>
            </tr>
            {% for genre, count in sorted_genres %}
            <tr>
                <td>{{ genre }}</td>
                <td>{{ "{:,}".format(count) }}</td>
                <td>{{ "%.1f"|format(count / stats.total_tracks * 100) }}%</td>
            </tr>
            {% endfor %}
        </table>
        
        <h2>License Distribution</h2>
        <table>
            <tr>
                <th>License Type</th>
                <th>Track Count</th>
                <th>Percentage</th>
            </tr>
            {% for license, count in sorted_licenses %}
            <tr>
                <td>{{ license }}</td>
                <td>{{ "{:,}".format(count) }}</td>
                <td>{{ "%.1f"|format(count / stats.total_tracks * 100) }}%</td>
            </tr>
            {% endfor %}
        </table>
        
        <h2>Format Distribution</h2>
        <table>
            <tr>
                <th>Format</th>
                <th>Track Count</th>
            </tr>
            {% for format, count in sorted_formats %}
            <tr>
                <td>{{ format.upper() }}</td>
                <td>{{ "{:,}".format(count) }}</td>
            </tr>
            {% endfor %}
        </table>
        
        <div class="footer">
            Generated by SoundCloud Genre Dataset Pipeline
        </div>
    </div>
</body>
</html>
        """
        
        from datetime import datetime
        
        template = Template(template_str)
        html_content = template.render(
            stats=stats,
            timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            sorted_genres=sorted(stats.genres.items(), key=lambda x: x[1], reverse=True),
            sorted_licenses=sorted(stats.license_distribution.items(), key=lambda x: x[1], reverse=True),
            sorted_formats=sorted(stats.format_distribution.items(), key=lambda x: x[1], reverse=True)
        )
        
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        logger.info(f"HTML report exported to {output_path}")
        return output_path
    
    def plot_distribution(self, stats: DatasetStats, output_dir: Path) -> list[Path]:
        """
        Generate distribution plots.
        
        Args:
            stats: Statistics object.
            output_dir: Directory for the plot files.
            
        Returns:
            list[Path]: List of paths to generated plot files.
        """
        if not MATPLOTLIB_AVAILABLE:
            raise ImportError("matplotlib is required for plotting. Install with: pip install matplotlib")
        
        output_dir.mkdir(parents=True, exist_ok=True)
        plot_files = []
        
        # Genre distribution (top 10)
        if stats.genres:
            plt.figure(figsize=(12, 6))
            sorted_genres = sorted(stats.genres.items(), key=lambda x: x[1], reverse=True)[:10]
            genres, counts = zip(*sorted_genres)
            plt.bar(range(len(genres)), counts, color='steelblue')
            plt.xticks(range(len(genres)), genres, rotation=45, ha='right')
            plt.xlabel('Genre')
            plt.ylabel('Track Count')
            plt.title('Top 10 Genres by Track Count')
            plt.tight_layout()
            
            genre_plot = output_dir / 'genre_distribution.png'
            plt.savefig(genre_plot, dpi=300, bbox_inches='tight')
            plt.close()
            plot_files.append(genre_plot)
            logger.info(f"Genre distribution plot saved to {genre_plot}")
        
        # License distribution
        if stats.license_distribution:
            plt.figure(figsize=(10, 6))
            licenses, counts = zip(*stats.license_distribution.items())
            plt.pie(counts, labels=licenses, autopct='%1.1f%%', startangle=90)
            plt.title('License Distribution')
            plt.tight_layout()
            
            license_plot = output_dir / 'license_distribution.png'
            plt.savefig(license_plot, dpi=300, bbox_inches='tight')
            plt.close()
            plot_files.append(license_plot)
            logger.info(f"License distribution plot saved to {license_plot}")
        
        return plot_files
