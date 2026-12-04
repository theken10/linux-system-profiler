# Architecture

The profiler is organized into four small modules:

- `collector.py` reads Linux procfs and filesystem statistics and normalizes them into a snapshot.
- `alerts.py` evaluates configured threshold rules against a snapshot.
- `exporters.py` serializes snapshots to JSON and appends time-series records to CSV.
- `cli.py` coordinates sampling, display, alert reporting, and export options.

## Sampling model

CPU utilization is derived from differences between consecutive `/proc/stat` readings. Other counters are sampled as point-in-time values. The CLI controls the sampling interval and count. The collector isolates procfs parsing from presentation and export logic so individual components can be tested independently.

## Data sources

| Metric | Source |
|---|---|
| CPU time counters | `/proc/stat` |
| RAM and swap | `/proc/meminfo` |
| Process state and memory | `/proc/<pid>/status` |
| Load averages | `/proc/loadavg` |
| Uptime | `/proc/uptime` |
| Network counters | `/proc/net/dev` |
| Disk capacity | `shutil.disk_usage` |
