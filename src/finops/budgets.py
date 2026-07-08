"""Budget definitions and evaluation against actual and forecast spend."""

from __future__ import annotations

import calendar
from collections.abc import Iterable
from datetime import date

from .analytics import aggregate
from .logging_config import get_logger
from .models import Budget, BudgetAlert, CostRecord

logger = get_logger(__name__)


def forecast_month_end(spend_to_date: float, as_of: date) -> float:
    """Linearly forecast end-of-month spend from month-to-date spend.

    Args:
        spend_to_date: Cumulative spend from the first of the month to *as_of*.
        as_of: The date the month-to-date figure was measured on.

    Returns:
        The projected total spend for the full calendar month.
    """
    days_in_month = calendar.monthrange(as_of.year, as_of.month)[1]
    elapsed = as_of.day
    if elapsed <= 0:
        return spend_to_date
    daily_run_rate = spend_to_date / elapsed
    return round(daily_run_rate * days_in_month, 2)


def _spend_for_budget(records: Iterable[CostRecord], budget: Budget) -> float:
    """Total spend attributable to *budget* across *records*."""
    summaries = aggregate(records, budget.scope)
    for summary in summaries:
        if summary.key == budget.scope_value:
            return summary.total
    return 0.0


def evaluate_budget(
    budget: Budget,
    records: Iterable[CostRecord],
    as_of: date,
    threshold_pct: float = 90.0,
) -> BudgetAlert | None:
    """Evaluate one budget, returning a :class:`BudgetAlert` if breached.

    An alert is produced when either actual or forecast spend reaches
    *threshold_pct* of the monthly limit. Severity is ``critical`` once actual
    or forecast spend meets or exceeds 100% of the limit, otherwise ``warning``.

    Args:
        budget: The budget definition to evaluate.
        records: Cost records for the current month.
        as_of: Date used to forecast end-of-month spend.
        threshold_pct: Utilization percent that triggers an alert.

    Returns:
        A :class:`BudgetAlert` when breached, otherwise ``None``.
    """
    records = list(records)
    actual = _spend_for_budget(records, budget)
    forecast = forecast_month_end(actual, as_of)
    utilization_pct = round(actual / budget.monthly_limit * 100, 2)
    forecast_pct = round(forecast / budget.monthly_limit * 100, 2)

    if utilization_pct < threshold_pct and forecast_pct < threshold_pct:
        return None

    severity = "critical" if utilization_pct >= 100 or forecast_pct >= 100 else "warning"
    message = (
        f"Budget '{budget.name}' for {budget.scope}={budget.scope_value} at "
        f"{utilization_pct:.1f}% of {budget.monthly_limit:.2f} {budget.currency} "
        f"(forecast {forecast_pct:.1f}%)."
    )
    logger.info(
        "budget_alert",
        budget=budget.name,
        severity=severity,
        utilization_pct=utilization_pct,
        forecast_pct=forecast_pct,
    )
    return BudgetAlert(
        budget_name=budget.name,
        scope=budget.scope,
        scope_value=budget.scope_value,
        monthly_limit=budget.monthly_limit,
        actual_spend=round(actual, 2),
        forecast_spend=forecast,
        utilization_pct=utilization_pct,
        forecast_pct=forecast_pct,
        severity=severity,
        message=message,
    )


def evaluate_budgets(
    budgets: Iterable[Budget],
    records: Iterable[CostRecord],
    as_of: date,
    threshold_pct: float = 90.0,
) -> list[BudgetAlert]:
    """Evaluate many budgets and return all triggered alerts."""
    records = list(records)
    alerts = [
        alert
        for budget in budgets
        if (alert := evaluate_budget(budget, records, as_of, threshold_pct)) is not None
    ]
    return alerts
