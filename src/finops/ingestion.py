"""Cost & usage ingestion from AWS Cost Explorer and CUR/CSV files.

The :class:`CostIngestor` wraps a boto3 Cost Explorer client and normalizes the
``GetCostAndUsage`` response into :class:`~finops.models.CostRecord` objects. A
pandas-based loader is provided for offline Cost and Usage Report (CUR) or
exported CSV files. No live AWS calls are made unless a real client is supplied.
"""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Any

import boto3
import pandas as pd

from .logging_config import get_logger
from .models import CostRecord

logger = get_logger(__name__)

# Column aliases accepted by the CSV/CUR loader, mapped to CostRecord fields.
_CSV_COLUMN_ALIASES: dict[str, tuple[str, ...]] = {
    "date": ("date", "usage_date", "lineItem/UsageStartDate"),
    "account_id": ("account_id", "linked_account", "lineItem/UsageAccountId"),
    "service": ("service", "product_name", "lineItem/ProductCode"),
    "region": ("region", "lineItem/AvailabilityZone", "product/region"),
    "amount": ("amount", "cost", "unblended_cost", "lineItem/UnblendedCost"),
    "currency": ("currency", "lineItem/CurrencyCode"),
}


class CostIngestor:
    """Pull and normalize cloud cost data into :class:`CostRecord` objects."""

    def __init__(
        self,
        region: str = "us-east-1",
        currency: str = "USD",
        client: Any | None = None,
    ) -> None:
        """Initialize the ingestor.

        Args:
            region: AWS region used when constructing a Cost Explorer client.
            currency: Default currency applied to records missing a code.
            client: Optional pre-built boto3 ``ce`` client (useful for testing
                with mocks); a real client is created lazily otherwise.
        """
        self.region = region
        self.currency = currency
        self._client = client

    @property
    def client(self) -> Any:
        """Return the Cost Explorer client, creating it on first access."""
        if self._client is None:
            self._client = boto3.client("ce", region_name=self.region)
        return self._client

    def fetch_cost_and_usage(
        self,
        start: date,
        end: date,
        granularity: str = "DAILY",
        group_by: str = "SERVICE",
    ) -> list[CostRecord]:
        """Fetch cost & usage from Cost Explorer and normalize the response.

        Args:
            start: Inclusive start date of the query window.
            end: Exclusive end date of the query window.
            granularity: ``DAILY`` or ``MONTHLY``.
            group_by: Cost Explorer dimension to group by, e.g. ``SERVICE``.

        Returns:
            A list of normalized :class:`CostRecord` objects.
        """
        logger.info(
            "fetch_cost_and_usage",
            start=start.isoformat(),
            end=end.isoformat(),
            granularity=granularity,
            group_by=group_by,
        )
        response = self.client.get_cost_and_usage(
            TimePeriod={"Start": start.isoformat(), "End": end.isoformat()},
            Granularity=granularity,
            Metrics=["UnblendedCost"],
            GroupBy=[{"Type": "DIMENSION", "Key": group_by}],
        )
        return self._normalize_ce_response(response)

    def _normalize_ce_response(self, response: dict[str, Any]) -> list[CostRecord]:
        """Convert a raw ``GetCostAndUsage`` payload into cost records."""
        records: list[CostRecord] = []
        for period in response.get("ResultsByTime", []):
            usage_date = date.fromisoformat(period["TimePeriod"]["Start"])
            for group in period.get("Groups", []):
                service = group["Keys"][0] if group.get("Keys") else "Unknown"
                metric = group["Metrics"]["UnblendedCost"]
                records.append(
                    CostRecord(
                        date=usage_date,
                        account_id=response.get("_account_id", "unknown"),
                        service=service,
                        amount=float(metric["Amount"]),
                        currency=metric.get("Unit", self.currency),
                    )
                )
        logger.info("normalized_ce_records", count=len(records))
        return records

    def load_csv(self, path: str | Path) -> list[CostRecord]:
        """Load and normalize a CUR/CSV export into cost records via pandas.

        The loader is column-name tolerant: it maps a range of common CUR and
        exported-CSV headers onto the :class:`CostRecord` schema.

        Args:
            path: Path to a CSV file.

        Returns:
            A list of normalized :class:`CostRecord` objects.
        """
        frame = pd.read_csv(path)
        resolved = self._resolve_columns(frame)
        records: list[CostRecord] = []
        for row in resolved.to_dict(orient="records"):
            records.append(
                CostRecord(
                    date=_coerce_date(row["date"]),
                    account_id=str(row["account_id"]),
                    service=str(row["service"]),
                    region=str(row.get("region") or "global"),
                    amount=float(row["amount"]),
                    currency=str(row.get("currency") or self.currency),
                )
            )
        logger.info("loaded_csv_records", path=str(path), count=len(records))
        return records

    def _resolve_columns(self, frame: pd.DataFrame) -> pd.DataFrame:
        """Rename recognized source columns to canonical CostRecord field names."""
        rename: dict[str, str] = {}
        for field, aliases in _CSV_COLUMN_ALIASES.items():
            for alias in aliases:
                if alias in frame.columns:
                    rename[alias] = field
                    break
        resolved = frame.rename(columns=rename)
        missing = {"date", "account_id", "service", "amount"} - set(resolved.columns)
        if missing:
            raise ValueError(f"CSV is missing required columns: {sorted(missing)}")
        return resolved


def _coerce_date(value: Any) -> date:
    """Best-effort conversion of a CSV cell into a :class:`date`."""
    if isinstance(value, date):
        return value
    text = str(value).strip()
    # Handle ISO timestamps such as '2026-07-01T00:00:00Z'.
    text = text.replace("Z", "").split("T")[0]
    return datetime.fromisoformat(text).date()
