"""Tests for rightsizing recommendations."""

from finops.models import ResourceUtilization
from finops.rightsizing import recommend, recommend_all, total_estimated_savings


def test_idle_resource_recommends_termination_with_savings():
    util = ResourceUtilization(
        resource_id="i-idle",
        resource_type="m5.large",
        avg_cpu_pct=1.0,
        max_cpu_pct=3.0,
        monthly_cost=120.0,
    )
    rec = recommend(util, cpu_target=40.0, idle_threshold=5.0)
    assert rec.action == "terminate"
    assert rec.estimated_monthly_cost == 0.0
    assert rec.estimated_monthly_savings == 120.0


def test_underutilized_resource_recommends_downsize():
    util = ResourceUtilization(
        resource_id="i-under",
        resource_type="m5.2xlarge",
        avg_cpu_pct=15.0,
        max_cpu_pct=35.0,
        monthly_cost=800.0,
    )
    rec = recommend(util, cpu_target=40.0)
    assert rec.action == "downsize"
    assert rec.recommended_type == "m5.xlarge"
    assert rec.estimated_monthly_savings == 400.0


def test_well_utilized_resource_is_kept():
    util = ResourceUtilization(
        resource_id="i-busy",
        resource_type="m5.large",
        avg_cpu_pct=65.0,
        max_cpu_pct=90.0,
        monthly_cost=120.0,
    )
    rec = recommend(util, cpu_target=40.0)
    assert rec.action == "keep"
    assert rec.estimated_monthly_savings == 0.0


def test_recommend_all_sorts_by_savings_and_totals():
    metrics = [
        ResourceUtilization(
            resource_id="i-busy",
            resource_type="m5.large",
            avg_cpu_pct=70.0,
            max_cpu_pct=95.0,
            monthly_cost=100.0,
        ),
        ResourceUtilization(
            resource_id="i-idle",
            resource_type="m5.large",
            avg_cpu_pct=1.0,
            max_cpu_pct=2.0,
            monthly_cost=200.0,
        ),
    ]
    recs = recommend_all(metrics, cpu_target=40.0)
    assert recs[0].resource_id == "i-idle"
    assert total_estimated_savings(recs) == 200.0
