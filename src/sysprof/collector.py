"""Linux procfs and filesystem metric collection."""

from __future__ import annotations

import os
import shutil
import time
from pathlib import Path
from typing import Any


class ProcfsCollector:
    def __init__(self, proc_root: str | Path = "/proc", disk_path: str = "/") -> None:
        self.proc_root = Path(proc_root)
        self.disk_path = disk_path
        self._previous_cpu: tuple[int, int] | None = None

    def _read_text(self, path: Path) -> str:
        return path.read_text(encoding="utf-8", errors="replace")

    def cpu_percent(self) -> float | None:
        """Calculate CPU busy percentage since the previous read."""
        line = self._read_text(self.proc_root / "stat").splitlines()[0]
        fields = [int(value) for value in line.split()[1:]]
        if len(fields) < 4:
            raise ValueError("/proc/stat CPU line has too few fields")
        idle = fields[3] + (fields[4] if len(fields) > 4 else 0)
        total = sum(fields)
        previous = self._previous_cpu
        self._previous_cpu = (total, idle)
        if previous is None:
            return None
        total_delta = total - previous[0]
        idle_delta = idle - previous[1]
        if total_delta <= 0:
            return 0.0
        return max(0.0, min(100.0, 100.0 * (total_delta - idle_delta) / total_delta))

    def memory(self) -> dict[str, float]:
        values: dict[str, int] = {}
        for line in self._read_text(self.proc_root / "meminfo").splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[1].isdigit():
                values[parts[0].rstrip(":")] = int(parts[1]) * 1024
        total = values.get("MemTotal", 0)
        available = values.get("MemAvailable", values.get("MemFree", 0))
        used = max(0, total - available)
        swap_total = values.get("SwapTotal", 0)
        swap_free = values.get("SwapFree", 0)
        return {
            "memory_total_bytes": float(total),
            "memory_used_bytes": float(used),
            "memory_percent": (100.0 * used / total) if total else 0.0,
            "swap_total_bytes": float(swap_total),
            "swap_used_bytes": float(max(0, swap_total - swap_free)),
        }

    def processes(self, limit: int = 10) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        for entry in self.proc_root.iterdir():
            if not entry.name.isdigit():
                continue
            try:
                status = self._read_text(entry / "status")
                fields: dict[str, str] = {}
                for line in status.splitlines():
                    if ":" in line:
                        key, value = line.split(":", 1)
                        fields[key] = value.strip()
                items.append({
                    "pid": int(entry.name),
                    "name": fields.get("Name", "?"),
                    "state": fields.get("State", "?").split()[0],
                    "vm_rss_kib": int(fields.get("VmRSS", "0 kB").split()[0]),
                })
            except (OSError, ValueError, IndexError):
                continue
        items.sort(key=lambda item: item["vm_rss_kib"], reverse=True)
        return items[:max(0, limit)]

    def load_average(self) -> tuple[float, float, float]:
        values = self._read_text(self.proc_root / "loadavg").split()[:3]
        return tuple(float(value) for value in values)  # type: ignore[return-value]

    def uptime_seconds(self) -> float:
        return float(self._read_text(self.proc_root / "uptime").split()[0])

    def network(self) -> dict[str, int]:
        rx_total = tx_total = 0
        for line in self._read_text(self.proc_root / "net" / "dev").splitlines()[2:]:
            if ":" not in line:
                continue
            _, counters = line.split(":", 1)
            values = counters.split()
            if len(values) >= 9:
                rx_total += int(values[0])
                tx_total += int(values[8])
        return {"network_rx_bytes": rx_total, "network_tx_bytes": tx_total}

    def snapshot(self, process_limit: int = 10) -> dict[str, Any]:
        memory = self.memory()
        disk = shutil.disk_usage(self.disk_path)
        cpu = self.cpu_percent()
        return {
            "timestamp": time.time(),
            "cpu_percent": cpu,
            **memory,
            "disk_total_bytes": disk.total,
            "disk_used_bytes": disk.used,
            "disk_percent": 100.0 * disk.used / disk.total if disk.total else 0.0,
            "load_average": self.load_average(),
            "uptime_seconds": self.uptime_seconds(),
            "network": self.network(),
            "processes": self.processes(process_limit),
        }
