"""Limpieza y cálculo de indicadores diarios de la TRM."""

import logging
from collections.abc import Iterable, Mapping

import pandas as pd

from src.etl.extract import TRM_FIELDS

LOGGER = logging.getLogger(__name__)
SERIES_COLUMNS = (
    "fecha",
    "trm_cop",
    "promedio_movil_7d",
    "promedio_movil_30d",
    "variacion_pct",
    "categoria",
)


def transform_trm(records: Iterable[Mapping[str, object]]) -> pd.DataFrame:
    """Expande vigencias inclusivas y calcula indicadores en días calendario."""
    periods = pd.DataFrame.from_records(list(records), columns=TRM_FIELDS)
    for column in ("vigenciadesde", "vigenciahasta"):
        dates = pd.to_datetime(periods[column], format="ISO8601", errors="coerce", utc=True)
        periods[column] = dates.dt.tz_localize(None).dt.normalize()

    periods["valor"] = pd.to_numeric(periods["valor"], errors="coerce")
    valid = (
        periods["vigenciahasta"].ge(periods["vigenciadesde"])
        & periods["valor"].between(0, float("inf"), inclusive="neither")
        & periods["unidad"].astype("string").str.strip().str.upper().eq("COP")
    )
    clean = (
        periods.loc[valid.fillna(False)]
        .sort_values(["vigenciadesde", "vigenciahasta"], kind="stable")
        .drop_duplicates("vigenciadesde", keep="last")
    )
    LOGGER.info("Vigencias válidas: %d de %d", len(clean), len(periods))
    if clean.empty:
        return pd.DataFrame(columns=SERIES_COLUMNS)

    dates_by_period = [
        pd.date_range(start, end, freq="D")
        for start, end in zip(clean["vigenciadesde"], clean["vigenciahasta"], strict=True)
    ]
    daily = (
        clean[["valor"]]
        .assign(fecha=dates_by_period)
        .explode("fecha", ignore_index=True)
        .drop_duplicates("fecha", keep="last")
        .sort_values("fecha")
        .rename(columns={"valor": "trm_cop"})
        .set_index("fecha")
    )
    daily.index = pd.DatetimeIndex(daily.index, name="fecha")
    daily["trm_cop"] = daily["trm_cop"].astype(float)
    trm = daily["trm_cop"]
    daily["promedio_movil_7d"] = trm.rolling("7D", min_periods=7).mean()
    daily["promedio_movil_30d"] = trm.rolling("30D", min_periods=30).mean()
    consecutive = daily.index.to_series().diff().eq(pd.Timedelta(days=1))
    change = trm.pct_change(fill_method=None).mul(100).where(consecutive)
    daily["variacion_pct"] = change
    daily["categoria"] = "Sin dato previo"
    daily.loc[change.gt(0), "categoria"] = "Alza"
    daily.loc[change.lt(0), "categoria"] = "Baja"
    daily.loc[change.eq(0), "categoria"] = "Sin cambio"
    return daily.reset_index()
