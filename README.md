# SoundCloud Genre Dataset Pipeline (sc_downloader)

This repository contains a modular Python scaffold to download SoundCloud
tracks by genre for dataset creation. This is a developer-focused, extensible
scaffold using **web scraping** via the `soundcloud-v2` library.

⚠️ **IMPORTANT**: This pipeline uses web scraping to access **public** SoundCloud tracks.
**NO API CREDENTIALS REQUIRED** - works out of the box!

✅ Uses `soundcloud-v2` library for legal web scraping of public data  
✅ No SoundCloud API application or credentials needed  
✅ Only downloads publicly available tracks  
✅ Respects copyright and licensing  

**WARNING**: Use only tracks you are licensed to download. The code assumes you
have the right to download and store tracks from SoundCloud for your specific use case.

Quickstart
1. Create and activate a virtual environment (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

2. Copy `.env.example` to `.env` and populate `SOUNDCLOUD_CLIENT_ID` if you
   have one.

3. Search and download tracks for a specific genre:

```powershell
# Simple genre search (searches and downloads)
python -m sc_downloader.cli genre rock

# With custom duration requirements
python -m sc_downloader.cli genre genre:HIPHOP --min-duration 60 --max-duration 300

# Search only (no download)
python -m sc_downloader.cli genre POP --no-download --limit 50
```

4. Dry-run fetch for a genre (alternative method):

```powershell
python -m sc_downloader.cli download --genre ROCK --limit 10 --dry-run
```

5. Run bulk orchestration for multiple genres (2000 tracks per genre):

```powershell
python -m sc_downloader.cli run-genres --target 2000 --workers 8
```

Architecture
- `sc_downloader/api.py`: API wrapper
- `sc_downloader/filter.py`: filtering logic (duration, license)
- `sc_downloader/search.py`: genre search with URL collection and validation
- `sc_downloader/downloader.py`: download with retries and progress
- `sc_downloader/validator.py`: metadata validation
- `sc_downloader/orchestrator.py`: bulk download orchestration with checkpointing
- `sc_downloader/cli.py`: Typer-based CLI
- `sc_downloader/config.py`: configuration from `.env`

## CLI Commands

### `genre` - Search and download tracks by genre
The primary command for searching and downloading tracks with validation:

```powershell
# Basic usage
python -m sc_downloader.cli genre rock

# With custom parameters
python -m sc_downloader.cli genre HIPHOP --min-duration 60 --max-duration 300 --limit 100

# Search only without downloading
python -m sc_downloader.cli genre genre:POP --no-download

# Supported patterns: 'rock', 'ROCK', 'genre:rock', 'genre:ROCK'
```

**Features:**
- Searches SoundCloud API for tracks matching the specified genre
- Validates track duration against min/max requirements (default: 30-600 seconds)
- Filters out tracks without download URLs
- Deduplicates tracks by ID
- Collects and displays validated URLs
- Downloads tracks to `output/<genre>/<uuid>.mp3`
- Creates metadata JSON files alongside audio files

### `download` - Single genre download with filtering
```powershell
python -m sc_downloader.cli download --genre ROCK --limit 50 --min-duration 60
```

### `run-genres` - Bulk orchestration with checkpointing
For large-scale dataset creation (2000+ tracks per genre):

```powershell
python -m sc_downloader.cli run-genres --target 2000 --workers 8 --genres "ROCK,POP,JAZZ"
```

Tests
Run the test suite with `pytest` (mocks are used for network calls):

```powershell
pytest -q
```

Extending
- **Web Scraping Approach**: The pipeline uses `soundcloud-v2` which scrapes public
  SoundCloud data. No API credentials needed!
- **Works Out of the Box**: Just install dependencies and run. The `soundcloud-v2`
  library handles all the web scraping internally.
- **Public Tracks Only**: Can only access publicly available tracks. Private or
  restricted content is not accessible.
- **Alternative Libraries**: If `soundcloud-v2` has issues, you can swap it with
  other libraries like `sclib` or implement your own web scraping logic in `api.py`.
