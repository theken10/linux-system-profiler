import tempfile
import unittest
from pathlib import Path

from sysprof.collector import ProcfsCollector


class CollectorTests(unittest.TestCase):
    def test_cpu_delta(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            stat = root / "stat"
            stat.write_text("cpu 100 0 50 850 0 0 0 0\n", encoding="utf-8")
            collector = ProcfsCollector(root)
            self.assertIsNone(collector.cpu_percent())
            stat.write_text("cpu 150 0 70 880 0 0 0 0\n", encoding="utf-8")
            self.assertAlmostEqual(collector.cpu_percent(), 70.0)

    def test_memory_parsing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "meminfo").write_text(
                "MemTotal: 1000 kB\nMemAvailable: 250 kB\nSwapTotal: 100 kB\nSwapFree: 60 kB\n",
                encoding="utf-8")
            result = ProcfsCollector(root).memory()
            self.assertEqual(result["memory_percent"], 75.0)
            self.assertEqual(result["swap_used_bytes"], 40 * 1024.0)
