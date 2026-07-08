# Changelog

All notable changes to this project are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and this project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-07-08

### Added

- Cost ingestion (`CostIngestor`) from AWS Cost Explorer (boto3 client wrapper)
  and CUR/CSV files via pandas, normalized into typed `CostRecord` objects.
- Cost analytics: aggregation by service/account/region/tag, month-over-month
  trend, top spenders, and spike-based anomaly detection.
- Rightsizing recommendations with estimated monthly savings for idle and
  over-provisioned resources.
- Budget definitions with end-of-month forecasting and threshold-based
  `BudgetAlert`s.
- `FinOpsService` orchestrator and a FastAPI service exposing `/health`,
  `/ready`, `/metrics`, `/costs/summary`, `/recommendations/rightsizing`, and
  `/budgets/status`.
- Daily cost-ingestion CronJob entrypoint (`finops.ingestion_job`).
- Multi-stage, non-root Dockerfile; Kubernetes manifests and a Helm chart.
- Documentation, CI pipeline, pre-commit hooks, and open-source project files.
