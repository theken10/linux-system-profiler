# Linux System Resource & Performance Profiler

A lightweight Linux command-line tool that samples system resource metrics from `/proc` and the filesystem. It provides CPU and memory usage, process summaries, load averages, uptime, disk usage, network counters, configurable alerts, and JSON/CSV exports.

## Features

- CPU utilization sampled from `/proc/stat`
- Memory and swap statistics from `/proc/meminfo`
- Per-process state and memory information from `/proc/<pid>/status`
- Load averages and uptime
- Disk usage via `shutil.disk_usage`
- Aggregate network receive/transmit counters from `/proc/net/dev`
- CPU architecture and model detection (including ARM/AArch64 metadata where exposed)
- Per-core CPU frequency, min/max frequency, and governor from Linux cpufreq sysfs
- Thermal-zone temperatures from Linux thermal sysfs where supported
- Configurable CPU, RAM, and disk alert thresholds
- One-shot or continuous CLI monitoring
- CSV time-series export and JSON snapshot output

## Requirements

- Linux (procfs required)
- Python 3.10+
- Runtime uses only the Python standard library

## Quick start

```bash
git clone https://github.com/theken10/linux-system-profiler.git
cd linux-system-profiler
python -m pip install -e .
sysprof --count 1
```

To run from the repository without installing the package:

```bash
PYTHONPATH=src python -m sysprof --count 1
```

Continuous sampling and export:

```bash
PYTHONPATH=src python -m sysprof --interval 2 --count 10 --csv metrics.csv --json snapshot.json
```

See `python -m sysprof --help` for all CLI options.

## Development

```bash
python -m unittest discover -s tests -v
python -m compileall -q src tests
```

## Project structure

```text
src/sysprof/       # collectors, alert rules, exporters, CLI
 tests/            # unit tests
 docs/             # architecture and validation notes
 examples/         # sample output
 .github/workflows # CI
```

## Limitations

This tool is Linux-specific and depends on procfs. ARM telemetry is best-effort: cpufreq and thermal-zone paths depend on kernel drivers and permissions, so unavailable readings are returned as empty lists or null values. On ARM boards, the profiler reports architecture/model metadata when the kernel exposes it. Network counters are aggregate interface counters, not per-process traffic. CPU utilization is calculated between samples, so the first sample has no meaningful interval-based CPU percentage. Process details may change or disappear while sampling because the process table is live.

## License

MIT. See `LICENSE`.
