"""JSON and CSV exporters."""

import csv
import json
from pathlib import Path
from typing import Any


def write_json(snapshot: dict[str, Any], path: str | Path) -> None:
    Path(path).write_text(json.dumps(snapshot, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def append_csv(snapshot: dict[str, Any], path: str | Path) -> None:
    target = Path(path)
    network = snapshot.get("network", {})
    hardware = snapshot.get("hardware", {})
    row = {
        "timestamp": snapshot.get("timestamp"),
        "cpu_percent": snapshot.get("cpu_percent"),
        "memory_percent": snapshot.get("memory_percent"),
        "disk_percent": snapshot.get("disk_percent"),
        "network_rx_bytes": network.get("network_rx_bytes"),
        "network_tx_bytes": network.get("network_tx_bytes"),
        "cpu_architecture": hardware.get("cpu_architecture"),
        "cpu_model": hardware.get("cpu_model"),
        "max_temperature_c": hardware.get("max_temperature_c"),
    }
    write_header = not target.exists() or target.stat().st_size == 0
    with target.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(row))
        if write_header:
            writer.writeheader()
        writer.writerow(row)
