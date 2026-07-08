"""Tests for cost analytics: aggregation, top spenders, trend, anomalies."""

from datetime import date

from finops.analytics import (
    aggregate,
    detect_anomalies,
    month_over_month,
    top_spenders,
    trend_pct,
)
from finops.models import CostRecord


def _records() -> list[CostRecord]:
    return [
        CostRecord(date=date(2026, 6, 1), account_id="a1", service="AmazonEC2", amount=100.0),
        CostRecord(date=date(2026, 6, 2), account_id="a1", service="AmazonEC2", amount=50.0),
        CostRecord(date=date(2026, 6, 1), account_id="a1", service="AmazonS3", amount=20.0),
        CostRecord(date=date(2026, 7, 1), account_id="a1", service="AmazonEC2", amount=180.0),
    ]


def test_aggregate_sums_and_sorts_by_dimension():
    summaries = aggregate(_records(), dimension="service")
    assert summaries[0].key == "AmazonEC2"
    assert summaries[0].total == 330.0
    assert summaries[0].record_count == 3
    assert summaries[1].key == "AmazonS3"
    assert summaries[1].total == 20.0


def test_top_spenders_respects_limit_and_order():
    top = top_spenders(_records(), dimension="service", limit=1)
    assert len(top) == 1
    assert top[0].key == "AmazonEC2"


def test_aggregate_by_tag_dimension():
    records = [
        CostRecord(
            date=date(2026, 6, 1),
            account_id="a1",
            service="EC2",
            amount=10.0,
            tags={"team": "data"},
        ),
        CostRecord(
            date=date(2026, 6, 1),
            account_id="a1",
            service="S3",
            amount=5.0,
            tags={"team": "web"},
        ),
        CostRecord(date=date(2026, 6, 1), account_id="a1", service="S3", amount=7.0),
    ]
    summaries = {s.key: s.total for s in aggregate(records, dimension="tag:team")}
    assert summaries["data"] == 10.0
    assert summaries["web"] == 5.0
    assert summaries["untagged"] == 7.0


def test_month_over_month_and_trend():
    monthly = month_over_month(_records())
    assert monthly == {"2026-06": 170.0, "2026-07": 180.0}
    # (180 - 170) / 170 * 100 = 5.88
    assert trend_pct(_records()) == 5.88


def test_detect_anomalies_flags_spike():
    records = [
        CostRecord(date=date(2026, 7, 1), account_id="a1", service="AmazonEC2", amount=1000.0),
        CostRecord(date=date(2026, 7, 1), account_id="a1", service="AmazonS3", amount=10.0),
        CostRecord(date=date(2026, 7, 1), account_id="a1", service="AmazonRDS", amount=15.0),
    ]
    anomalies = detect_anomalies(records, dimension="service", spike_factor=2.0)
    assert [a.key for a in anomalies] == ["AmazonEC2"]
