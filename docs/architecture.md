# Architecture

The FinOps Automation Platform turns raw cloud billing data into actionable
cost intelligence: normalized cost records, spend analytics, rightsizing
recommendations, and budget alerts, all served over a small HTTP API.

## System overview

```mermaid
flowchart LR
    subgraph Sources
        CE[AWS Cost Explorer]
        CUR[CUR / CSV exports]
    end

    CE --> ING[Ingestion\nCostIngestor]
    CUR --> ING
    ING --> REC[(Normalized\nCostRecords)]

    REC --> AN[Analytics]
    REC --> BU[Budgets]
    UTIL[Resource utilization] --> RS[Rightsizing]

    AN --> SVC[FinOpsService orchestrator]
    RS --> SVC
    BU --> SVC

    SVC --> API[FastAPI\n/costs, /recommendations, /budgets]
    BU --> ALERT[Budget alerts]

    CRON[Daily CronJob] -.-> ING
```

## Components

- **Ingestion (`finops.ingestion`)** — `CostIngestor` wraps a boto3 Cost
  Explorer client and normalizes `GetCostAndUsage` responses into
  `CostRecord` objects. A pandas-based loader ingests CUR/CSV exports with
  tolerant column mapping. No live AWS calls are made unless a real client is
  configured.
- **Analytics (`finops.analytics`)** — aggregation by service, account,
  region, or tag; month-over-month trend; top spenders; and a mean-based
  anomaly heuristic for cost spikes.
- **Rightsizing (`finops.rightsizing`)** — converts `ResourceUtilization`
  metrics into downsizing / termination recommendations with estimated
  monthly savings, ranked by impact.
- **Budgets (`finops.budgets`)** — evaluates spend against `Budget`
  definitions, linearly forecasts end-of-month spend, and emits `BudgetAlert`
  objects with `warning` / `critical` severity.
- **Service (`finops.service`)** — `FinOpsService` orchestrates the modules
  behind a single facade and owns the (in-memory, swappable) record and budget
  stores.
- **API (`finops.main`)** — FastAPI app exposing operational probes
  (`/health`, `/ready`, `/metrics`) and domain endpoints (`/costs/summary`,
  `/recommendations/rightsizing`, `/budgets/status`).
- **Batch ingestion (`finops.ingestion_job`)** — a run-to-completion
  entrypoint scheduled by the Kubernetes CronJob to pull the prior day's costs.

## Data flow

1. A daily CronJob (or an operator, on demand) triggers ingestion.
2. Cost data is normalized into `CostRecord` objects and persisted.
3. Analytics, budgets, and rightsizing read those records (plus utilization
   metrics) to derive summaries, alerts, and recommendations.
4. The API serves the derived views; budget breaches surface as alerts.

## Persistence

The scaffold uses in-memory stores so it runs without external dependencies.
For production, point `FINOPS_COST_DB_URL` at a database and back the stores
with the SQLAlchemy engine; the model and service boundaries are designed so
this swap does not affect the analytics, rightsizing, or budget logic.

## Deployment

The service ships as a multi-stage, non-root container image. Raw Kubernetes
manifests live in [`deploy/k8s/`](../deploy/k8s) and a parameterized Helm chart
in [`deploy/helm/finops`](../deploy/helm/finops). Both deploy the API plus the
daily ingestion CronJob.
