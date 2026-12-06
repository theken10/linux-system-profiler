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


    def test_arm_hardware_identity_frequency_and_thermal(self):
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            proc = root / "proc"
            sys = root / "sys"
            proc.mkdir()
            (proc / "cpuinfo").write_text(
                "Processor : AArch64 Processor rev 4\\nCPU implementer : 0x41\\nCPU part : 0xd0b\\n",
                encoding="utf-8",
            )
            cpu_root = sys / "devices/system/cpu"
            policy = cpu_root / "cpu0/cpufreq"
            policy.mkdir(parents=True)
            (cpu_root / "online").write_text("0-3", encoding="utf-8")
            (policy / "scaling_cur_freq").write_text("1200000", encoding="utf-8")
            (policy / "scaling_min_freq").write_text("600000", encoding="utf-8")
            (policy / "scaling_max_freq").write_text("1800000", encoding="utf-8")
            (policy / "scaling_governor").write_text("schedutil", encoding="utf-8")
            zone = sys / "class/thermal/thermal_zone0"
            zone.mkdir(parents=True)
            (zone / "type").write_text("cpu-thermal", encoding="utf-8")
            (zone / "temp").write_text("57500", encoding="utf-8")

            with patch("sysprof.collector.platform.machine", return_value="aarch64"):
                hardware = ProcfsCollector(proc_root=proc, sys_root=sys).hardware()

            self.assertEqual(hardware["cpu_architecture"], "aarch64")
            self.assertIn("AArch64", hardware["cpu_model"])
            self.assertEqual(hardware["cpu_implementer"], "0x41")
            self.assertEqual(hardware["cpu_frequency"][0]["current_mhz"], 1200.0)
            self.assertEqual(hardware["cpu_frequency"][0]["governor"], "schedutil")
            self.assertEqual(hardware["max_temperature_c"], 57.5)

    def test_hardware_missing_sysfs_is_reported_as_unavailable(self):
        with tempfile.TemporaryDirectory() as directory:
            proc = Path(directory) / "proc"
            proc.mkdir()
            hardware = ProcfsCollector(proc_root=proc, sys_root=Path(directory) / "missing").hardware()
            self.assertEqual(hardware["cpu_frequency"], [])
            self.assertEqual(hardware["thermal_zones"], [])
            self.assertIsNone(hardware["max_temperature_c"])
