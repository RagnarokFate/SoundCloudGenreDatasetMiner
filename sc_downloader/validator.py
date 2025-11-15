"""Data validation utilities for downloaded tracks."""
from __future__ import annotations

from typing import Dict, Any


def validate_metadata(metadata: Dict[str, Any]) -> bool:
    """Validate minimal metadata for a downloaded track.

    Must contain `id`, `title`, `uuid` and `duration`.
    """
    required = ["id", "title", "uuid", "duration"]
    for k in required:
        if k not in metadata:
            return False
    return True
