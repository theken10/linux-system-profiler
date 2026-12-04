import csv
import json
import tempfile
import unittest
from pathlib import Path

from sysprof.exporters import append_csv, write_json


class ExporterTests(unittest.TestCase):
    def test_json_export(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "snapshot.json"
            write_json({"cpu_percent": 12.5}, path)
            self.assertEqual(json.loads(path.read_text()), {"cpu_percent": 12.5})

    def test_csv_appends_with_single_header(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "metrics.csv"
            snapshot = {"timestamp": 1, "cpu_percent": 20, "memory_percent": 30,
                        "disk_percent": 40, "network": {"network_rx_bytes": 10, "network_tx_bytes": 12}}
            append_csv(snapshot, path)
            append_csv(snapshot, path)
            with path.open(newline="") as handle:
                rows = list(csv.reader(handle))
            self.assertEqual(len(rows), 3)
            self.assertEqual(rows[0][0], "timestamp")
