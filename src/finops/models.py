"""Pydantic domain models shared across the FinOps platform."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, Field


class CostRecord(BaseModel):
    """A single normalized cost line item for one service on one day."""

    date: date = Field(..., description="Usage date the cost was incurred.")
    account_id: str = Field(..., description="Cloud account / payer identifier.")
    service: str = Field(..., description="Cloud service, e.g. 'AmazonEC2'.")
    region: str = Field(default="global", description="Region the cost was incurred in.")
    amount: float = Field(..., ge=0, description="Unblended cost amount.")
    currency: str = Field(default="USD", description="ISO currency code.")
    tags: dict[str, str] = Field(default_factory=dict, description="Cost allocation tags.")


class CostSummary(BaseModel):
    """Aggregated spend for a dimension value over a period."""

    dimension: str = Field(..., description="Grouping dimension, e.g. 'service'.")
    key: str = Field(..., description="Dimension value, e.g. 'AmazonEC2'.")
    total: float = Field(..., ge=0, description="Total spend for the key.")
    currency: str = Field(default="USD")
    record_count: int = Field(default=0, ge=0)


class ResourceUtilization(BaseModel):
    """Observed utilization metrics for a single cloud resource."""

    resource_id: str = Field(..., description="Provider resource id, e.g. instance id.")
    resource_type: str = Field(..., description="Instance/family type, e.g. 'm5.xlarge'.")
    region: str = Field(default="global")
    avg_cpu_pct: float = Field(..., ge=0, le=100, description="Average CPU utilization.")
    max_cpu_pct: float = Field(..., ge=0, le=100, description="Peak CPU utilization.")
    avg_memory_pct: float | None = Field(default=None, ge=0, le=100)
    monthly_cost: float = Field(..., ge=0, description="Current monthly cost of the resource.")


class RightsizingRecommendation(BaseModel):
    """A recommended action to reduce the cost of an over-provisioned resource."""

    resource_id: str
    action: str = Field(..., description="One of 'downsize', 'terminate', or 'keep'.")
    current_type: str
    recommended_type: str | None = Field(
        default=None, description="Target instance type when downsizing."
    )
    current_monthly_cost: float = Field(..., ge=0)
    estimated_monthly_cost: float = Field(..., ge=0)
    estimated_monthly_savings: float = Field(..., ge=0)
    reason: str = Field(..., description="Human-readable rationale for the recommendation.")


class Budget(BaseModel):
    """A spending budget for a scope (account, service, or tag) over a month."""

    name: str
    scope: str = Field(..., description="Dimension the budget applies to, e.g. 'service'.")
    scope_value: str = Field(..., description="Value within the scope, e.g. 'AmazonEC2'.")
    monthly_limit: float = Field(..., gt=0, description="Monthly budget ceiling.")
    currency: str = Field(default="USD")


class BudgetAlert(BaseModel):
    """Emitted when actual or forecast spend breaches a budget threshold."""

    budget_name: str
    scope: str
    scope_value: str
    monthly_limit: float
    actual_spend: float
    forecast_spend: float
    utilization_pct: float = Field(..., description="Actual spend as a percent of the limit.")
    forecast_pct: float = Field(..., description="Forecast spend as a percent of the limit.")
    severity: str = Field(
        ..., description="'warning' when over threshold, 'critical' when over 100%."
    )
    message: str
