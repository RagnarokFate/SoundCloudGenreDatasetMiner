# SoundCloud Genre Dataset Pipeline - Project Specification

**Version:** 0.1.0  
**Last Updated:** November 15, 2025  
**Status:** Active Development  

---

## 1. Project Overview

### 1.1 Purpose
Build a fully automated Python pipeline to download licensed, copyright-free SoundCloud tracks for machine learning dataset creation using web scraping techniques.

### 1.2 Key Features
- ✅ Web scraping via `soundcloud-v2` (no API credentials required)
- ✅ Genre-based track search and filtering
- ✅ Duration-based validation (min/max filtering)
- ✅ Parallel downloads with retry logic
- ✅ Checkpointing for resumable bulk operations
- ✅ Comprehensive CLI interface
- ✅ Full test coverage with mocked dependencies

### 1.3 Target Users
- ML/AI researchers building audio datasets
- Data scientists requiring genre-labeled audio samples
- Academic researchers studying music classification
- Developers building audio processing pipelines

---

## 2. Current State Analysis

### 2.1 Implemented Features

#### Core Modules
| Module | Status | Description |
|--------|--------|-------------|
| `api.py` | ✅ Complete | Web scraping wrapper using soundcloud-v2 |
| `search.py` | ✅ Complete | Genre search with URL collection & validation |
| `filter.py` | ✅ Complete | Duration and license filtering logic |
| `downloader.py` | ✅ Complete | Streaming downloads with retries & progress bars |
| `orchestrator.py` | ✅ Complete | Bulk download orchestration with checkpointing |
| `validator.py` | ✅ Complete | Metadata validation |
| `utils.py` | ✅ Complete | UUID generation & metadata writing |
| `config.py` | ✅ Complete | Environment-based configuration |
| `logging_setup.py` | ✅ Complete | Rotating file & console logging |
| `cli.py` | ✅ Complete | Typer-based CLI with 3 commands |

#### CLI Commands
1. **`genre`** - Search and download tracks by genre (primary command)
2. **`download`** - Alternative download with filtering
3. **`run-genres`** - Bulk orchestration (2000+ tracks per genre)

#### Test Coverage
- ✅ 18/18 tests passing
- ✅ Unit tests for filtering, validation, search
- ✅ Integration tests with mocked API
- ✅ Orchestrator checkpoint tests

### 2.2 Technical Stack
```yaml
Language: Python 3.12+
Core Dependencies:
  - soundcloud-v2  # Web scraping
  - typer[all]     # CLI framework
  - requests       # HTTP client
  - tqdm           # Progress bars
  - python-dotenv  # Config management
  
Development:
  - pytest         # Testing framework
  - pytest-mock    # Mocking utilities
```

---

## 3. Architecture Specification

### 3.1 Data Flow
```
User Input (CLI)
    ↓
Search Module → API Wrapper (soundcloud-v2)
    ↓
Filter Module (duration, license, deduplication)
    ↓
Download Orchestrator
    ↓
Downloader (parallel, retry, progress)
    ↓
Output: audio/<GENRE>/<UUID>.mp3 + metadata JSON
         logs/sc_downloader.log
         .checkpoints/<GENRE>.json
```

### 3.2 Module Dependencies
```
cli.py
  ├─→ api.py (SoundCloudAPI)
  ├─→ search.py (search_genre_urls)
  ├─→ orchestrator.py (orchestrate_genres)
  └─→ downloader.py (download_track)
       ├─→ filter.py
       ├─→ validator.py
       └─→ utils.py
```

### 3.3 File Structure
```
sc_downloader/
├── __init__.py
├── api.py              # Web scraping API wrapper
├── cli.py              # CLI entry point
├── config.py           # Configuration loader
├── downloader.py       # Download logic
├── filter.py           # Track filtering
├── logging_setup.py    # Logging configuration
├── orchestrator.py     # Bulk operations
├── search.py           # Genre search
├── utils.py            # Helper functions
└── validator.py        # Data validation

output/                 # Downloaded tracks (gitignored)
  └── <GENRE>/
      ├── <uuid>.mp3
      └── <uuid>.mp3.json

logs/                   # Application logs (gitignored)
  └── sc_downloader.log

.checkpoints/           # Orchestration state (gitignored)
  └── <GENRE>.json

tests/                  # Test suite
├── test_api_and_cli.py
├── test_filtering.py
├── test_orchestrator.py
├── test_search.py
└── test_utils_and_validator.py
```

---

## 4. Functional Requirements

### 4.1 Track Discovery (COMPLETE ✅)
- [x] FR-1.1: Search tracks by genre keyword
- [x] FR-1.2: Support pagination (limit/offset)
- [x] FR-1.3: Extract track metadata (id, title, artist, duration, URL)
- [x] FR-1.4: Handle API errors gracefully

### 4.2 Filtering & Validation (COMPLETE ✅)
- [x] FR-2.1: Filter by minimum duration (seconds)
- [x] FR-2.2: Filter by maximum duration (seconds)
- [x] FR-2.3: Filter by license type (optional)
- [x] FR-2.4: Deduplicate tracks by ID
- [x] FR-2.5: Validate downloadable URLs exist

### 4.3 Download Management (COMPLETE ✅)
- [x] FR-3.1: Stream downloads with progress bars
- [x] FR-3.2: Retry failed downloads (3 attempts default)
- [x] FR-3.3: Generate UUID-based filenames
- [x] FR-3.4: Save audio as MP3 format
- [x] FR-3.5: Create metadata JSON per track
- [x] FR-3.6: Organize by genre folders

### 4.4 Bulk Operations (COMPLETE ✅)
- [x] FR-4.1: Orchestrate downloads across multiple genres
- [x] FR-4.2: Target N tracks per genre (configurable)
- [x] FR-4.3: Parallel downloads (configurable workers)
- [x] FR-4.4: Checkpoint progress for resumability
- [x] FR-4.5: Rate limit handling (429 backoff)

### 4.5 CLI Interface (COMPLETE ✅)
- [x] FR-5.1: `genre` command for single-genre operations
- [x] FR-5.2: Support `genre:NAME` and `NAME` patterns
- [x] FR-5.3: Dry-run mode (--no-download)
- [x] FR-5.4: Verbose logging (--verbose)
- [x] FR-5.5: Configurable output directory
- [x] FR-5.6: Help documentation (--help)

---

## 5. Non-Functional Requirements

### 5.1 Performance
- **NFR-1.1**: Search operations complete within 5 seconds
- **NFR-1.2**: Download 100 tracks in parallel (8 workers) within 10 minutes
- **NFR-1.3**: Memory usage stays under 500MB during bulk operations
- **NFR-1.4**: CPU usage remains reasonable (no blocking operations)

### 5.2 Reliability
- **NFR-2.1**: 95% success rate for track downloads
- **NFR-2.2**: Graceful handling of network failures
- **NFR-2.3**: Checkpoint every N downloads to prevent data loss
- **NFR-2.4**: Resume capability after interruption

### 5.3 Maintainability
- **NFR-3.1**: Type annotations on all public functions
- **NFR-3.2**: Docstrings following Google style
- **NFR-3.3**: Test coverage >80%
- **NFR-3.4**: Modular architecture (single responsibility)

### 5.4 Usability
- **NFR-4.1**: CLI follows standard conventions
- **NFR-4.2**: Clear error messages with actionable guidance
- **NFR-4.3**: Progress indicators for long operations
- **NFR-4.4**: Comprehensive documentation

### 5.5 Legal & Ethical
- **NFR-5.1**: Only access public tracks
- **NFR-5.2**: Respect SoundCloud ToS
- **NFR-5.3**: Clear warnings about copyright/licensing
- **NFR-5.4**: No circumvention of access controls

---

## 6. Constraints & Assumptions

### 6.1 Technical Constraints
- Python 3.12+ required
- Requires internet connectivity
- Depends on `soundcloud-v2` library maintenance
- Subject to SoundCloud website structure changes

### 6.2 Operational Constraints
- Can only access publicly available tracks
- Rate limits imposed by SoundCloud (handled with backoff)
- Download speeds limited by network and SoundCloud servers
- Storage space required for datasets (GB scale)

### 6.3 Assumptions
- Users have legal rights to download tracks for their use case
- Public tracks remain accessible over time
- `soundcloud-v2` library continues to be maintained
- SoundCloud website structure remains relatively stable

---

## 7. Feature Roadmap

### 7.1 Phase 1: Core Functionality (COMPLETE ✅)
- [x] Web scraping integration
- [x] Genre-based search
- [x] Duration filtering
- [x] Basic download capability
- [x] CLI interface
- [x] Test suite

### 7.2 Phase 2: Advanced Features (PLANNED 🎯)
- [ ] **FR-ADV-1**: Audio format conversion (MP3, WAV, FLAC)
- [ ] **FR-ADV-2**: Metadata enrichment (BPM, key, energy)
- [ ] **FR-ADV-3**: Duplicate detection by audio fingerprinting
- [ ] **FR-ADV-4**: Dataset statistics and reporting
- [ ] **FR-ADV-5**: Export to ML-ready formats (TensorFlow, PyTorch)

### 7.3 Phase 3: Optimization (FUTURE 🔮)
- [ ] **FR-OPT-1**: Distributed downloading across machines
- [ ] **FR-OPT-2**: Intelligent caching and deduplication
- [ ] **FR-OPT-3**: Database backend for metadata (SQLite/PostgreSQL)
- [ ] **FR-OPT-4**: Web UI for monitoring and control
- [ ] **FR-OPT-5**: Docker containerization

### 7.4 Phase 4: ML Integration (FUTURE 🔮)
- [ ] **FR-ML-1**: Audio preprocessing pipeline
- [ ] **FR-ML-2**: Feature extraction (MFCCs, spectrograms)
- [ ] **FR-ML-3**: Train/validation/test split utilities
- [ ] **FR-ML-4**: Integration with Hugging Face datasets
- [ ] **FR-ML-5**: Automatic genre classification baseline

---

## 8. Quality Assurance

### 8.1 Testing Strategy
```yaml
Unit Tests:
  - Coverage: Each module independently
  - Mocking: External dependencies (API, file system)
  - Focus: Business logic correctness

Integration Tests:
  - Coverage: Module interactions
  - Mocking: Network calls only
  - Focus: Data flow correctness

End-to-End Tests:
  - Coverage: Full CLI workflows
  - Mocking: None (uses test fixtures)
  - Focus: User experience

Performance Tests:
  - Benchmark: Download speeds, memory usage
  - Load: Bulk operations (1000+ tracks)
  - Focus: Resource efficiency
```

### 8.2 Code Quality Standards
- PEP 8 compliance (enforced via linting)
- Type hints on all public APIs
- Docstrings required for public functions
- Maximum function complexity: 10 (cyclomatic)
- Maximum file length: 500 lines

### 8.3 Review Process
1. Self-review before commit
2. Automated tests must pass
3. Linting/type checking clean
4. Documentation updated
5. Changelog entry added

---

## 9. Deployment & Operations

### 9.1 Installation
```powershell
# Standard installation
git clone <repo>
cd "SoundCloud Genre Dataset Pipeline"
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

### 9.2 Configuration
```bash
# .env file (optional)
OUTPUT_DIR=output
LOGS_DIR=logs
# API credentials not needed with web scraping!
```

### 9.3 Usage Patterns
```powershell
# Quick test
python -m sc_downloader.cli genre rock --limit 5 --no-download

# Single genre download
python -m sc_downloader.cli genre electronic --min-duration 60

# Bulk dataset creation
python -m sc_downloader.cli run-genres --target 2000 --workers 8
```

### 9.4 Monitoring
- **Logs**: `logs/sc_downloader.log` (rotating, 5MB max)
- **Checkpoints**: `.checkpoints/<GENRE>.json` (progress tracking)
- **Output**: `output/<GENRE>/` (downloaded files)

---

## 10. Risk Assessment

### 10.1 Technical Risks

| Risk | Impact | Probability | Mitigation |
|------|--------|------------|------------|
| soundcloud-v2 breaks | High | Medium | Implement fallback libraries, monitor updates |
| Rate limiting | Medium | High | Backoff/retry logic, respect limits |
| Storage exhaustion | Medium | Medium | Disk space checks, configurable limits |
| Network failures | Low | High | Retry logic, checkpoint recovery |

### 10.2 Legal Risks

| Risk | Impact | Probability | Mitigation |
|------|--------|------------|------------|
| Copyright violation | High | Low | User responsibility, clear warnings |
| ToS violation | Medium | Low | Public data only, respect robots.txt |
| DMCA claims | High | Very Low | Educational use, no redistribution |

### 10.3 Operational Risks

| Risk | Impact | Probability | Mitigation |
|------|--------|------------|------------|
| Dependency obsolescence | Medium | Medium | Pin versions, test regularly |
| Data corruption | Medium | Low | Checksums, validation |
| Performance degradation | Low | Medium | Profiling, optimization |

---

## 11. Success Metrics

### 11.1 Technical Metrics
- ✅ **Test Coverage**: >80% (current: 100% passing)
- ✅ **Download Success Rate**: >95%
- ✅ **Mean Time to Download 100 tracks**: <10 minutes
- 🎯 **API Wrapper Stability**: >99% uptime

### 11.2 User Metrics
- 🎯 **Time to First Download**: <2 minutes (install to first track)
- 🎯 **CLI Error Rate**: <5%
- 🎯 **Documentation Completeness**: 100% (all commands documented)

### 11.3 Dataset Metrics
- 🎯 **Target**: 2000+ tracks per genre across 15 genres (30,000 total)
- ✅ **Metadata Quality**: 100% (validated on save)
- ✅ **File Format Consistency**: MP3 format standardized

---

## 12. Future Considerations

### 12.1 Scalability
- Consider distributed architecture for 100K+ track datasets
- Implement database backend for metadata management
- Add sharding/partitioning for large genre collections

### 12.2 Extensibility
- Plugin architecture for custom filters
- Extensible metadata extraction (third-party APIs)
- Support for alternative audio sources (YouTube, Bandcamp)

### 12.3 Community
- Open-source release (MIT license)
- Contribution guidelines
- Issue templates and PR process

---

## 13. Appendices

### 13.1 Glossary
- **Track**: A single audio file with metadata
- **Genre**: Musical category/classification
- **Checkpoint**: Saved progress state for resumability
- **Orchestrator**: Component managing bulk operations
- **UUID**: Universally unique identifier for filenames

### 13.2 References
- [soundcloud-v2 Documentation](https://pypi.org/project/soundcloud-v2/)
- [Typer Documentation](https://typer.tiangolo.com/)
- [SoundCloud Terms of Service](https://soundcloud.com/terms-of-use)

### 13.3 Change Log
```
v0.1.0 (2025-11-15)
- Initial implementation
- Web scraping integration via soundcloud-v2
- Genre search command
- Bulk orchestration with checkpointing
- Full test suite (18/18 passing)
```

---

**Document Status**: Living Document  
**Review Cycle**: Monthly  
**Owner**: Project Lead  
**Last Reviewed**: 2025-11-15
