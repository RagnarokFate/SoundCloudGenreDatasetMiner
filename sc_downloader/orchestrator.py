"""Orchestration for bulk downloading across genres.

Features:
- Batch-fetching from API with offset/limit
- Parallel downloads using ThreadPoolExecutor
- Simple rate-limit/backoff handling
- Checkpointing to resume runs
"""
from __future__ import annotations

import json
import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Dict, Iterable, List, Optional

from requests import HTTPError

from .api import SoundCloudAPI
from .downloader import download_track
from .filter import filter_tracks
from .config import config

logger = logging.getLogger(__name__)


DEFAULT_GENRES = [
    "ROCK",
    "POP",
    "ELECTRONIC",
    "JAZZ",
    "FOLK",
    "CLASSICAL",
    "BLUES",
    "COUNTRY",
    "HIPHOP",
    "REGGAE",
    "AMBIENT",
    "EXPERIMENTAL",
    "INDIE",
    "METAL",
    "FUNK",
]


class Checkpoint:
    def __init__(self, path: Path):
        self.path = path
        self.data: Dict = {"downloaded_ids": [], "offset": 0, "count": 0}
        if path.exists():
            try:
                self.data = json.loads(path.read_text(encoding="utf8"))
            except Exception:
                logger.warning("Failed to read checkpoint %s, starting fresh", path)

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.data, indent=2), encoding="utf8")


def orchestrate_genre(
    genre: str,
    target: int = 2000,
    batch_limit: int = 200,
    min_duration: Optional[int] = None,
    max_duration: Optional[int] = None,
    allowed_licenses: Optional[Iterable[str]] = None,
    max_workers: int = 8,
    api: Optional[SoundCloudAPI] = None,
    output_dir: Optional[Path] = None,
) -> None:
    """Orchestrate downloading up to `target` tracks for a single genre.

    This function uses simple checkpointing so it can be resumed later.
    """
    api = api or SoundCloudAPI()
    output_dir = output_dir or Path(config.output_dir)
    checkpoint_dir = output_dir / ".checkpoints"
    cp = Checkpoint(checkpoint_dir / f"{genre}.json")

    downloaded = set(cp.data.get("downloaded_ids", []))
    offset = cp.data.get("offset", 0)
    total_downloaded = cp.data.get("count", 0)

    logger.info("Starting orchestration for genre=%s target=%s (already %s downloaded)", genre, target, total_downloaded)

    try:
        while total_downloaded < target:
            try:
                tracks = api.search_tracks(genre=genre, limit=batch_limit, offset=offset)
            except HTTPError as exc:
                # Basic rate-limit/backoff handling
                status = getattr(exc.response, "status_code", None)
                logger.warning("API error fetching genre=%s offset=%s: %s", genre, offset, exc)
                if status == 429:
                    logger.info("Rate limited, sleeping 60s")
                    time.sleep(60)
                    continue
                else:
                    raise

            if not tracks:
                logger.info("No more tracks returned for genre=%s at offset=%s", genre, offset)
                break

            # Filter tracks
            candidates = filter_tracks(tracks, min_duration=min_duration, max_duration=max_duration, allowed_licenses=allowed_licenses)

            # Deduplicate by id and skip already-downloaded
            to_download = [t for t in candidates if t.get("id") not in downloaded]
            if not to_download:
                offset += batch_limit
                cp.data["offset"] = offset
                cp.save()
                continue

            # Parallel downloads
            with ThreadPoolExecutor(max_workers=max_workers) as ex:
                futures = {ex.submit(download_track, t, output_dir): t for t in to_download}
                for fut in as_completed(futures):
                    t = futures[fut]
                    try:
                        out = fut.result()
                        tid = t.get("id")
                        downloaded.add(tid)
                        total_downloaded += 1
                        logger.info("Downloaded %s (id=%s) -> %s (%s/%s)", t.get("title"), tid, out, total_downloaded, target)
                    except Exception as exc:
                        logger.exception("Failed to download track id=%s: %s", t.get("id"), exc)

                    # Save checkpoint incrementally
                    cp.data["downloaded_ids"] = list(downloaded)
                    cp.data["offset"] = offset
                    cp.data["count"] = total_downloaded
                    cp.save()

            # Advance offset for next batch
            offset += batch_limit
            cp.data["offset"] = offset
            cp.save()

            # Friendly pause to avoid throttling
            time.sleep(1)

    except Exception:
        logger.exception("Orchestration aborted for genre=%s. Checkpoint saved.", genre)
        cp.data["downloaded_ids"] = list(downloaded)
        cp.data["offset"] = offset
        cp.data["count"] = total_downloaded
        cp.save()
        raise


def orchestrate_genres(
    genres: Optional[List[str]] = None,
    **kwargs,
) -> None:
    genres = genres or DEFAULT_GENRES
    for g in genres:
        orchestrate_genre(g, **kwargs)
