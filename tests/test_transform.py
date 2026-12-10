"""Pruebas de limpieza, vigencias e indicadores diarios de la TRM."""

import pandas as pd
import pytest

from src.etl.transform import SERIES_COLUMNS, transform_trm


def period(start: str, end: str, value: str) -> dict[str, str]:
    return {"vigenciadesde": start, "vigenciahasta": end, "valor": value, "unidad": "COP"}


@pytest.mark.parametrize(
    "invalid",
    [
        {"vigenciadesde": "fecha inválida"},
        {"vigenciahasta": None},
        {"vigenciahasta": "2025-01-01"},
        {"valor": None},
        {"valor": "0"},
        {"valor": "-10"},
        {"valor": "inf"},
        {"unidad": "USD"},
    ],
)
def test_rejects_invalid_periods(invalid: dict[str, object]) -> None:
    records = [
        period("2025-01-01T00:00:00.000", "2025-01-01", "4000") | {"unidad": " cop "},
        period("2025-01-02", "2025-01-02", "4200") | invalid,
    ]

    series = transform_trm(records)

    assert series["fecha"].tolist() == [pd.Timestamp("2025-01-01")]
    assert series["trm_cop"].tolist() == [4000.0]


def test_expands_inclusive_ranges_in_chronological_order() -> None:
    weekend = period("2025-01-04T00:00:00.000", "2025-01-06", "4000")
    correction = period("2025-01-06", "2025-01-06", "4200")

    series = transform_trm([correction, weekend, weekend])

    assert series["fecha"].tolist() == list(pd.date_range("2025-01-04", "2025-01-06"))
    assert series["trm_cop"].tolist() == [4000, 4000, 4200]
    assert series["categoria"].tolist() == ["Sin dato previo", "Sin cambio", "Alza"]
    assert series.loc[2, "variacion_pct"] == pytest.approx(5.0)


def test_moving_averages_require_full_calendar_windows() -> None:
    records = [
        period(date.date().isoformat(), date.date().isoformat(), str(value))
        for value, date in enumerate(pd.date_range("2025-01-01", periods=30), start=101)
    ]

    series = transform_trm(records)

    assert series.loc[:5, "promedio_movil_7d"].isna().all()
    assert series.loc[6, "promedio_movil_7d"] == pytest.approx(104.0)
    assert series.loc[:28, "promedio_movil_30d"].isna().all()
    assert series.loc[29, "promedio_movil_30d"] == pytest.approx(115.5)


def test_gap_leaves_daily_change_undefined() -> None:
    series = transform_trm(
        [
            period("2025-01-01", "2025-01-06", "4000"),
            period("2025-01-08", "2025-01-08", "4300"),
            period("2025-01-09", "2025-01-09", "4085"),
        ]
    ).set_index("fecha")

    assert pd.Timestamp("2025-01-07") not in series.index
    assert pd.isna(series.loc["2025-01-08", "variacion_pct"])
    assert pd.isna(series.loc["2025-01-08", "promedio_movil_7d"])
    assert series.loc["2025-01-08", "categoria"] == "Sin dato previo"
    assert series.loc["2025-01-09", "variacion_pct"] == pytest.approx(-5.0)
    assert series.loc["2025-01-09", "categoria"] == "Baja"


def test_empty_input_preserves_output_columns() -> None:
    series = transform_trm([])

    assert series.empty
    assert tuple(series.columns) == SERIES_COLUMNS
