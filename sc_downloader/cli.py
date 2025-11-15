"""Command-line interface for sc_downloader."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

import typer

from .api import SoundCloudAPI
from .audio_analysis import AudioAnalyzer
from .config import config
from .converter import AudioConverter, FFmpegNotFoundError, check_ffmpeg_installed
from .dataset import DatasetManager
from .downloader import download_track
from .filter import filter_tracks
from .logging_setup import setup_logging
from .orchestrator import orchestrate_genres
from .search import search_genre_urls
from .stats import StatsGenerator

app = typer.Typer(help="SoundCloud downloader CLI")


@app.command("download")
def download(
    genre: str = typer.Option(..., help="Genre to download"),
    limit: int = typer.Option(100, help="Number of tracks to fetch from API per batch"),
    min_duration: Optional[int] = typer.Option(None, help="Minimum duration in seconds"),
    max_duration: Optional[int] = typer.Option(None, help="Maximum duration in seconds"),
    output_dir: Path = typer.Option(Path(config.output_dir), help="Output directory"),
    skip_existing: bool = typer.Option(False, help="Skip downloads if file exists"),
    verbose: bool = typer.Option(False, help="Verbose logging"),
    dry_run: bool = typer.Option(False, help="Do not download files; just simulate"),
) -> None:
    """Download tracks for the given genre.

    This is a simple driver that queries the API, filters, and downloads.
    """
    setup_logging(logging.DEBUG if verbose else logging.INFO)
    logger = logging.getLogger(__name__)
    api = SoundCloudAPI()

    logger.info("Fetching tracks for genre=%s", genre)
    tracks = api.search_tracks(genre=genre, limit=limit)
    logger.info("Fetched %s tracks from API", len(tracks))

    filtered = filter_tracks(tracks, min_duration=min_duration, max_duration=max_duration)
    logger.info("After filtering: %s tracks", len(filtered))

    if dry_run:
        for t in filtered:
            typer.echo(f"DRY RUN: would download: {t.get('title')} (id={t.get('id')})")
        raise typer.Exit()

    for t in filtered:
        try:
            out_path = download_track(t, output_dir)
            logger.info("Downloaded %s -> %s", t.get("title"), out_path)
        except Exception as exc:
            logger.exception("Failed to download track id=%s: %s", t.get("id"), exc)


@app.command("run-genres")
def run_genres(
    genres: Optional[str] = typer.Option(None, help="Comma-separated list of genres to run; defaults to the full set."),
    target: int = typer.Option(2000, help="Target number of tracks per genre"),
    batch_limit: int = typer.Option(200, help="Batch size for API requests"),
    min_duration: Optional[int] = typer.Option(None, help="Minimum duration in seconds"),
    max_duration: Optional[int] = typer.Option(None, help="Maximum duration in seconds"),
    workers: int = typer.Option(8, help="Parallel downloads per genre"),
    verbose: bool = typer.Option(False, help="Verbose logging"),
):
    """Run orchestration to fetch many tracks per genre with checkpointing."""
    setup_logging(logging.DEBUG if verbose else logging.INFO)
    if genres:
        genre_list = [g.strip() for g in genres.split(",") if g.strip()]
    else:
        genre_list = None

    orchestrate_genres(genres=genre_list, target=target, batch_limit=batch_limit, min_duration=min_duration, max_duration=max_duration, max_workers=workers)


@app.command("genre")
def genre_search(
    genre_spec: str = typer.Argument(..., help="Genre specification (e.g., 'rock' or 'genre:rock')"),
    min_duration: Optional[int] = typer.Option(30, help="Minimum duration in seconds"),
    max_duration: Optional[int] = typer.Option(600, help="Maximum duration in seconds (10 min default)"),
    limit: int = typer.Option(100, help="Maximum number of tracks to search"),
    output_dir: Path = typer.Option(Path(config.output_dir), help="Output directory"),
    download: bool = typer.Option(True, help="Download tracks after search"),
    downloadable_only: bool = typer.Option(False, help="Only include tracks marked as downloadable (yt-dlp can download most tracks regardless)"),
    enrich: bool = typer.Option(False, help="Extract audio features (BPM, key, energy) after download"),
    verbose: bool = typer.Option(False, help="Verbose logging"),
):
    """Search and optionally download tracks for a specific genre.

    Uses yt-dlp for downloading, which can download most SoundCloud tracks
    regardless of the 'downloadable' flag.

    Examples:
        sc-downloader genre rock
        sc-downloader genre "electronic remix" --limit 50
        sc-downloader genre HIPHOP --limit 50 --no-download
    """
    setup_logging(logging.DEBUG if verbose else logging.INFO)
    logger = logging.getLogger(__name__)

    # Parse genre specification (support both "rock" and "genre:rock" patterns)
    if genre_spec.lower().startswith("genre:"):
        genre = genre_spec.split(":", 1)[1].upper()
    else:
        genre = genre_spec.upper()

    logger.info("Searching for genre=%s with duration range [%d, %d] seconds", genre, min_duration or 0, max_duration or 999999)

    # Perform search
    # Note: yt-dlp can download most tracks regardless of downloadable flag
    # So we don't need to fetch 5x anymore unless user specifically filters
    search_limit = limit * 5 if downloadable_only else limit
    
    if downloadable_only:
        typer.echo(f"🔍 Searching for {genre} tracks (fetching up to {search_limit} to find {limit} downloadable)...")
    else:
        typer.echo(f"🔍 Searching for {genre} tracks (limit: {search_limit})...")
    
    result = search_genre_urls(
        genre=genre,
        min_duration=min_duration,
        max_duration=max_duration,
        limit=search_limit,
    )
    
    # Filter for downloadable tracks if requested (optional now with yt-dlp)
    if downloadable_only:
        original_count = len(result.tracks)
        downloadable_tracks = [t for t in result.tracks if t.get("downloadable", False)]
        filtered_out = original_count - len(downloadable_tracks)
        
        # Update result with filtered tracks
        result.tracks = downloadable_tracks[:limit]  # Limit to requested count
        result.validated_count = len(result.tracks)
        result.urls = [t.get("permalink_url") or t.get("stream_url") for t in result.tracks if t.get("permalink_url") or t.get("stream_url")]
        
        # Display filtering statistics
        if filtered_out > 0:
            percentage = (len(downloadable_tracks) / original_count * 100) if original_count > 0 else 0
            typer.echo(f"📊 Found {len(downloadable_tracks)} downloadable tracks out of {original_count} total ({percentage:.1f}%)")
            typer.echo(f"   Filtered out {filtered_out} non-downloadable tracks")
        else:
            typer.echo(f"✓ All {original_count} tracks are downloadable!")
    else:
        typer.echo(f"✓ Found {len(result.tracks)} tracks (yt-dlp will attempt to download all)")

    # Display results
    typer.echo("\n" + "="*60)
    typer.echo(result.summary())
    typer.echo("="*60 + "\n")

    if result.validated_count == 0:
        typer.echo("No tracks found matching criteria.")
        raise typer.Exit()

    # Show sample URLs
    typer.echo("Sample URLs collected:")
    for i, url in enumerate(result.urls[:5], 1):
        typer.echo(f"  {i}. {url}")
    if len(result.urls) > 5:
        typer.echo(f"  ... and {len(result.urls) - 5} more")

    if not download:
        typer.echo("\n[Skipping download - use --download to download tracks]")
        raise typer.Exit()

    # Download validated tracks
    typer.echo(f"\nDownloading {result.validated_count} tracks...")
    downloaded = 0
    failed = 0
    skipped_genre = 0
    downloaded_paths = []

    for track in result.tracks:
        try:
            out_path = download_track(track, output_dir)
            downloaded += 1
            downloaded_paths.append(out_path)
            logger.info("Downloaded: %s -> %s", track.get("title"), out_path)
        except ValueError as exc:
            # Check if it's a genre mismatch (track should be skipped)
            if "Unrecognized genre" in str(exc) or "does not match" in str(exc):
                skipped_genre += 1
                typer.echo(f"⚠ Skipped: {track.get('title')} - Genre '{track.get('genre')}' not in standard list")
            else:
                failed += 1
                logger.error("Failed to download track id=%s: %s", track.get("id"), exc)
        except Exception as exc:
            failed += 1
            logger.error("Failed to download track id=%s: %s", track.get("id"), exc)

    typer.echo(f"\nDownload complete: {downloaded} successful, {failed} failed, {skipped_genre} skipped (genre mismatch)")
    
    if skipped_genre > 0:
        typer.echo(f"\n📊 Note: {skipped_genre} tracks were skipped because their genre tags didn't match the standard genre list.")
        typer.echo("   Standard genres: ROCK, POP, ELECTRONIC, JAZZ, FOLK, CLASSICAL, BLUES, COUNTRY, HIPHOP, REGGAE, AMBIENT, EXPERIMENTAL, INDIE, METAL, FUNK")
    
    # Enrich metadata if requested
    if enrich and downloaded_paths:
        typer.echo(f"\n🎵 Enriching metadata with audio features...")
        try:
            analyzer = AudioAnalyzer()
            enriched = 0
            for audio_path in downloaded_paths:
                try:
                    analyzer.enrich_metadata(audio_path)
                    enriched += 1
                    typer.echo(f"  ✓ Enriched: {audio_path.name}")
                except Exception as e:
                    logger.error(f"Failed to enrich {audio_path.name}: {e}")
            
            typer.echo(f"\n✨ Enrichment complete: {enriched}/{len(downloaded_paths)} files")
        except ImportError as e:
            typer.echo(f"⚠️  Enrichment skipped: {e}", err=True)


@app.command("convert")
def convert_audio(
    input_path: Path = typer.Argument(..., help="Audio file or directory to convert"),
    format: str = typer.Option("wav", help="Output format: mp3/wav/flac/ogg"),
    output_dir: Optional[Path] = typer.Option(None, help="Output directory (default: same as input)"),
    sample_rate: Optional[int] = typer.Option(None, help="Target sample rate in Hz (e.g., 44100, 48000)"),
    bitrate: str = typer.Option("192k", help="Bitrate for lossy formats (e.g., 192k, 320k)"),
    recursive: bool = typer.Option(False, help="Process subdirectories recursively (for directories)"),
    verbose: bool = typer.Option(False, help="Verbose logging"),
):
    """Convert audio file(s) to a different format.
    
    Supports conversion between MP3, WAV, FLAC, and OGG formats.
    Requires ffmpeg to be installed on the system.
    
    Examples:
        # Convert a single file to WAV
        sc-downloader convert song.mp3 --format wav
        
        # Convert all MP3s in a directory to FLAC
        sc-downloader convert ./output/rock --format flac --recursive
        
        # Convert with resampling
        sc-downloader convert song.mp3 --format wav --sample-rate 48000
        
        # Convert to high-quality MP3
        sc-downloader convert song.wav --format mp3 --bitrate 320k
    """
    setup_logging(logging.DEBUG if verbose else logging.INFO)
    logger = logging.getLogger(__name__)
    
    # Check if ffmpeg is installed
    if not check_ffmpeg_installed():
        typer.echo("❌ Error: ffmpeg is not installed", err=True)
        typer.echo("\nffmpeg is required for audio conversion. Please install it:", err=True)
        typer.echo("  Windows: choco install ffmpeg", err=True)
        typer.echo("  macOS: brew install ffmpeg", err=True)
        typer.echo("  Linux: sudo apt-get install ffmpeg", err=True)
        typer.echo("\nOr download from: https://ffmpeg.org/download.html", err=True)
        raise typer.Exit(1)
    
    try:
        converter = AudioConverter()
    except FFmpegNotFoundError as e:
        typer.echo(f"❌ Error: {e}", err=True)
        raise typer.Exit(1)
    except ImportError as e:
        typer.echo(f"❌ Error: {e}", err=True)
        raise typer.Exit(1)
    
    # Check if input is file or directory
    if not input_path.exists():
        typer.echo(f"❌ Error: {input_path} not found", err=True)
        raise typer.Exit(1)
    
    if input_path.is_file():
        # Convert single file
        typer.echo(f"Converting {input_path.name} to {format.upper()}...")
        try:
            output_path = converter.convert(
                input_path,
                format,
                output_dir=output_dir,
                sample_rate=sample_rate,
                bitrate=bitrate
            )
            typer.echo(f"✅ Converted: {output_path}")
            
            # Show file info
            info = converter.get_audio_info(output_path)
            typer.echo(f"   Format: {info['format'].upper()}")
            typer.echo(f"   Duration: {info['duration_seconds']:.1f}s")
            typer.echo(f"   Sample Rate: {info['sample_rate_hz']}Hz")
            typer.echo(f"   Size: {info['size_mb']}MB")
            
        except Exception as e:
            typer.echo(f"❌ Conversion failed: {e}", err=True)
            raise typer.Exit(1)
    
    elif input_path.is_dir():
        # Convert directory
        typer.echo(f"Converting audio files in {input_path} to {format.upper()}...")
        if recursive:
            typer.echo("  (searching subdirectories recursively)")
        
        try:
            converted_files = converter.batch_convert(
                input_path,
                format,
                recursive=recursive,
                output_dir=output_dir,
                sample_rate=sample_rate,
                bitrate=bitrate
            )
            
            if converted_files:
                typer.echo(f"\n✅ Successfully converted {len(converted_files)} files:")
                for i, file_path in enumerate(converted_files[:10], 1):
                    typer.echo(f"   {i}. {file_path.name}")
                if len(converted_files) > 10:
                    typer.echo(f"   ... and {len(converted_files) - 10} more")
            else:
                typer.echo("⚠️  No files were converted (directory empty or all files already in target format)")
                
        except Exception as e:
            typer.echo(f"❌ Batch conversion failed: {e}", err=True)
            raise typer.Exit(1)
    else:
        typer.echo(f"❌ Error: {input_path} is neither a file nor a directory", err=True)
        raise typer.Exit(1)


@app.command("stats")
def dataset_stats(
    output_dir: Path = typer.Option(Path("output"), help="Dataset directory to analyze"),
    format: str = typer.Option("html", help="Report format: json/csv/html/all"),
    output_file: Optional[Path] = typer.Option(None, help="Output file path (auto-generated if not specified)"),
    plot: bool = typer.Option(True, help="Generate distribution plots"),
    verbose: bool = typer.Option(False, help="Verbose logging"),
):
    """Generate comprehensive statistics report for downloaded dataset.
    
    Analyzes all audio files in the dataset directory and generates
    detailed statistics including track counts, duration analysis,
    genre distribution, and license breakdown.
    
    Examples:
        # Generate HTML report with plots
        sc-downloader stats --output-dir ./output
        
        # Generate JSON report only
        sc-downloader stats --format json --no-plot
        
        # Generate all formats
        sc-downloader stats --format all --plot
        
        # Custom output location
        sc-downloader stats --output-file ./reports/dataset_report.html
    """
    setup_logging(logging.DEBUG if verbose else logging.INFO)
    logger = logging.getLogger(__name__)
    
    # Check if output directory exists
    if not output_dir.exists():
        typer.echo(f"❌ Error: Dataset directory not found: {output_dir}", err=True)
        raise typer.Exit(1)
    
    try:
        # Generate statistics
        typer.echo(f"📊 Analyzing dataset in {output_dir}...")
        generator = StatsGenerator(output_dir)
        stats = generator.generate_stats()
        
        if stats.total_tracks == 0:
            typer.echo("⚠️  No audio files found in the dataset directory")
            raise typer.Exit(0)
        
        # Display summary
        typer.echo("\n" + stats.summary())
        
        # Determine output paths
        reports_dir = output_dir / "reports"
        reports_dir.mkdir(exist_ok=True)
        
        formats_to_generate = []
        if format == "all":
            formats_to_generate = ["json", "csv", "html"]
        else:
            formats_to_generate = [format]
        
        # Export reports
        typer.echo(f"\n📄 Generating reports...")
        for fmt in formats_to_generate:
            try:
                if output_file:
                    export_path = output_file
                else:
                    export_path = reports_dir / f"dataset_stats.{fmt}"
                
                if fmt == "json":
                    path = generator.export_json(stats, export_path)
                    typer.echo(f"  ✅ JSON report: {path}")
                elif fmt == "csv":
                    path = generator.export_csv(stats, export_path)
                    typer.echo(f"  ✅ CSV report: {path}")
                elif fmt == "html":
                    path = generator.export_html(stats, export_path)
                    typer.echo(f"  ✅ HTML report: {path}")
                    typer.echo(f"     Open in browser: file:///{path.absolute()}")
            except ImportError as e:
                typer.echo(f"  ⚠️  Skipped {fmt.upper()}: {e}", err=True)
            except Exception as e:
                typer.echo(f"  ❌ Failed to generate {fmt.upper()} report: {e}", err=True)
        
        # Generate plots
        if plot:
            try:
                typer.echo(f"\n📈 Generating distribution plots...")
                plot_files = generator.plot_distribution(stats, reports_dir)
                for plot_file in plot_files:
                    typer.echo(f"  ✅ Plot saved: {plot_file.name}")
            except ImportError as e:
                typer.echo(f"  ⚠️  Plots skipped: {e}", err=True)
            except Exception as e:
                typer.echo(f"  ❌ Failed to generate plots: {e}", err=True)
        
        typer.echo(f"\n✨ Statistics generation complete!")
        typer.echo(f"   Reports saved to: {reports_dir}")
        
    except ValueError as e:
        typer.echo(f"❌ Error: {e}", err=True)
        raise typer.Exit(1)
    except Exception as e:
        typer.echo(f"❌ Unexpected error: {e}", err=True)
        if verbose:
            logger.exception("Full error details:")
        raise typer.Exit(1)


@app.command("generate-csv")
def generate_csv(
    output_dir: Path = typer.Option(Path("output"), help="Dataset directory to scan"),
    genre: Optional[str] = typer.Option(None, help="Generate CSV for specific genre (omit for overall)"),
    all_genres: bool = typer.Option(False, "--all", help="Generate CSVs for all genres + overall"),
    verbose: bool = typer.Option(False, help="Verbose logging"),
):
    """Generate CSV dataset files with song metadata.
    
    Creates CSV files containing track information (ID, title, artist, genre, duration, URL).
    Can generate per-genre CSVs or an overall dataset CSV.
    
    CSV columns:
    - id: SoundCloud track ID (unique identifier)
    - title: Track title
    - artist: Artist/uploader name
    - genre: Genre classification
    - duration: Duration in milliseconds
    - duration_sec: Duration in seconds
    - url: SoundCloud permalink URL (unique)
    - license: Track license type
    - uuid: Internal UUID for the downloaded file
    - audio_file: Filename of the MP3 file
    
    Examples:
        # Generate overall dataset CSV
        sc-downloader generate-csv --output-dir ./output
        
        # Generate CSV for specific genre
        sc-downloader generate-csv --genre ROCK
        
        # Generate CSVs for all genres + overall
        sc-downloader generate-csv --all
    """
    setup_logging(logging.DEBUG if verbose else logging.INFO)
    logger = logging.getLogger(__name__)
    
    if not output_dir.exists():
        typer.echo(f"❌ Error: Dataset directory not found: {output_dir}", err=True)
        raise typer.Exit(1)
    
    try:
        manager = DatasetManager(output_dir)
        
        if all_genres:
            typer.echo(f"📝 Generating CSV files for all genres...")
            csv_files = manager.generate_all_csvs()
            
            typer.echo(f"\n✅ Generated {len(csv_files)} CSV files:")
            for genre_name, csv_path in csv_files.items():
                typer.echo(f"   - {genre_name}: {csv_path}")
        
        elif genre:
            typer.echo(f"📝 Generating CSV for genre: {genre}...")
            csv_file = manager.generate_csv(genre=genre)
            typer.echo(f"✅ Generated: {csv_file}")
        
        else:
            typer.echo(f"📝 Generating overall dataset CSV...")
            csv_file = manager.generate_csv(genre=None)
            typer.echo(f"✅ Generated: {csv_file}")
        
    except Exception as e:
        logger.exception("CSV generation failed")
        typer.echo(f"❌ Error: {e}", err=True)
        raise typer.Exit(1)


@app.command("validate")
def validate_dataset(
    output_dir: Path = typer.Option(Path("output"), help="Dataset directory to validate"),
    verbose: bool = typer.Option(False, help="Verbose logging"),
):
    """Validate dataset integrity and detect duplicates.
    
    Checks for:
    - Duplicate tracks by ID
    - Duplicate tracks by URL
    - Missing audio files
    - Data consistency
    
    Examples:
        # Validate dataset
        sc-downloader validate --output-dir ./output
    """
    setup_logging(logging.DEBUG if verbose else logging.INFO)
    logger = logging.getLogger(__name__)
    
    if not output_dir.exists():
        typer.echo(f"❌ Error: Dataset directory not found: {output_dir}", err=True)
        raise typer.Exit(1)
    
    try:
        manager = DatasetManager(output_dir)
        typer.echo(f"🔍 Validating dataset in {output_dir}...")
        
        results = manager.validate_dataset()
        
        typer.echo(f"\n✅ Validation complete:")
        typer.echo(f"   - Total tracks: {results['total_tracks']}")
        typer.echo(f"   - Unique IDs: {results['unique_ids']}")
        typer.echo(f"   - Unique URLs: {results['unique_urls']}")
        
        if results['duplicates_by_id'] > 0:
            typer.echo(f"   ⚠️  Duplicates by ID: {results['duplicates_by_id']}")
            if results['duplicate_ids']:
                typer.echo(f"      First few: {', '.join(results['duplicate_ids'][:5])}")
        
        if results['duplicates_by_url'] > 0:
            typer.echo(f"   ⚠️  Duplicates by URL: {results['duplicates_by_url']}")
        
        if results['missing_audio_files'] > 0:
            typer.echo(f"   ⚠️  Missing audio files: {results['missing_audio_files']}")
            if results['missing_files']:
                for missing in results['missing_files'][:3]:
                    typer.echo(f"      - {missing}")
        
        if (results['duplicates_by_id'] == 0 and 
            results['duplicates_by_url'] == 0 and 
            results['missing_audio_files'] == 0):
            typer.echo(f"\n✨ Dataset is valid with no issues!")
        
    except Exception as e:
        logger.exception("Validation failed")
        typer.echo(f"❌ Error: {e}", err=True)
        raise typer.Exit(1)


def main() -> None:
    app()


if __name__ == "__main__":
    main()


