# Quick Start Guide: Downloading SoundCloud Tracks

## ✅ Downloads Are Working!

This tool now uses **yt-dlp** to reliably download SoundCloud tracks. Unlike the previous approach, yt-dlp can download most SoundCloud tracks regardless of artist restrictions.

### What Works Now:
- ✅ **Download tracks successfully**: yt-dlp handles authentication and stream resolution
- ✅ **Works for most tracks**: No longer limited to "downloadable" tracks only
- ✅ **Automatic retry logic**: Built-in error handling and retries
- ✅ **No API credentials needed**: Works out of the box

### Recent Test Results:
```
🔍 Searching for ELECTRONIC tracks (limit: 3)...
✓ Found 3 tracks
Download complete: 3 successful, 0 failed ✅
```

---

## Prerequisites

Ensure your virtual environment is activated:
```powershell
.\.venv\Scripts\Activate.ps1
```

## Basic Usage

### 1. Download Tracks by Genre

Download tracks directly - yt-dlp handles everything automatically:

```bash
# Download 10 ROCK tracks
python -m sc_downloader.cli genre ROCK --limit 10

# Download 20 electronic tracks
python -m sc_downloader.cli genre electronic --limit 20

# Download with duration filter (30 sec to 5 min)
python -m sc_downloader.cli genre POP --limit 15 --min-duration 30 --max-duration 300

# Search for lofi tracks
python -m sc_downloader.cli genre lofi --limit 25
```

**Expected Output:**
```
🔍 Searching for ROCK tracks (limit: 10)...
✓ Found 10 tracks (yt-dlp will attempt to download all)

Downloading 10 tracks...
✓ Downloaded: track1.mp3
✓ Downloaded: track2.mp3
...
Download complete: 10 successful, 0 failed
```

### Optional: Filter by Downloadable Flag

If you want to only attempt tracks explicitly marked as downloadable by artists:

```bash
# Only download tracks with downloadable: True
python -m sc_downloader.cli genre electronic --limit 10 --downloadable-only
```

Note: yt-dlp can often download tracks even without this flag, so it's usually not necessary.

### 2. Generate CSV Datasets

```bash
# Generate overall dataset CSV (all genres combined)
python -m sc_downloader.cli generate-csv

# Generate CSV for specific genre
python -m sc_downloader.cli generate-csv --genre ROCK

# Generate CSVs for ALL genres + overall
python -m sc_downloader.cli generate-csv --all
```

### 3. Validate Dataset

```bash
# Check for duplicates and missing files
python -m sc_downloader.cli validate

# Verbose output
python -m sc_downloader.cli validate --verbose
```

### 4. Generate Statistics

```bash
# Generate HTML report with plots
python -m sc_downloader.cli stats

# Generate all format reports
python -m sc_downloader.cli stats --format all

# Generate JSON only, no plots
python -m sc_downloader.cli stats --format json --no-plot
```

## Complete Workflow Example

```bash
# Step 1: Download tracks from multiple genres
python -m sc_downloader.cli genre ROCK --limit 10
python -m sc_downloader.cli genre POP --limit 10
python -m sc_downloader.cli genre ELECTRONIC --limit 10

# Step 2: Generate CSV datasets
python -m sc_downloader.cli generate-csv --all

# Step 3: Validate dataset integrity
python -m sc_downloader.cli validate

# Step 4: Generate statistics report
python -m sc_downloader.cli stats --format html --plot
```

## Expected Output Structure

```
output/
├── datasets/               # CSV files for dataset tracking
│   ├── dataset_overall.csv    # All tracks combined
│   ├── dataset_rock.csv       # ROCK genre only
│   ├── dataset_pop.csv        # POP genre only
│   └── dataset_electronic.csv
├── reports/                # Statistics and analysis
│   ├── dataset_report.html
│   ├── dataset_report.json
│   ├── dataset_report.csv
│   └── plots/
│       ├── genre_distribution.png
│       └── license_distribution.png
├── ROCK/                   # Downloaded ROCK tracks
│   ├── abc123.mp3
│   ├── abc123.json
│   ├── def456.mp3
│   └── def456.json
├── POP/                    # Downloaded POP tracks
└── ELECTRONIC/             # Downloaded ELECTRONIC tracks
```

## CSV File Format

The CSV files contain the following columns:

| Column | Description | Example |
|--------|-------------|---------|
| id | SoundCloud track ID (unique) | 123456789 |
| title | Track title | "Amazing Song" |
| artist | Artist/uploader name | "Cool Artist" |
| genre | Genre classification | ROCK |
| duration | Duration in milliseconds | 180000 |
| duration_sec | Duration in seconds | 180.0 |
| url | SoundCloud permalink (unique) | https://soundcloud.com/... |
| license | Track license | all-rights-reserved |
| uuid | Internal UUID | abc-def-123 |
| audio_file | MP3 filename | abc-def-123.mp3 |

## Duplicate Prevention

The system automatically prevents duplicates:
- Tracks are checked by both **ID** and **URL**
- Already downloaded tracks are skipped
- CSV files track all downloads across sessions

## Troubleshooting

### Issue: "Rate limit exceeded"
- **Most common with rapid downloads**
- **Solution**: Wait 5-10 minutes before retrying
- Use smaller batch sizes (10-20 tracks at a time)

### Issue: "Track unavailable" or "Private track"
- Track may have been removed or made private
- Try the next track - this is expected occasionally
- Check the track still exists on SoundCloud

### Issue: Download slower than expected
- SoundCloud rate limits downloads (normal behavior)
- Typical speed: 30-60 seconds per track
- This is intentional to prevent abuse

### Issue: "No tracks found"
- Try a different genre name or search term
- Check your internet connection
- Verify SoundCloud is accessible

## Tips for Best Results

1. **Start Small**: Try `--limit 10` first to test
2. **Use Duration Filters**: `--min-duration 60 --max-duration 300` filters out low-quality tracks
3. **Verify Downloads**: Run `validate` after each session
4. **Check Statistics**: Run `stats` to see what you've collected
5. **Be Patient**: Downloads take time due to SoundCloud rate limiting
6. **Batch Downloads**: Download 10-20 tracks at a time, wait a few minutes between batches

### Expected Download Times:

| Tracks | Estimated Time |
|--------|----------------|
| 10     | 5-10 minutes   |
| 20     | 10-20 minutes  |
| 50     | 25-50 minutes  |

*Times vary based on track length and SoundCloud rate limiting*

## Advanced Usage

### Download Multiple Genres at Once

```bash
# Create a batch script
foreach ($genre in @("ROCK", "POP", "JAZZ", "BLUES", "METAL")) {
    python -m sc_downloader.cli genre $genre --limit 10
}

# Then generate all CSVs
python -m sc_downloader.cli generate-csv --all
```

### Filter by Duration

```bash
# Only tracks between 30 seconds and 5 minutes
python -m sc_downloader.cli genre ROCK --limit 20 --min-duration 30 --max-duration 300
```

### Audio Analysis (Extract BPM, Key, etc.)

```bash
# Download with audio feature extraction
python -m sc_downloader.cli genre ELECTRONIC --limit 10 --enrich
```

## Getting Help

```bash
# General help
python -m sc_downloader.cli --help

# Command-specific help
python -m sc_downloader.cli genre --help
python -m sc_downloader.cli generate-csv --help
python -m sc_downloader.cli validate --help
python -m sc_downloader.cli stats --help
```
