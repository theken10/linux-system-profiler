"""Validated API request and response contracts."""

from __future__ import annotations

from datetime import datetime, timezone

from pydantic import BaseModel, ConfigDict, Field


class TelemetryIn(BaseModel):
    node_id: str = Field(min_length=1, max_length=64)
    hostname: str = Field(min_length=1, max_length=128)
    site: str = Field(default="local-lab", min_length=1, max_length=128)
    recorded_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    cpu_percent: float = Field(ge=0, le=100)
    memory_percent: float = Field(ge=0, le=100)
    disk_percent: float = Field(ge=0, le=100)
    network_rx_mbps: float = Field(default=0.0, ge=0, le=1_000_000)
    network_tx_mbps: float = Field(default=0.0, ge=0, le=1_000_000)
    load_1m: float = Field(default=0.0, ge=0, le=100_000)


class IngestOut(BaseModel):
    accepted: bool
    node_id: str
    anomaly_score: float
    risk_score: int
    is_anomaly: bool
    reasons: list[str]


class NodeOut(BaseModel):
    node_id: str
    hostname: str
    site: str
    last_seen: datetime
    status: str
    cpu_percent: float | None = None
    memory_percent: float | None = None
    disk_percent: float | None = None
    risk_score: int = 0
    is_anomaly: bool = False


class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    node_id: str
    severity: str
    title: str
    description: str
    risk_score: int
    created_at: datetime
    resolved: bool


class SummaryOut(BaseModel):
    nodes_total: int
    nodes_online: int
    nodes_degraded: int
    active_alerts: int
    average_cpu_percent: float
    average_memory_percent: float
