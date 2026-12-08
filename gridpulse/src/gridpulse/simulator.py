"""Deterministic multi-node workload simulator for demos and integration tests."""

from __future__ import annotations

import argparse
import json
import os
import random
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone


class NodeSimulator:
    def __init__(self, node_id: str, site: str, seed: int) -> None:
        self.node_id = node_id
        self.site = site
        self.rng = random.Random(seed)
        self.tick = 0

    def sample(self) -> dict[str, object]:
        self.tick += 1
        cpu = self.rng.uniform(18, 66)
        memory = self.rng.uniform(30, 76)
        disk = self.rng.uniform(35, 78)
        # Inject a visible stress event after the baseline has warmed up.
        if self.tick % 40 in (0, 1, 2):
            cpu, memory = self.rng.uniform(94, 99), self.rng.uniform(93, 98)
        return {
            "node_id": self.node_id,
            "hostname": f"{self.node_id}.gridpulse.local",
            "site": self.site,
            "recorded_at": datetime.now(timezone.utc).isoformat(),
            "cpu_percent": round(cpu, 2),
            "memory_percent": round(memory, 2),
            "disk_percent": round(disk, 2),
            "network_rx_mbps": round(self.rng.uniform(0.2, 45), 2),
            "network_tx_mbps": round(self.rng.uniform(0.1, 32), 2),
            "load_1m": round(cpu / 25 + self.rng.uniform(0, 0.8), 2),
        }


def post(api_url: str, payload: dict[str, object], api_key: str) -> dict[str, object]:
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["X-API-Key"] = api_key
    request = urllib.request.Request(
        f"{api_url.rstrip('/')}/api/v1/telemetry",
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.loads(response.read().decode("utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser(description="Simulate a small distributed compute site")
    parser.add_argument("--api-url", default="http://127.0.0.1:8000")
    parser.add_argument("--nodes", type=int, default=4)
    parser.add_argument("--interval", type=float, default=5.0)
    parser.add_argument("--count", type=int, default=20, help="Samples per node; 0 means continuous")
    parser.add_argument("--site", default="simulated-research-site")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    if args.nodes < 1 or args.nodes > 100:
        parser.error("--nodes must be between 1 and 100")
    nodes = [NodeSimulator(f"worker-{i:02d}", args.site, args.seed + i) for i in range(1, args.nodes + 1)]
    api_key = os.getenv("API_KEY", "")
    sent = 0
    while args.count == 0 or sent < args.count:
        for node in nodes:
            try:
                result = post(args.api_url, node.sample(), api_key)
                print(json.dumps(result), flush=True)
            except (urllib.error.URLError, TimeoutError) as exc:
                print(f"{node.node_id}: telemetry delivery failed: {exc}", flush=True)
        sent += 1
        if args.count == 0 or sent < args.count:
            time.sleep(max(1.0, args.interval))


if __name__ == "__main__":
    main()
