from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    db_url: str
    http_timeout_seconds: int
    riftdecks_use_mirror: bool


def get_settings() -> Settings:
    db_url = os.getenv("RIFTBOUND_DB_URL", "sqlite:///data/riftbound.db")
    timeout = int(os.getenv("RIFTBOUND_HTTP_TIMEOUT", "30"))
    mirror = os.getenv("RIFTBOUND_USE_JINA_MIRROR", "1") not in {"0", "false", "False"}
    return Settings(
        db_url=db_url,
        http_timeout_seconds=timeout,
        riftdecks_use_mirror=mirror,
    )
