"""Threshold-based alert evaluation."""

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Alert:
    metric: str
    value: float
    threshold: float
    message: str


def evaluate_alerts(snapshot: dict[str, Any], *, cpu_threshold: float = 90.0,
                    memory_threshold: float = 90.0, disk_threshold: float = 90.0) -> list[Alert]:
    """Return alerts for metrics at or above their configured percentage thresholds."""
    alerts: list[Alert] = []
    checks = (
        ("cpu_percent", cpu_threshold, "CPU utilization"),
        ("memory_percent", memory_threshold, "Memory utilization"),
        ("disk_percent", disk_threshold, "Disk utilization"),
    )
    for key, threshold, label in checks:
        value = snapshot.get(key)
        if isinstance(value, (int, float)) and value >= threshold:
            alerts.append(Alert(key, float(value), float(threshold),
                                f"{label} is {value:.1f}% (threshold {threshold:.1f}%)"))
    return alerts
