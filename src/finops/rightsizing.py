"""Rightsizing recommendations from observed resource utilization."""

from __future__ import annotations

from collections.abc import Iterable

from .logging_config import get_logger
from .models import ResourceUtilization, RightsizingRecommendation

logger = get_logger(__name__)

# Ordered downsizing ladder for common AWS general-purpose instance families.
# Each step halves capacity (and, roughly, cost) relative to the prior size.
_DOWNSIZE_LADDER: dict[str, str] = {
    "2xlarge": "xlarge",
    "xlarge": "large",
    "large": "medium",
    "medium": "small",
    "small": "micro",
}

# Fraction of an idle resource's cost assumed to remain after termination.
_TERMINATE_RESIDUAL = 0.0
# Assumed cost multiplier when moving one step down the ladder.
_DOWNSIZE_COST_FACTOR = 0.5


def _next_size_down(instance_type: str) -> str | None:
    """Return the next-smaller instance type, or ``None`` if already smallest."""
    if "." not in instance_type:
        return None
    family, size = instance_type.rsplit(".", 1)
    smaller = _DOWNSIZE_LADDER.get(size)
    return f"{family}.{smaller}" if smaller else None


def recommend(
    utilization: ResourceUtilization,
    cpu_target: float = 40.0,
    idle_threshold: float = 5.0,
) -> RightsizingRecommendation:
    """Produce a recommendation for a single resource.

    Rules:
        * Peak CPU below *idle_threshold* -> recommend termination.
        * Average CPU below *cpu_target* with headroom -> recommend downsizing
          one step, if a smaller type exists.
        * Otherwise -> keep as-is.

    Args:
        utilization: Observed metrics for the resource.
        cpu_target: Target average CPU utilization; below this the resource is
            considered over-provisioned.
        idle_threshold: Peak CPU below which the resource is treated as idle.

    Returns:
        A :class:`RightsizingRecommendation` with estimated savings.
    """
    cost = utilization.monthly_cost

    if utilization.max_cpu_pct < idle_threshold:
        estimated = round(cost * _TERMINATE_RESIDUAL, 2)
        return RightsizingRecommendation(
            resource_id=utilization.resource_id,
            action="terminate",
            current_type=utilization.resource_type,
            recommended_type=None,
            current_monthly_cost=cost,
            estimated_monthly_cost=estimated,
            estimated_monthly_savings=round(cost - estimated, 2),
            reason=(
                f"Peak CPU {utilization.max_cpu_pct:.1f}% is below the idle "
                f"threshold of {idle_threshold:.1f}%; resource appears unused."
            ),
        )

    smaller = _next_size_down(utilization.resource_type)
    if utilization.avg_cpu_pct < cpu_target and smaller is not None:
        estimated = round(cost * _DOWNSIZE_COST_FACTOR, 2)
        return RightsizingRecommendation(
            resource_id=utilization.resource_id,
            action="downsize",
            current_type=utilization.resource_type,
            recommended_type=smaller,
            current_monthly_cost=cost,
            estimated_monthly_cost=estimated,
            estimated_monthly_savings=round(cost - estimated, 2),
            reason=(
                f"Average CPU {utilization.avg_cpu_pct:.1f}% is below target "
                f"{cpu_target:.1f}%; downsize {utilization.resource_type} -> {smaller}."
            ),
        )

    return RightsizingRecommendation(
        resource_id=utilization.resource_id,
        action="keep",
        current_type=utilization.resource_type,
        recommended_type=utilization.resource_type,
        current_monthly_cost=cost,
        estimated_monthly_cost=cost,
        estimated_monthly_savings=0.0,
        reason=(
            f"Average CPU {utilization.avg_cpu_pct:.1f}% is within target; "
            "resource is appropriately sized."
        ),
    )


def recommend_all(
    metrics: Iterable[ResourceUtilization],
    cpu_target: float = 40.0,
    idle_threshold: float = 5.0,
) -> list[RightsizingRecommendation]:
    """Generate recommendations for many resources, actionable ones first.

    The result is sorted by estimated monthly savings (descending) so the
    highest-impact actions surface at the top.
    """
    recommendations = [recommend(m, cpu_target, idle_threshold) for m in metrics]
    recommendations.sort(key=lambda r: r.estimated_monthly_savings, reverse=True)
    total = round(sum(r.estimated_monthly_savings for r in recommendations), 2)
    logger.info("recommend_all", resources=len(recommendations), potential_savings=total)
    return recommendations


def total_estimated_savings(recommendations: Iterable[RightsizingRecommendation]) -> float:
    """Sum the estimated monthly savings across *recommendations*."""
    return round(sum(r.estimated_monthly_savings for r in recommendations), 2)
