from __future__ import annotations

from dataclasses import dataclass
import os
from typing import Optional

from dotenv import load_dotenv

load_dotenv()


@dataclass
class Config:
    """Configuration holder for sc_downloader.

    Loads values from environment variables. Users should provide values in
    a `.env` file or export them in their shell.
    """

    soundcloud_client_id: Optional[str] = os.getenv("SOUNDCLOUD_CLIENT_ID")
    soundcloud_client_secret: Optional[str] = os.getenv("SOUNDCLOUD_CLIENT_SECRET")
    api_base: str = os.getenv("SOUNDCLOUD_API_BASE", "https://api.soundcloud.com")
    output_dir: str = os.getenv("OUTPUT_DIR", "output")
    logs_dir: str = os.getenv("LOGS_DIR", "logs")


config = Config()
