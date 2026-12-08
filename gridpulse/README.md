# GridPulse — Distributed Scientific Computing Observability

GridPulse is an independent, CERN/WLCG-inspired observability prototype for distributed research-computing infrastructure. It demonstrates node telemetry collection, authenticated ingestion, persistent fleet state, anomaly scoring, alert lifecycle management and a live operations dashboard.

> **Scope note:** GridPulse is not deployed at CERN and is not an official CERN/WLCG component. The simulator generates synthetic infrastructure telemetry. The host agent collects real metrics only from the machine where it is installed.

## Architecture

```text
Linux host agents ─────┐
                       ├── HTTPS/JSON ──> FastAPI ingestion API ─> PostgreSQL
Multi-node simulator ──┘                         │                      │
                                                 ├── Isolation Forest ──┤
                                                 ├── Rule-based alerts  │
                                                 ├── Prometheus metrics │
                                                 └── Web dashboard <────┘
```

## Capabilities

- **Distributed telemetry:** independent agents identify themselves by node and site; API ingestion validates ranges and can require an `X-API-Key`.
- **Real host collection:** the `gridpulse-agent` samples CPU, memory, root-disk usage, aggregate network throughput and one-minute load from the host using `psutil`.
- **Multi-node simulation:** deterministic workers generate repeatable telemetry and inject controlled CPU/memory stress events for demonstrations.
- **Persistent operations data:** SQLAlchemy supports PostgreSQL in Docker Compose and SQLite for local development; node inventory, time-series samples and alerts are stored.
- **Anomaly intelligence:** a per-node Isolation Forest is fitted on up to 300 earlier samples after a 30-sample warm-up, complemented by a robust median/MAD deviation guard. Transparent resource thresholds remain active during warm-up. Risk reasons are returned by the ingestion API.
- **Alert lifecycle:** high-risk events create deduplicated active alerts; operators can resolve alerts through the API.
- **Operations dashboard:** fleet totals, node health, resource bars and active incident feed auto-refresh every five seconds.
- **Observability integration:** `/metrics` exposes Prometheus text metrics; `/docs` exposes the OpenAPI schema.
- **Quality gates:** unit and API integration tests run in GitHub Actions.

## Run with Docker Compose (recommended)

Requires Docker Engine and the Docker Compose plugin.

```bash
cd gridpulse
cp .env.example .env
# Change API_KEY in .env before exposing the service beyond localhost.
docker compose up --build
```

Open:

- Dashboard: <http://localhost:8000/>
- API documentation: <http://localhost:8000/docs>
- Health check: <http://localhost:8000/health>
- Prometheus metrics: <http://localhost:8000/metrics>

Compose starts PostgreSQL, the API, and a four-node simulator. The simulator injects a short stress event periodically so the alert path can be observed. The default compose credential is for local demos only; replace it before any non-local deployment.

## Run locally

Python 3.10+ is required.

```bash
cd gridpulse
python -m venv .venv
# Linux/macOS
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -e '.[dev]'
```

Start the API (SQLite is used by default):

```bash
uvicorn gridpulse.api:app --app-dir src --reload
```

In another terminal, start four simulated workers:

```bash
python -m gridpulse.simulator --api-url http://127.0.0.1:8000 --nodes 4 --interval 2 --count 50
```

To protect ingestion in local development, set the same key in both processes before starting them:

```bash
# Linux/macOS
export API_KEY=local-development-key
# PowerShell: $env:API_KEY="local-development-key"
```

The simulator reads `API_KEY` from its environment. Alert resolution is also authenticated when an API key is configured; read-only dashboard and query endpoints remain open in this demo. For a real machine agent, set `GRIDPULSE_API_URL`, `API_KEY`, `GRIDPULSE_SITE`, and optionally `GRIDPULSE_NODE_ID`, then run:

```bash
python -m gridpulse.agent --api-url http://127.0.0.1:8000 --interval 5 --count 20
```

## API overview

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/health` | Service health |
| `POST` | `/api/v1/telemetry` | Ingest a node sample (API key if configured) |
| `GET` | `/api/v1/summary` | Fleet KPIs |
| `GET` | `/api/v1/nodes` | Node inventory and latest health |
| `GET` | `/api/v1/nodes/{node_id}/history` | Recent time-series history |
| `GET` | `/api/v1/alerts` | Active or historical alerts |
| `POST` | `/api/v1/alerts/{id}/resolve` | Resolve an alert (API key if configured) |
| `GET` | `/metrics` | Prometheus exposition format |

## Run tests

```bash
python -m pip install -e '.[dev]'
ruff check src tests
pytest
```

The tests cover rule-based pressure detection, the Isolation Forest warm-up path, API-key enforcement, telemetry ingestion, node/summary aggregation, alert creation and alert resolution. API tests use an isolated in-memory SQLite database.

## Design decisions and limitations

- The model is unsupervised and trained on recent historical samples from each node. It is a demonstration of anomaly-detection engineering, not a validated predictor of hardware failure.
- A new node needs 30 historical samples before its Isolation Forest path activates; threshold rules operate immediately.
- Network counters from a host agent are aggregate interface traffic, not per-process flows. Rates are approximated from consecutive samples.
- This prototype does not yet implement multi-tenant RBAC, TLS termination, retention/compaction, distributed model serving, or production secrets management. Put it behind a TLS-enabled reverse proxy and replace demo credentials before external exposure.
- The simulator creates synthetic infrastructure telemetry. Any performance claim must be measured on a documented workload and deployment environment.

## License

MIT. See the repository's `LICENSE` file.
