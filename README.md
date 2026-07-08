# FinOps Automation Platform

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![CI](https://github.com/abhisheksawant52/finops-automation-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/abhisheksawant52/finops-automation-platform/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12-blue.svg)](https://www.python.org/)
[![Code style: black](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/psf/black)

A FinOps platform that turns raw cloud billing data into actionable cost
intelligence — **ingestion**, **cost analytics**, **rightsizing
recommendations**, and **budget alerts** — served over a small FastAPI service.

## Overview

Cloud spend grows quietly: idle instances, over-provisioned databases, and
untagged resources rarely trip an alarm until the invoice arrives. This project
provides the building blocks to catch that early — pull cost & usage data from
AWS Cost Explorer (or CUR/CSV exports), aggregate and trend it, surface the
biggest spenders and anomalies, recommend rightsizing actions with estimated
savings, and raise budget alerts before a limit is blown.

It is aimed at FinOps practitioners and platform engineers who want a typed,
testable service they can extend, rather than a black-box dashboard.

## Architecture

```mermaid
flowchart LR
    subgraph Sources
        CE[AWS Cost Explorer]
        CUR[CUR / CSV exports]
    end

    CE --> ING[Ingestion]
    CUR --> ING
    ING --> REC[(Normalized CostRecords)]

    REC --> AN[Analytics]
    REC --> BU[Budgets]
    UTIL[Resource utilization] --> RS[Rightsizing]

    AN --> SVC[FinOpsService]
    RS --> SVC
    BU --> SVC

    SVC --> API[FastAPI]
    BU --> ALERT[Budget alerts]

    CRON[Daily CronJob] -.-> ING
```

Components:

- **Ingestion** — `CostIngestor` normalizes Cost Explorer responses and CUR/CSV
  files into typed `CostRecord` objects.
- **Analytics** — aggregation by service/account/region/tag, month-over-month
  trend, top spenders, and a spike-based anomaly flag.
- **Rightsizing** — turns utilization metrics into downsize/terminate
  recommendations with estimated monthly savings.
- **Budgets** — evaluates spend vs. budget, forecasts end-of-month spend, and
  emits `BudgetAlert`s over a configurable threshold.
- **Service & API** — `FinOpsService` orchestrates the modules; FastAPI exposes
  operational probes and domain endpoints.

See [`docs/architecture.md`](docs/architecture.md) for the full design.

## Features

- Cost ingestion from AWS Cost Explorer (boto3 client wrapper) and CUR/CSV files.
- Cost analytics: aggregation, month-over-month trend, top spenders, anomalies.
- Rightsizing recommendations with estimated savings, ranked by impact.
- Budget definitions with end-of-month forecasting and threshold alerts.
- FastAPI service with `/health`, `/ready`, and Prometheus `/metrics`.
- Container image (multi-stage, non-root) plus Kubernetes and Helm deployments.
- Daily cost-ingestion CronJob for hands-off data collection.

## Tech Stack

Python 3.11+ · FastAPI · Pydantic · pandas · boto3 · SQLAlchemy · structlog ·
pytest · ruff · black · Docker · Kubernetes · Helm

## Getting Started

### Prerequisites

- Python 3.11 or newer
- `make` (optional, for convenience targets)

### Install

```bash
python -m venv .venv && source .venv/bin/activate
make install            # pip install -e ".[dev]"
cp .env.example .env    # then edit as needed
```

### Run

```bash
make run                # uvicorn via the `finops` entrypoint on :8000
# or directly:
finops
```

### Try it

```bash
# Top spenders and month-over-month trend
curl http://localhost:8000/costs/summary

# Rightsizing recommendations with estimated savings
curl http://localhost:8000/recommendations/rightsizing

# Active budget alerts
curl http://localhost:8000/budgets/status
```

## Project Structure

```
.
├── src/finops/
│   ├── config.py            # pydantic-settings (FINOPS_ env vars)
│   ├── logging_config.py    # structlog JSON logging
│   ├── models.py            # pydantic domain models
│   ├── ingestion.py         # Cost Explorer + CUR/CSV ingestion
│   ├── ingestion_job.py     # daily CronJob entrypoint
│   ├── analytics.py         # aggregation, trend, anomalies
│   ├── rightsizing.py       # rightsizing recommendations
│   ├── budgets.py           # budget evaluation + forecasting
│   ├── service.py           # FinOpsService orchestrator
│   └── main.py              # FastAPI app + `run()` entrypoint
├── tests/                   # pytest suite
├── deploy/
│   ├── k8s/                 # namespace, deployment, service, cronjob
│   └── helm/finops/         # parameterized Helm chart
├── docs/architecture.md     # architecture and data flow
├── Dockerfile               # multi-stage, non-root image
└── .github/workflows/ci.yml # lint, test, docker build
```

## Configuration

All settings use the `FINOPS_` prefix and can be supplied via environment
variables or a `.env` file (see [`.env.example`](.env.example)).

| Variable                            | Default               | Description                                        |
| ----------------------------------- | --------------------- | -------------------------------------------------- |
| `FINOPS_ENV`                        | `local`               | Deployment environment name.                       |
| `FINOPS_LOG_LEVEL`                  | `INFO`                | Logging verbosity.                                 |
| `FINOPS_AWS_REGION`                 | `us-east-1`           | AWS region for the Cost Explorer client.           |
| `FINOPS_COST_DB_URL`                | `sqlite:///finops.db` | SQLAlchemy database URL for cost storage.          |
| `FINOPS_CURRENCY`                   | `USD`                 | Default reporting currency.                        |
| `FINOPS_BUDGET_ALERT_THRESHOLD_PCT` | `90`                  | Budget utilization percent that triggers an alert. |
| `FINOPS_RIGHTSIZING_CPU_TARGET`     | `40`                  | Target average CPU percent for rightsizing.        |

## Deployment

Build and push the container image:

```bash
make build   # docker build -t ghcr.io/abhisheksawant52/finops-automation-platform:latest .
```

Deploy with raw manifests:

```bash
kubectl apply -f deploy/k8s/
```

Or with Helm:

```bash
helm install finops deploy/helm/finops
```

Both deploy the API (port 8000) and a daily cost-ingestion CronJob
(`finops.ingestion_job`) that pulls the previous day's Cost Explorer data.

## Contributing

Contributions are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md) and our
[Code of Conduct](CODE_OF_CONDUCT.md).

## Security

Please report vulnerabilities as described in [SECURITY.md](SECURITY.md).

## License

Released under the [MIT License](LICENSE).
