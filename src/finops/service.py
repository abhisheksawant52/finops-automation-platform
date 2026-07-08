"""Orchestration layer combining ingestion, analytics, rightsizing, budgets."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date

from . import analytics, budgets, rightsizing
from .config import Settings, get_settings
from .ingestion import CostIngestor
from .logging_config import get_logger
from .models import (
    Budget,
    BudgetAlert,
    CostRecord,
    CostSummary,
    ResourceUtilization,
    RightsizingRecommendation,
)

logger = get_logger(__name__)


class FinOpsService:
    """High-level facade over the FinOps building blocks.

    In-memory stores are used for cost records and budgets so the scaffold is
    runnable without external infrastructure; swap these for the SQLAlchemy
    persistence layer referenced by ``FINOPS_COST_DB_URL`` in production.
    """

    def __init__(self, settings: Settings | None = None, ingestor: CostIngestor | None = None):
        self.settings = settings or get_settings()
        self.ingestor = ingestor or CostIngestor(
            region=self.settings.aws_region, currency=self.settings.currency
        )
        self._records: list[CostRecord] = []
        self._budgets: list[Budget] = []

    # -- Data loading ------------------------------------------------------

    def ingest_from_csv(self, path: str) -> int:
        """Load cost records from a CUR/CSV file; returns the count ingested."""
        records = self.ingestor.load_csv(path)
        self._records.extend(records)
        logger.info("ingest_from_csv", path=path, count=len(records))
        return len(records)

    def ingest_cost_explorer(self, start: date, end: date) -> int:
        """Pull cost records from AWS Cost Explorer; returns the count ingested."""
        records = self.ingestor.fetch_cost_and_usage(start, end)
        self._records.extend(records)
        return len(records)

    def load_records(self, records: Iterable[CostRecord]) -> None:
        """Replace the in-memory record set (primarily for tests/demos)."""
        self._records = list(records)

    def add_budget(self, budget: Budget) -> None:
        """Register a budget for evaluation."""
        self._budgets.append(budget)

    @property
    def records(self) -> list[CostRecord]:
        """Return the currently loaded cost records."""
        return self._records

    # -- Analytics ---------------------------------------------------------

    def cost_summary(self, dimension: str = "service", limit: int = 10) -> list[CostSummary]:
        """Return top spenders along *dimension*."""
        return analytics.top_spenders(self._records, dimension=dimension, limit=limit)

    def trend(self) -> dict[str, object]:
        """Return month-over-month totals and the latest percent change."""
        return {
            "monthly": analytics.month_over_month(self._records),
            "change_pct": analytics.trend_pct(self._records),
        }

    def anomalies(self, dimension: str = "service") -> list[CostSummary]:
        """Return spend anomalies along *dimension*."""
        return analytics.detect_anomalies(self._records, dimension=dimension)

    # -- Rightsizing -------------------------------------------------------

    def rightsizing_recommendations(
        self, metrics: Iterable[ResourceUtilization]
    ) -> list[RightsizingRecommendation]:
        """Return rightsizing recommendations for the supplied metrics."""
        return rightsizing.recommend_all(
            metrics, cpu_target=self.settings.rightsizing_cpu_target
        )

    # -- Budgets -----------------------------------------------------------

    def budget_status(self, as_of: date | None = None) -> list[BudgetAlert]:
        """Evaluate all registered budgets and return triggered alerts."""
        return budgets.evaluate_budgets(
            self._budgets,
            self._records,
            as_of or date.today(),
            threshold_pct=self.settings.budget_alert_threshold_pct,
        )
