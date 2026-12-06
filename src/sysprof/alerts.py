"""Threshold-based resource and thermal alert evaluation."""

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Alert:
    metric: str
    value: float
    threshold: float
    message: str


def evaluate_alerts(
    snapshot: dict[str, Any],
    *,
    cpu_threshold: float = 90.0,
    memory_threshold: float = 90.0,
    disk_threshold: float = 90.0,
    temperature_threshold: float = 85.0,
) -> list[Alert]:
    """Return alerts for resource utilization and maximum reported temperature."""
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

    hardware = snapshot.get("hardware") or {}
    temperature = hardware.get("max_temperature_c")
    if isinstance(temperature, (int, float)) and temperature >= temperature_threshold:
        alerts.append(Alert(
            "max_temperature_c",
            float(temperature),
            float(temperature_threshold),
            f"Maximum thermal-zone temperature is {temperature:.1f}°C "
            f"(threshold {temperature_threshold:.1f}°C)",
        ))
    return alerts
