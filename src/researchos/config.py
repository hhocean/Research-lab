"""Runtime configuration for ResearchOS."""

from __future__ import annotations

import os
from pathlib import Path

DEFAULT_DB_NAME = "researchos.db"
ENV_DB_PATH = "RESEARCHOS_DB"


def resolve_db_path(explicit: str | Path | None = None) -> Path:
    if explicit is not None:
        return Path(explicit).expanduser().resolve()
    env_value = os.environ.get(ENV_DB_PATH)
    if env_value:
        return Path(env_value).expanduser().resolve()
    return Path.cwd() / DEFAULT_DB_NAME
