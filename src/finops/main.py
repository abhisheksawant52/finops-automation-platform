"""FastAPI application exposing FinOps analytics, rightsizing, and budgets."""

from __future__ import annotations

from datetime import date

from fastapi import FastAPI
from fastapi.responses import PlainTextResponse

from . import __version__
from .config import get_settings
from .logging_config import configure_logging, get_logger
from .models import Budget, ResourceUtilization
from .service import FinOpsService

logger = get_logger(__name__)


_DEMO_ACCOUNT = "111122223333"


def _seed_demo_data(service: FinOpsService) -> None:
    """Populate the service with small demo datasets for a runnable scaffold."""
    from .models import CostRecord

    acct = _DEMO_ACCOUNT
    service.load_records(
        [
            CostRecord(date=date(2026, 6, 1), account_id=acct, service="AmazonEC2", amount=4200.0),
            CostRecord(date=date(2026, 6, 1), account_id=acct, service="AmazonS3", amount=310.0),
            CostRecord(date=date(2026, 6, 1), account_id=acct, service="AmazonRDS", amount=980.0),
            CostRecord(date=date(2026, 7, 1), account_id=acct, service="AmazonEC2", amount=5100.0),
            CostRecord(date=date(2026, 7, 1), account_id=acct, service="AmazonS3", amount=330.0),
            CostRecord(date=date(2026, 7, 1), account_id=acct, service="AmazonRDS", amount=1020.0),
        ]
    )
    service.add_budget(
        Budget(name="ec2-monthly", scope="service", scope_value="AmazonEC2", monthly_limit=5000.0)
    )


# Demo utilization metrics served by the rightsizing endpoint.
_DEMO_UTILIZATION = [
    ResourceUtilization(
        resource_id="i-0a1b2c3d",
        resource_type="m5.2xlarge",
        avg_cpu_pct=12.0,
        max_cpu_pct=28.0,
        monthly_cost=560.0,
    ),
    ResourceUtilization(
        resource_id="i-0e4f5a6b",
        resource_type="m5.large",
        avg_cpu_pct=1.5,
        max_cpu_pct=3.0,
        monthly_cost=70.0,
    ),
]


def create_app() -> FastAPI:
    """Build and configure the FastAPI application."""
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title="FinOps Automation Platform",
        version=__version__,
        description="Cloud cost ingestion, analytics, rightsizing, and budget alerting.",
    )
    service = FinOpsService(settings=settings)
    _seed_demo_data(service)
    app.state.service = service

    @app.get("/health", tags=["ops"])
    def health() -> dict[str, str]:
        """Liveness probe."""
        return {"status": "ok", "version": __version__}

    @app.get("/ready", tags=["ops"])
    def ready() -> dict[str, object]:
        """Readiness probe reporting whether cost data has been loaded."""
        svc: FinOpsService = app.state.service
        return {"status": "ready", "records_loaded": len(svc.records)}

    @app.get("/metrics", response_class=PlainTextResponse, tags=["ops"])
    def metrics() -> str:
        """Expose minimal Prometheus-format metrics."""
        svc: FinOpsService = app.state.service
        total_spend = sum(r.amount for r in svc.records)
        alerts = svc.budget_status(as_of=date(2026, 7, 15))
        lines = [
            "# HELP finops_cost_records_total Number of loaded cost records.",
            "# TYPE finops_cost_records_total gauge",
            f"finops_cost_records_total {len(svc.records)}",
            "# HELP finops_total_spend Total spend across loaded records.",
            "# TYPE finops_total_spend gauge",
            f"finops_total_spend {total_spend:.2f}",
            "# HELP finops_budget_alerts_active Active budget alerts.",
            "# TYPE finops_budget_alerts_active gauge",
            f"finops_budget_alerts_active {len(alerts)}",
        ]
        return "\n".join(lines) + "\n"

    @app.get("/costs/summary", tags=["costs"])
    def costs_summary(dimension: str = "service", limit: int = 10) -> dict[str, object]:
        """Return top spenders and month-over-month trend."""
        svc: FinOpsService = app.state.service
        return {
            "dimension": dimension,
            "top_spenders": [s.model_dump() for s in svc.cost_summary(dimension, limit)],
            "trend": svc.trend(),
        }

    @app.get("/recommendations/rightsizing", tags=["rightsizing"])
    def rightsizing_recommendations() -> dict[str, object]:
        """Return rightsizing recommendations for observed resources."""
        svc: FinOpsService = app.state.service
        recs = svc.rightsizing_recommendations(_DEMO_UTILIZATION)
        return {
            "recommendations": [r.model_dump() for r in recs],
            "estimated_monthly_savings": sum(r.estimated_monthly_savings for r in recs),
        }

    @app.get("/budgets/status", tags=["budgets"])
    def budgets_status() -> dict[str, object]:
        """Return active budget alerts as of the current date."""
        svc: FinOpsService = app.state.service
        alerts = svc.budget_status(as_of=date(2026, 7, 15))
        return {"alerts": [a.model_dump() for a in alerts]}

    return app


app = create_app()


def run() -> None:
    """Console-script entrypoint: serve the API with uvicorn."""
    import uvicorn

    settings = get_settings()
    logger.info("starting_finops_api", env=settings.env, region=settings.aws_region)
    uvicorn.run(
        "finops.main:app",
        host="0.0.0.0",  # noqa: S104 - container listens on all interfaces
        port=8000,
        log_level=settings.log_level.lower(),
    )


if __name__ == "__main__":
    run()
