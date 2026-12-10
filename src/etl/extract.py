"""Extracción desde la API pública de Datos Abiertos Colombia."""

import logging

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

LOGGER = logging.getLogger(__name__)
TRM_URL = "https://www.datos.gov.co/resource/32sa-8pi3.json"
TRM_FIELDS = ("vigenciadesde", "vigenciahasta", "valor", "unidad")
PAGE_SIZE = 2000


class ExtractionError(RuntimeError):
    """La API no entregó el conjunto de datos completo."""


def extract_trm() -> list[dict[str, str]]:
    """Descarga todas las páginas en un orden estable, sin credenciales."""
    retries = Retry(
        total=3,
        backoff_factor=1,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=frozenset({"GET"}),
    )
    records: list[dict[str, str]] = []

    with requests.Session() as session:
        session.mount("https://", HTTPAdapter(max_retries=retries))
        while True:
            offset = len(records)
            try:
                response = session.get(
                    TRM_URL,
                    params={
                        "$select": ",".join(TRM_FIELDS),
                        "$order": "vigenciadesde ASC, :id ASC",
                        "$limit": PAGE_SIZE,
                        "$offset": offset,
                    },
                    timeout=(5, 30),
                )
                response.raise_for_status()
                page = response.json()
            except (requests.RequestException, ValueError) as exc:
                raise ExtractionError(
                    f"No se pudo leer la página de la TRM con offset {offset}."
                ) from exc

            if not isinstance(page, list) or not all(isinstance(row, dict) for row in page):
                raise ExtractionError("La API devolvió un formato JSON inesperado.")
            records.extend(page)
            LOGGER.debug("Offset %d: %d filas recibidas", offset, len(page))
            if len(page) < PAGE_SIZE:
                break

    if not records:
        raise ExtractionError("La API de la TRM devolvió una serie vacía.")
    LOGGER.info("Vigencias extraídas de Socrata: %d", len(records))
    return records
