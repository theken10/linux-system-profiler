import unittest

from sysprof.alerts import evaluate_alerts


class AlertTests(unittest.TestCase):
    def test_thresholds_are_inclusive(self):
        snapshot = {"cpu_percent": 90, "memory_percent": 89.9, "disk_percent": 95}
        alerts = evaluate_alerts(snapshot, cpu_threshold=90, memory_threshold=90, disk_threshold=90)
        self.assertEqual([alert.metric for alert in alerts], ["cpu_percent", "disk_percent"])

    def test_missing_values_are_ignored(self):
        self.assertEqual(evaluate_alerts({}), [])
