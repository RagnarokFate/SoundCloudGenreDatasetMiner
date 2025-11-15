from pathlib import Path
import json

from sc_downloader.utils import make_uuid, write_metadata
from sc_downloader.validator import validate_metadata


def test_make_uuid():
    u = make_uuid()
    assert isinstance(u, str) and len(u) >= 32


def test_write_and_validate(tmp_path: Path):
    dest = tmp_path / "track.mp3"
    dest.write_bytes(b"")
    meta = {"id": 1, "title": "t", "uuid": "abc", "duration": 1000}
    write_metadata(dest, meta)
    meta_path = dest.with_suffix(dest.suffix + ".json")
    assert meta_path.exists()
    data = json.loads(meta_path.read_text(encoding="utf8"))
    assert validate_metadata(data)
