"""Tests for budget evaluation and end-of-month forecasting."""

from datetime import date

from finops.budgets import evaluate_budget, evaluate_budgets, forecast_month_end
from finops.models import Budget, CostRecord


def _ec2_records(amount: float) -> list[CostRecord]:
    return [
        CostRecord(date=date(2026, 7, 1), account_id="a1", service="AmazonEC2", amount=amount),
        CostRecord(date=date(2026, 7, 1), account_id="a1", service="AmazonS3", amount=10.0),
    ]


def test_forecast_month_end_extrapolates_run_rate():
    # Spend 500 over the first 10 days of a 31-day month -> ~1550 forecast.
    assert forecast_month_end(500.0, date(2026, 7, 10)) == 1550.0


def test_over_threshold_actual_spend_emits_alert():
    budget = Budget(name="ec2", scope="service", scope_value="AmazonEC2", monthly_limit=1000.0)
    # 950 of 1000 on the last day of the month -> 95% actual, over threshold.
    alert = evaluate_budget(
        budget, _ec2_records(950.0), as_of=date(2026, 7, 31), threshold_pct=90.0
    )
    assert alert is not None
    assert alert.severity == "warning"
    assert alert.utilization_pct == 95.0


def test_over_limit_is_critical():
    budget = Budget(name="ec2", scope="service", scope_value="AmazonEC2", monthly_limit=1000.0)
    alert = evaluate_budget(
        budget, _ec2_records(1200.0), as_of=date(2026, 7, 31), threshold_pct=90.0
    )
    assert alert is not None
    assert alert.severity == "critical"


def test_under_threshold_returns_no_alert():
    budget = Budget(name="ec2", scope="service", scope_value="AmazonEC2", monthly_limit=100000.0)
    alert = evaluate_budget(
        budget, _ec2_records(500.0), as_of=date(2026, 7, 31), threshold_pct=90.0
    )
    assert alert is None


def test_evaluate_budgets_collects_only_breached():
    budgets = [
        Budget(name="ec2", scope="service", scope_value="AmazonEC2", monthly_limit=1000.0),
        Budget(name="s3", scope="service", scope_value="AmazonS3", monthly_limit=100000.0),
    ]
    alerts = evaluate_budgets(budgets, _ec2_records(950.0), as_of=date(2026, 7, 31))
    assert [a.budget_name for a in alerts] == ["ec2"]
