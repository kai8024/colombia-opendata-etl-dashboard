"""Ubicación de la base de datos del proyecto."""

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def database_path() -> Path:
    """Permite alojar SQLite en un disco persistente durante el despliegue."""
    override = os.getenv("ANALYTICS_DB_PATH")
    if override:
        return Path(override).expanduser().resolve()
    return PROJECT_ROOT / "data" / "analytics.db"
