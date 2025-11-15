import json
from pathlib import Path

import pytest

from sc_downloader.api import SoundCloudAPI
from sc_downloader.cli import app


class DummyAPI(SoundCloudAPI):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)

    def search_tracks(self, genre: str, limit: int = 50, offset: int = 0):
        # return simple fake tracks
        return [
            {"id": 1, "title": "A", "duration": 60_000, "genre": genre, "stream_url": "http://example/t1.mp3", "permalink_url": "http://example/t1"},
            {"id": 2, "title": "B", "duration": 120_000, "genre": genre, "stream_url": "http://example/t2.mp3", "permalink_url": "http://example/t2"},
        ]


def test_cli_dry_run(monkeypatch, tmp_path: Path, runner=pytest.MonkeyPatch()):
    # Patch the API to use DummyAPI to avoid network
    from typer.testing import CliRunner

    runner = CliRunner()

    monkeypatch.setattr("sc_downloader.cli.SoundCloudAPI", DummyAPI)

    result = runner.invoke(app, ["download", "--genre", "ROCK", "--limit", "2", "--dry-run"])
    assert result.exit_code == 0
    assert "DRY RUN" in result.output
