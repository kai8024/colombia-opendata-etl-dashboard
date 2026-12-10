"""Persistencia transaccional de la serie de TRM en SQLite."""

import logging
import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd

from src.database.connection import database_path
from src.etl.transform import SERIES_COLUMNS

LOGGER = logging.getLogger(__name__)

CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS trm_diaria (
    fecha TEXT PRIMARY KEY NOT NULL,
    trm_cop REAL NOT NULL CHECK (trm_cop > 0),
    promedio_movil_7d REAL,
    promedio_movil_30d REAL,
    variacion_pct REAL,
    categoria TEXT NOT NULL
)
"""

INSERT_ROW = """
INSERT INTO trm_diaria (
    fecha, trm_cop, promedio_movil_7d, promedio_movil_30d, variacion_pct, categoria
) VALUES (?, ?, ?, ?, ?, ?)
"""


def load_trm(data: pd.DataFrame, path: Path | None = None) -> int:
    """Reemplaza la serie completa en una transacción y devuelve su tamaño."""
    if data.empty:
        raise ValueError("La serie transformada está vacía.")
    target = database_path() if path is None else path
    target.parent.mkdir(parents=True, exist_ok=True)

    rows = data.loc[:, list(SERIES_COLUMNS)].copy()
    rows["fecha"] = rows["fecha"].dt.strftime("%Y-%m-%d")
    rows = rows.astype(object).where(rows.notna(), None)
    with closing(sqlite3.connect(target, timeout=30)) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute(CREATE_TABLE)
        connection.execute("DELETE FROM trm_diaria")
        connection.executemany(INSERT_ROW, rows.itertuples(index=False, name=None))

    LOGGER.info("Serie publicada en %s: %d días", target, len(rows))
    return len(rows)
