"""Cost analytics: aggregation, trend analysis, top spenders, anomaly flags."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable

from .logging_config import get_logger
from .models import CostRecord, CostSummary

logger = get_logger(__name__)


def _dimension_value(record: CostRecord, dimension: str) -> str:
    """Resolve the grouping key for *record* along *dimension*.

    Supports the built-in dimensions ``service``, ``account``/``account_id``,
    and ``region``, plus ``tag:<key>`` to group by a cost allocation tag.
    """
    if dimension.startswith("tag:"):
        return record.tags.get(dimension.split(":", 1)[1], "untagged")
    if dimension in {"account", "account_id"}:
        return record.account_id
    if dimension == "service":
        return record.service
    if dimension == "region":
        return record.region
    raise ValueError(f"Unsupported aggregation dimension: {dimension!r}")


def aggregate(records: Iterable[CostRecord], dimension: str = "service") -> list[CostSummary]:
    """Aggregate total spend grouped by *dimension*, sorted high to low.

    Args:
        records: Cost records to aggregate.
        dimension: ``service``, ``account``, ``region``, or ``tag:<key>``.

    Returns:
        A list of :class:`CostSummary`, descending by total spend.
    """
    totals: dict[str, float] = defaultdict(float)
    counts: dict[str, int] = defaultdict(int)
    currency = "USD"
    for record in records:
        key = _dimension_value(record, dimension)
        totals[key] += record.amount
        counts[key] += 1
        currency = record.currency
    summaries = [
        CostSummary(
            dimension=dimension,
            key=key,
            total=round(total, 2),
            currency=currency,
            record_count=counts[key],
        )
        for key, total in totals.items()
    ]
    summaries.sort(key=lambda s: s.total, reverse=True)
    return summaries


def top_spenders(
    records: Iterable[CostRecord], dimension: str = "service", limit: int = 5
) -> list[CostSummary]:
    """Return the *limit* highest-spending values along *dimension*."""
    return aggregate(records, dimension)[:limit]


def month_over_month(records: Iterable[CostRecord]) -> dict[str, float]:
    """Return total spend keyed by ``YYYY-MM`` month, sorted chronologically."""
    totals: dict[str, float] = defaultdict(float)
    for record in records:
        totals[record.date.strftime("%Y-%m")] += record.amount
    return {month: round(totals[month], 2) for month in sorted(totals)}


def trend_pct(records: Iterable[CostRecord]) -> float | None:
    """Compute the percent change between the two most recent months.

    Returns ``None`` when fewer than two months of data are present or the
    prior month had zero spend.
    """
    monthly = month_over_month(records)
    months = list(monthly)
    if len(months) < 2:
        return None
    previous, latest = monthly[months[-2]], monthly[months[-1]]
    if previous == 0:
        return None
    return round((latest - previous) / previous * 100, 2)


def detect_anomalies(
    records: Iterable[CostRecord], dimension: str = "service", spike_factor: float = 2.0
) -> list[CostSummary]:
    """Flag dimension values whose spend exceeds *spike_factor* x the mean.

    A simple, dependency-free heuristic: any key whose total is at least
    ``spike_factor`` times the average total across all keys is returned.

    Args:
        records: Cost records to scan.
        dimension: Dimension to group by before comparing.
        spike_factor: Multiple of the mean above which a key is anomalous.

    Returns:
        The anomalous summaries, descending by total spend.
    """
    summaries = aggregate(records, dimension)
    if not summaries:
        return []
    mean_total = sum(s.total for s in summaries) / len(summaries)
    threshold = mean_total * spike_factor
    anomalies = [s for s in summaries if s.total >= threshold]
    logger.info(
        "detect_anomalies",
        dimension=dimension,
        threshold=round(threshold, 2),
        flagged=len(anomalies),
    )
    return anomalies
