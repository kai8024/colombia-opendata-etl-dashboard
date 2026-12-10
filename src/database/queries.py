"""Lectura de la serie publicada en SQLite."""

import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd

READ_SERIES = """
SELECT fecha, trm_cop, promedio_movil_7d, promedio_movil_30d, variacion_pct, categoria
FROM trm_diaria
ORDER BY fecha
"""


def read_trm(path: Path) -> pd.DataFrame:
    uri = f"{path.resolve().as_uri()}?mode=ro"
    with closing(sqlite3.connect(uri, uri=True, timeout=30)) as connection:
        return pd.read_sql_query(READ_SERIES, connection, parse_dates=["fecha"])
