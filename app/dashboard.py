"""Dashboard de la Tasa Representativa del Mercado colombiana."""

import logging
import sqlite3
import sys
from datetime import timedelta
from io import BytesIO
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# Streamlit también ejecuta este archivo directamente desde el directorio app.
project_root = str(Path(__file__).resolve().parents[1])
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from run_pipeline import run_pipeline
from src.database.connection import database_path
from src.database.queries import read_trm
from src.etl.extract import ExtractionError

LOGGER = logging.getLogger(__name__)
SOURCE = (
    "https://www.datos.gov.co/Econom-a-y-Finanzas/"
    "Tasa-de-Cambio-Representativa-del-Mercado-TRM/32sa-8pi3"
)
CATEGORY_COLORS = {"Alza": "#047857", "Baja": "#be123c", "Sin cambio": "#64748b"}


def figure_layout(fig: go.Figure, y_label: str, *, height: int) -> None:
    fig.update_layout(
        height=height,
        xaxis_title=None,
        yaxis_title=y_label,
        separators=",.",
        margin={"l": 4, "r": 8, "t": 18, "b": 8},
    )


def render_charts(data: pd.DataFrame) -> None:
    timeline = data.set_index("fecha").asfreq("D")
    show_markers = len(timeline) == 1 or timeline["trm_cop"].isna().any()
    mode = "lines+markers" if show_markers else "lines"
    trend = go.Figure()
    for field, name, color, dash in (
        ("trm_cop", "TRM diaria", "#047857", "solid"),
        ("promedio_movil_7d", "Promedio móvil · 7 días", "#2563eb", "dash"),
        ("promedio_movil_30d", "Promedio móvil · 30 días", "#b45309", "dot"),
    ):
        trend.add_scatter(
            x=timeline.index,
            y=timeline[field],
            name=name,
            mode=mode,
            line={"color": color, "width": 2, "dash": dash},
            marker={"size": 4},
            hovertemplate="%{y:,.2f} COP",
        )
    figure_layout(trend, "COP por USD", height=380)
    trend.update_layout(hovermode="x unified", legend={"orientation": "h", "y": -0.22})
    trend.update_xaxes(hoverformat="%d/%m/%Y")
    st.subheader("Evolución de la TRM")
    st.plotly_chart(trend, width="stretch", key="trm_trend")

    left, right = st.columns(2)
    with left:
        st.subheader("Variación diaria")
        changes = data.dropna(subset=["variacion_pct"])
        variation = px.bar(
            changes,
            x="fecha",
            y="variacion_pct",
            color="categoria",
            color_discrete_map=CATEGORY_COLORS,
        )
        variation.update_traces(
            hovertemplate="%{x|%d/%m/%Y}<br>%{y:+.2f}%<extra></extra>"
        )
        variation.update_layout(legend={"orientation": "h", "title": None, "y": -0.25})
        variation.update_yaxes(ticksuffix="%")
        if changes.empty:
            variation.add_annotation(
                text="Sin variaciones disponibles en la selección",
                x=0.5, y=0.5, xref="paper", yref="paper", showarrow=False,
            )
        figure_layout(variation, "Cambio frente al día anterior", height=300)
        st.plotly_chart(variation, width="stretch", key="daily_change")

    with right:
        st.subheader("TRM promedio por mes")
        monthly = data.groupby(data["fecha"].dt.to_period("M"))["trm_cop"].agg(
            promedio="mean", dias="size"
        )
        averages = go.Figure(
            go.Bar(
                x=monthly.index.to_timestamp(),
                y=monthly["promedio"],
                customdata=monthly["dias"],
                marker_color="#047857",
                hovertemplate="%{x|%m/%Y}<br>%{y:,.2f} COP<br>%{customdata} días<extra></extra>",
            )
        )
        averages.update_xaxes(tickformat="%m/%Y")
        figure_layout(averages, "COP por USD", height=300)
        st.plotly_chart(averages, width="stretch", key="monthly_average")


def render_downloads(data: pd.DataFrame) -> None:
    export = data.assign(fecha=data["fecha"].dt.date)
    excel = BytesIO()
    export.to_excel(excel, index=False, sheet_name="TRM", engine="openpyxl")
    csv, xlsx, _ = st.columns([1, 1, 3])
    csv.download_button(
        "Descargar CSV",
        data=export.to_csv(index=False).encode("utf-8-sig"),
        file_name="trm_colombia.csv",
        mime="text/csv",
        on_click="ignore",
    )
    xlsx.download_button(
        "Descargar Excel",
        data=excel.getvalue(),
        file_name="trm_colombia.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        on_click="ignore",
    )


def cop(value: float) -> str:
    amount = f"{value:,.2f}".translate(str.maketrans(",.", ".,"))
    return f"{amount} COP"


def main() -> None:
    st.set_page_config(page_title="TRM Colombia", layout="wide")
    st.title("TRM Colombia")
    st.caption("Tasa Representativa del Mercado · Pesos colombianos por dólar estadounidense")
    st.sidebar.header("Filtros")
    refresh = st.sidebar.button("Actualizar datos", type="primary", width="stretch")
    path = database_path()
    has_database = path.is_file()
    if refresh or not has_database:
        try:
            with st.spinner("Consultando Datos Abiertos Colombia…"):
                run_pipeline()
        except (ExtractionError, OSError, ValueError, sqlite3.Error):
            LOGGER.exception("No se pudo actualizar la TRM.")
            if not has_database:
                st.error("No se pudo iniciar la base. Usa «Actualizar datos» para reintentar.")
                st.stop()
            st.warning("La actualización falló. Se muestra la última serie guardada.")
        else:
            if refresh:
                st.sidebar.success("Datos actualizados.")

    try:
        data = read_trm(path)
    except (OSError, sqlite3.Error, pd.errors.DatabaseError):
        LOGGER.exception("No se pudo leer la base de TRM.")
        st.error("No se pudo leer la base local. Usa «Actualizar datos» para reintentar.")
        st.stop()
    if data.empty:
        st.info("La base está vacía. Usa «Actualizar datos» para cargar la serie.")
        st.stop()

    first_date = data["fecha"].min().date()
    last_date = data["fecha"].max().date()
    dates = st.sidebar.date_input(
        "Rango de fechas",
        value=(max(first_date, last_date - timedelta(days=89)), last_date),
        min_value=first_date,
        max_value=last_date,
        format="DD/MM/YYYY",
        key="date_range",
    )
    categories = st.sidebar.multiselect(
        "Categoría de variación",
        options=sorted(data["categoria"].unique()),
        placeholder="Todas las categorías",
        key="variation_categories",
    )
    st.sidebar.markdown(f"[Fuente oficial · Superintendencia Financiera]({SOURCE})")
    if len(dates) != 2:
        st.info("Selecciona una fecha inicial y una fecha final.")
        st.stop()
    start, end = (pd.Timestamp(date) for date in dates)
    selection = data.loc[data["fecha"].between(start, end)]
    if categories:
        selection = selection.loc[selection["categoria"].isin(categories)]
    if selection.empty:
        st.info("No hay datos para el rango y las categorías seleccionados.")
        st.stop()

    latest = selection.iloc[-1]
    percent = latest["variacion_pct"]
    change = "—" if pd.isna(percent) else f"{percent:+.2f}%".replace(".", ",")
    rate, variation, mean, days = st.columns(4)
    rate.metric(f"TRM del {latest['fecha']:%d/%m/%Y}", cop(latest["trm_cop"]), border=True)
    variation.metric("Variación diaria", change, border=True)
    mean.metric("TRM promedio de la selección", cop(selection["trm_cop"].mean()), border=True)
    days.metric("Días seleccionados", f"{len(selection):,}".replace(",", "."), border=True)

    render_charts(selection)
    render_downloads(selection)


if __name__ == "__main__":
    main()
