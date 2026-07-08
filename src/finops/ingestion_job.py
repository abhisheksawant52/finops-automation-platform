"""Batch ingestion entrypoint invoked by the daily Kubernetes CronJob.

Pulls the previous day's cost & usage data from AWS Cost Explorer and persists
it via the service layer. Designed to run to completion and exit, so it can be
scheduled as a ``batch/v1`` CronJob.
"""

from __future__ import annotations

from datetime import date, timedelta

from .config import get_settings
from .logging_config import configure_logging, get_logger
from .service import FinOpsService

logger = get_logger(__name__)


def run_daily_ingestion(as_of: date | None = None) -> int:
    """Ingest the single day ending on *as_of* (defaults to yesterday).

    Returns:
        The number of cost records ingested.
    """
    settings = get_settings()
    configure_logging(settings.log_level)

    end = as_of or date.today()
    start = end - timedelta(days=1)
    service = FinOpsService(settings=settings)

    logger.info("daily_ingestion_start", start=start.isoformat(), end=end.isoformat())
    count = service.ingest_cost_explorer(start=start, end=end)
    logger.info("daily_ingestion_complete", records=count)
    return count


def main() -> None:
    """Module entrypoint for ``python -m finops.ingestion_job``."""
    run_daily_ingestion()


if __name__ == "__main__":
    main()
