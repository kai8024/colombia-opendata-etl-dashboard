"""Prueba de visualización de la TRM para una única fecha."""

import json
from datetime import date
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from src.etl.load import load_trm
from src.etl.transform import transform_trm


def test_single_date_chart_displays_markers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    database = tmp_path / "analytics.db"
    records = [
        {
            "vigenciadesde": "2025-01-01",
            "vigenciahasta": "2025-01-03",
            "valor": "4000",
            "unidad": "COP",
        }
    ]
    load_trm(transform_trm(records), path=database)
    monkeypatch.setenv("ANALYTICS_DB_PATH", str(database))
    dashboard = Path(__file__).resolve().parents[1] / "app" / "dashboard.py"
    app = AppTest.from_file(str(dashboard)).run()
    assert not app.exception

    day = date(2025, 1, 2)
    app.sidebar.date_input(key="date_range").set_value((day, day)).run()

    assert not app.exception
    figure = json.loads(app.get("plotly_chart")[0].proto.spec)
    assert "markers" in figure["data"][0]["mode"]
