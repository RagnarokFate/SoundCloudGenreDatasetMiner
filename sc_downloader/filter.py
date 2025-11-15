"""Filtering and selection logic for tracks."""
from __future__ import annotations

from typing import Dict, Iterable, List, Optional


def duration_filter(track: Dict, min_duration: Optional[int] = None, max_duration: Optional[int] = None) -> bool:
    """Return True if `track` meets duration constraints (seconds).

    SoundCloud returns duration in milliseconds commonly under `duration`.
    """
    duration_ms = track.get("duration")
    if duration_ms is None:
        return False
    duration_s = int(duration_ms) // 1000
    if min_duration is not None and duration_s < min_duration:
        return False
    if max_duration is not None and duration_s > max_duration:
        return False
    return True


def license_filter(track: Dict, allowed_licenses: Optional[Iterable[str]] = None) -> bool:
    """Check the license field if present.

    If `allowed_licenses` is None, accept any license.
    """
    if allowed_licenses is None:
        return True
    license_field = track.get("license")
    if not license_field:
        return False
    return license_field.lower() in {x.lower() for x in allowed_licenses}


def filter_tracks(tracks: Iterable[Dict], min_duration: Optional[int] = None, max_duration: Optional[int] = None, allowed_licenses: Optional[Iterable[str]] = None) -> List[Dict]:
    """Return list of tracks that pass all filters."""
    out = []
    for t in tracks:
        if not duration_filter(t, min_duration, max_duration):
            continue
        if not license_filter(t, allowed_licenses):
            continue
        out.append(t)
    return out
