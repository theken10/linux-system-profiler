"""GridPulse REST API, persistence, anomaly scoring and Prometheus endpoint."""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, Query, status
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import desc
from sqlalchemy.orm import Session

from .anomaly import analyse
from .config import API_KEY, DEFAULT_SITE
from .db import Base, engine, get_db
from .models import Alert, Node, Telemetry
from .schemas import AlertOut, IngestOut, NodeOut, SummaryOut, TelemetryIn

Base.metadata.create_all(bind=engine)
app = FastAPI(
    title="GridPulse Observability API",
    version="1.0.0",
    description="Distributed infrastructure telemetry, explainable anomaly detection and alerting.",
)
app.mount("/dashboard", StaticFiles(directory=Path(__file__).resolve().parents[2] / "dashboard"), name="dashboard")


def require_api_key(x_api_key: Annotated[str | None, Header()] = None) -> None:
    configured = os.getenv("API_KEY", API_KEY)
    if configured and x_api_key != configured:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid API key")


DB = Annotated[Session, Depends(get_db)]


def _latest_for_node(db: Session, node_id: str) -> Telemetry | None:
    return db.query(Telemetry).filter(Telemetry.node_id == node_id).order_by(desc(Telemetry.recorded_at)).first()


def _node_status(node: Node, latest: Telemetry | None) -> str:
    last_seen = node.last_seen
    # SQLite may return naive datetimes even when the column is timezone-aware.
    if last_seen.tzinfo is None:
        last_seen = last_seen.replace(tzinfo=timezone.utc)
    if latest is None or last_seen < datetime.now(timezone.utc) - timedelta(seconds=45):
        return "offline"
    if latest.risk_score >= 65 or latest.cpu_percent >= 90 or latest.memory_percent >= 92:
        return "degraded"
    return "online"


@app.get("/", include_in_schema=False)
def dashboard_home() -> FileResponse:
    return FileResponse(Path(__file__).resolve().parents[2] / "dashboard" / "index.html")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "gridpulse-api", "version": "1.0.0"}


@app.post("/api/v1/telemetry", response_model=IngestOut, dependencies=[Depends(require_api_key)])
def ingest(payload: TelemetryIn, db: DB) -> IngestOut:
    node = db.get(Node, payload.node_id)
    now = datetime.now(timezone.utc)
    if node is None:
        node = Node(node_id=payload.node_id, hostname=payload.hostname, site=payload.site or DEFAULT_SITE)
        db.add(node)
    node.hostname = payload.hostname
    node.site = payload.site or DEFAULT_SITE
    node.last_seen = now

    history = (
        db.query(Telemetry)
        .filter(Telemetry.node_id == payload.node_id)
        .order_by(desc(Telemetry.recorded_at))
        .limit(300)
        .all()
    )
    result = analyse(payload.model_dump(), history)
    sample = Telemetry(
        node_id=payload.node_id,
        recorded_at=payload.recorded_at,
        cpu_percent=payload.cpu_percent,
        memory_percent=payload.memory_percent,
        disk_percent=payload.disk_percent,
        network_rx_mbps=payload.network_rx_mbps,
        network_tx_mbps=payload.network_tx_mbps,
        load_1m=payload.load_1m,
        anomaly_score=result.anomaly_score,
        risk_score=result.risk_score,
        is_anomaly=result.is_anomaly,
    )
    db.add(sample)

    if result.risk_score >= 65:
        recent_open = (
            db.query(Alert)
            .filter(
                Alert.node_id == payload.node_id,
                Alert.resolved.is_(False),
                Alert.created_at >= now - timedelta(minutes=5),
            )
            .first()
        )
        if recent_open is None:
            severity = "critical" if result.risk_score >= 85 else "warning"
            db.add(
                Alert(
                    node_id=payload.node_id,
                    severity=severity,
                    title=f"{severity.title()} resource risk on {payload.node_id}",
                    description="; ".join(result.reasons) or "Anomalous infrastructure telemetry",
                    risk_score=result.risk_score,
                )
            )
    db.commit()
    return IngestOut(
        accepted=True,
        node_id=payload.node_id,
        anomaly_score=result.anomaly_score,
        risk_score=result.risk_score,
        is_anomaly=result.is_anomaly,
        reasons=result.reasons,
    )


@app.get("/api/v1/nodes", response_model=list[NodeOut])
def list_nodes(db: DB, site: str | None = None) -> list[NodeOut]:
    query = db.query(Node)
    if site:
        query = query.filter(Node.site == site)
    nodes = query.order_by(Node.site, Node.node_id).all()
    output = []
    for node in nodes:
        latest = _latest_for_node(db, node.node_id)
        output.append(
            NodeOut(
                node_id=node.node_id,
                hostname=node.hostname,
                site=node.site,
                last_seen=node.last_seen,
                status=_node_status(node, latest),
                cpu_percent=latest.cpu_percent if latest else None,
                memory_percent=latest.memory_percent if latest else None,
                disk_percent=latest.disk_percent if latest else None,
                risk_score=latest.risk_score if latest else 0,
                is_anomaly=latest.is_anomaly if latest else False,
            )
        )
    return output


@app.get("/api/v1/summary", response_model=SummaryOut)
def summary(db: DB) -> SummaryOut:
    nodes = db.query(Node).all()
    latest_samples = [_latest_for_node(db, node.node_id) for node in nodes]
    valid = [sample for sample in latest_samples if sample is not None]
    statuses = [_node_status(node, _latest_for_node(db, node.node_id)) for node in nodes]
    return SummaryOut(
        nodes_total=len(nodes),
        nodes_online=statuses.count("online"),
        nodes_degraded=statuses.count("degraded"),
        active_alerts=db.query(Alert).filter(Alert.resolved.is_(False)).count(),
        average_cpu_percent=round(sum(x.cpu_percent for x in valid) / len(valid), 2) if valid else 0.0,
        average_memory_percent=round(sum(x.memory_percent for x in valid) / len(valid), 2) if valid else 0.0,
    )


@app.get("/api/v1/alerts", response_model=list[AlertOut])
def list_alerts(db: DB, active_only: bool = True, limit: int = Query(default=100, ge=1, le=500)) -> list[Alert]:
    query = db.query(Alert)
    if active_only:
        query = query.filter(Alert.resolved.is_(False))
    return query.order_by(desc(Alert.created_at)).limit(limit).all()


@app.post("/api/v1/alerts/{alert_id}/resolve", response_model=AlertOut, dependencies=[Depends(require_api_key)])
def resolve_alert(alert_id: int, db: DB) -> Alert:
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert not found")
    alert.resolved = True
    db.commit()
    db.refresh(alert)
    return alert


@app.get("/api/v1/nodes/{node_id}/history")
def node_history(
    node_id: str,
    db: DB,
    limit: int = Query(default=60, ge=1, le=500),
) -> list[dict[str, object]]:
    rows = (
        db.query(Telemetry)
        .filter(Telemetry.node_id == node_id)
        .order_by(desc(Telemetry.recorded_at))
        .limit(limit)
        .all()
    )
    return [
        {
            "recorded_at": row.recorded_at.isoformat(),
            "cpu_percent": row.cpu_percent,
            "memory_percent": row.memory_percent,
            "disk_percent": row.disk_percent,
            "risk_score": row.risk_score,
            "is_anomaly": row.is_anomaly,
        }
        for row in reversed(rows)
    ]


@app.get("/metrics", response_class=PlainTextResponse)
def prometheus_metrics(db: DB) -> str:
    nodes = db.query(Node).all()
    lines = [
        "# HELP gridpulse_nodes_total Number of registered monitoring nodes.",
        "# TYPE gridpulse_nodes_total gauge",
        f"gridpulse_nodes_total {len(nodes)}",
        "# HELP gridpulse_active_alerts Number of unresolved alerts.",
        "# TYPE gridpulse_active_alerts gauge",
        f"gridpulse_active_alerts {db.query(Alert).filter(Alert.resolved.is_(False)).count()}",
        "# HELP gridpulse_node_cpu_percent Latest CPU utilization per node.",
        "# TYPE gridpulse_node_cpu_percent gauge",
    ]
    for node in nodes:
        latest = _latest_for_node(db, node.node_id)
        if latest:
            safe_id = node.node_id.replace('\\', '\\\\').replace('"', '\\"').replace("\n", "\\n")
            safe_site = node.site.replace('\\', '\\\\').replace('"', '\\"').replace("\n", "\\n")
            lines.append(f'gridpulse_node_cpu_percent{{node_id="{safe_id}",site="{safe_site}"}} {latest.cpu_percent}')
    return "\n".join(lines) + "\n"
