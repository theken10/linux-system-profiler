"""Command-line interface."""

from __future__ import annotations

import argparse
import json
import time
from typing import Sequence

from .alerts import evaluate_alerts
from .collector import ProcfsCollector
from .exporters import append_csv, write_json


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Monitor Linux system resources using procfs.")
    parser.add_argument("--interval", type=float, default=1.0, help="sampling interval in seconds")
    parser.add_argument("--count", type=int, default=1, help="number of snapshots; 0 means unlimited")
    parser.add_argument("--process-limit", type=int, default=5, help="number of top processes to show")
    parser.add_argument("--cpu-alert", type=float, default=90.0, help="CPU alert threshold (percent)")
    parser.add_argument("--memory-alert", type=float, default=90.0, help="memory alert threshold (percent)")
    parser.add_argument("--disk-alert", type=float, default=90.0, help="disk alert threshold (percent)")
    parser.add_argument("--temperature-alert", type=float, default=85.0, help="thermal alert threshold (Celsius)")
    parser.add_argument("--csv", help="append time-series metrics to this CSV file")
    parser.add_argument("--json", dest="json_path", help="write the latest snapshot to this JSON file")
    parser.add_argument("--json-stdout", action="store_true", help="print snapshot as JSON")
    parser.add_argument("--disk-path", default="/", help="filesystem path to measure")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.interval <= 0 or args.count < 0 or args.process_limit < 0:
        _parser().error("interval must be positive; count and process-limit cannot be negative")
    collector = ProcfsCollector(disk_path=args.disk_path)
    index = 0
    try:
        while args.count == 0 or index < args.count:
            snapshot = collector.snapshot(process_limit=args.process_limit)
            if args.json_path:
                write_json(snapshot, args.json_path)
            if args.csv:
                append_csv(snapshot, args.csv)
            hardware = snapshot.get("hardware", {})
            architecture = hardware.get("cpu_architecture", "unknown")
            model = hardware.get("cpu_model") or hardware.get("device_model") or "model unavailable"
            if args.json_stdout:
                print(json.dumps(snapshot, indent=2, sort_keys=True))
            else:
                print(f"Platform {architecture} | {model}")
                cpu = "warming up" if snapshot["cpu_percent"] is None else f"{snapshot['cpu_percent']:.1f}%"
                print(f"CPU {cpu} | RAM {snapshot['memory_percent']:.1f}% | Disk {snapshot['disk_percent']:.1f}%")
                for process in snapshot["processes"]:
                    print(f"  PID {process['pid']:>6}  {process['name'][:20]:20}  RSS {process['vm_rss_kib']} KiB")
            for alert in evaluate_alerts(snapshot, cpu_threshold=args.cpu_alert,
                                         memory_threshold=args.memory_alert, disk_threshold=args.disk_alert,
                                         temperature_threshold=args.temperature_alert):
                print(f"ALERT: {alert.message}")
            index += 1
            if args.count == 0 or index < args.count:
                time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\nMonitoring stopped.")
    except (OSError, ValueError) as exc:
        print(f"Error: {exc}")
        return 1
    return 0
