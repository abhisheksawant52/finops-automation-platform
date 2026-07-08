"""Smoke tests for the FastAPI operational and domain endpoints."""

from fastapi.testclient import TestClient

from finops.main import app

client = TestClient(app)


def test_health_ok():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_ready_reports_loaded_records():
    response = client.get("/ready")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ready"
    assert body["records_loaded"] > 0


def test_metrics_exposes_prometheus_text():
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "finops_cost_records_total" in response.text


def test_costs_summary_returns_top_spenders():
    response = client.get("/costs/summary")
    assert response.status_code == 200
    body = response.json()
    assert body["top_spenders"][0]["key"] == "AmazonEC2"


def test_rightsizing_endpoint_returns_recommendations():
    response = client.get("/recommendations/rightsizing")
    assert response.status_code == 200
    assert response.json()["estimated_monthly_savings"] > 0


def test_budgets_status_endpoint():
    response = client.get("/budgets/status")
    assert response.status_code == 200
    assert "alerts" in response.json()
