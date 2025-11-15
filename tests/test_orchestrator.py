import json
from pathlib import Path

from sc_downloader.orchestrator import orchestrate_genre


def test_orchestrator_checkpointing(tmp_path: Path, monkeypatch):
    # Create a dummy API that returns two fake tracks then empty
    class DummyAPI:
        def __init__(self):
            self.calls = 0

        def search_tracks(self, genre, limit=50, offset=0):
            self.calls += 1
            if self.calls == 1:
                return [{"id": "t1", "title": "A", "duration": 60_000, "genre": genre, "stream_url": "http://ex/t1.mp3"}]
            return []

    # Monkeypatch download_track to just write a dummy file without network access
    def fake_download(t, output_dir: Path):
        out = output_dir / t.get("genre", "unknown") / f"{t.get('id')}.mp3"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(b"fake audio data")
        # write metadata file
        meta = {"id": t.get("id"), "title": t.get("title"), "uuid": t.get("id"), "duration": t.get("duration")}
        (out.with_suffix(out.suffix + ".json")).write_text(json.dumps(meta), encoding="utf8")
        return out

    # Patch the download_track function to avoid network calls
    import sc_downloader.orchestrator
    monkeypatch.setattr(sc_downloader.orchestrator, "download_track", fake_download)

    api = DummyAPI()
    # Run orchestration with small target so it completes quickly
    orchestrate_genre("TESTGENRE", target=1, batch_limit=1, api=api, output_dir=tmp_path)

    # Checkpoint file should exist
    cp = tmp_path / ".checkpoints" / "TESTGENRE.json"
    assert cp.exists()
    data = json.loads(cp.read_text(encoding="utf8"))
    assert data.get("count", 0) >= 1
    assert len(data.get("downloaded_ids", [])) >= 1
    
    # Verify downloaded file exists
    downloaded_file = tmp_path / "TESTGENRE" / "t1.mp3"
    assert downloaded_file.exists()
    assert downloaded_file.read_bytes() == b"fake audio data"

