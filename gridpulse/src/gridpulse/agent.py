"""Collect real host metrics and forward them to a GridPulse API."""

from __future__ import annotations

import argparse
import json
import os
import platform
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone

import psutil


def collect(
    node_id: str, site: str, previous_net: tuple[int, int, float] | None
) -> tuple[dict[str, object], tuple[int, int, float]]:
    cpu = psutil.cpu_percent(interval=1)
    memory = psutil.virtual_memory().percent
    disk = psutil.disk_usage("/").percent
    counters = psutil.net_io_counters()
    sampled_at = time.monotonic()
    current_net = (counters.bytes_recv, counters.bytes_sent, sampled_at)
    rx_mbps = tx_mbps = 0.0
    if previous_net:
        elapsed = max(1e-3, sampled_at - previous_net[2])
        rx_mbps = max(0.0, (current_net[0] - previous_net[0]) * 8 / 1_000_000/ elapsed)
        tx_mbps = max(0.0, (current_net[1] - previous_net[1]) * 8 / 1_000_000 / elapsed)
    load_1m = os.getloadavg()[0] if hasattr(os, "getloadavg") else 0.0
    return (
        {
            "node_id": node_id,
            "hostname": platform.node() or node_id,
            "site": site,
            "recorded_at": datetime.now(timezone.utc).isoformat(),
            "cpu_percent": cpu,
            "memory_percent": memory,
            "disk_percent": disk,
            "network_rx_mbps": rx_mbps,
            "network_tx_mbps": tx_mbps,
            "load_1m": load_1m,
        },
        current_net,
    )


def send(api_url: str, payload: dict[str, object], api_key: str) -> dict[str, object]:
    data = json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["X-API-Key"] = api_key
    request = urllib.request.Request(f"{api_url.rstrip('/')}/api/v1/telemetry", data=data, headers=headers, method="POST")
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.loads(response.read().decode("utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser(description="GridPulse real-host telemetry agent")
    parser.add_argument("--api-url", default=os.getenv("GRIDPULSE_API_URL", "http://127.0.0.1:8000"))
    parser.add_argument("--node-id", default=os.getenv("GRIDPULSE_NODE_ID", f"{platform.node()}-{uuid.getnode()}x"))
    parser.add_argument("--site", default=os.getenv("GRIDPULSE_SITE", "local-lab"))
    parser.add_argument("--interval", type=float, default=5.0)
    parser.add_argument("--count", type=int, default=0, help="0 means run continuously")
    args = parser.parse_args()
    api_key = os.getenv("API_KEY", "")
    previous_net = None
    sent = 0
    while args.count == 0 or sent < args.count:
        payload, previous_net = collect(args.node_id, args.site, previous_net)
        try:
            result = send(args.api_url, payload, api_key)
            print(json.dumps(result), flush=True)
        except (urllib.error.URLFError, TimeoutError) as exc:
            print(f"telemetry delivery failed: {exc}", flush=True)
        sent += 1
        if args.count == 0 or sent < args.count:
            time.sleep(max(1.0, args.interval))


if __name__ == "__main__":
    main()
