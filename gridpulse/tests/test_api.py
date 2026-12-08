from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from gridpulse.api import app
from gridpulse.db import Base, get_db


@pytest.fixture()
def client(monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(bind=engine)

    def override_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db
    monkeypatch.setenv("API_KEY", "test-secret")
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def payload(**overrides):
    item = {
        "node_id": "worker-test",
        "hostname": "worker-test.local",
        "site": "test-lab",
        "cpu_percent": 38,
        "memory_percent": 50,
        "disk_percent": 45,
        "network_rx_mbps": 3.5,
        "network_tx_mbps": 1.2,
        "load_1m": 1.1,
    }
    item.update(overrides)
    return item


def test_health_dashboard_and_prometheus_endpoints(client: TestClient):
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/").status_code == 200
    assert client.get("/metrics").status_code == 200


def test_ingest_requires_api_key(client: TestClient):
    response = client.post("/api/v1/telemetry", json=payload())
    assert response.status_code == 401


def test_ingest_registers_node_and_updates_summary(client: TestClient):
    response = client.post("/api/v1/telemetry", json=payload(), headers={"X-API-Key": "test-secret"})
    assert response.status_code == 200
    assert response.json()["accepted"] is True
    nodes = client.get("/api/v1/nodes").json()
    assert len(nodes) == 1
    assert nodes[0]["node_id"] == "worker-test"
    summary = client.get("/api/v1/summary").json()
    assert summary["nodes_total"] == 1


def test_high_resource_pressure_creates_resolvable_alert(client: TestClient):
    response = client.post(
        "/api/v1/telemetry",
        json=payload(cpu_percent=97, memory_percent=96),
        headers={"X-API-Key": "test-secret"},
    )
    assert response.status_code == 200
    assert response.json()["risk_score"] >= 85
    alerts = client.get("/api/v1/alerts").json()
    assert len(alerts) == 1
    resolved = client.post(f"/api/v1/alerts/{alerts[0]['id']}/resolve", headers={"X-API-Key": "test-secret"})
    assert resolved.status_code == 200
    assert resolved.json()["resolved"] is True
