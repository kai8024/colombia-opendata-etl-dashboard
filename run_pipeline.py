"""Punto de entrada del proceso ETL de la TRM colombiana."""

import logging
from time import perf_counter

from src.etl.extract import extract_trm
from src.etl.load import load_trm
from src.etl.transform import transform_trm
from src.logging_config import configure_logging

LOGGER = logging.getLogger(__name__)


def run_pipeline() -> int:
    """Ejecuta la extracción, transformación y carga. Devuelve los días cargados."""
    configure_logging()
    started = perf_counter()
    records = extract_trm()
    series = transform_trm(records)
    count = load_trm(series)
    LOGGER.info("Pipeline finalizado en %.2f s", perf_counter() - started)
    return count


def main() -> int:
    try:
        run_pipeline()
    except Exception:
        LOGGER.exception("El pipeline de TRM falló.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
