"""Explainable rule checks combined with a rolling Isolation Forest model."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
from sklearn.ensemble import IsolationForest


FEATURES = (
    "cpu_percent",
    "memory_percent",
    "disk_percent",
    "network_rx_mbps",
    "network_tx_mbps",
    "load_1m",
)


@dataclass(frozen=True)
class Detection:
    anomaly_score: float
    risk_score: int
    is_anomaly: bool
    reasons: list[str]


def _feature_row(item: Any) -> list[float]:
    if isinstance(item, dict):
        return [float(item.get(name, 0.0)) for name in FEATURES]
    return [float(getattr(item, name, 0.0)) for name in FEATURES]


def analyse(current: Any, history: list[Any] | None = None) -> Detection:
    """Score one observation; model warm-up is deliberately transparent.

    The model is fitted only on earlier observations for that node. Until 30
    historical samples exist, threshold rules remain fully operational.
    """
    values = _feature_row(current)
    reasons: list[str] = []
    rule_points = 0

    thresholds = (
        ("cpu_percent", 90.0, "CPU utilization is at least 90%", 30),
        ("memory_percent", 92.0, "Memory utilization is at least 92%", 30),
        ("disk_percent", 95.0, "Disk utilization is at least 95%", 25),
    )
    current_map = dict(zip(FEATURES, values))
    for feature, limit, message, points in thresholds:
        if current_map[feature] >= limit:
            reasons.append(message)
            rule_points += points

    anomaly_score = 0.0
    model_flag = False
    robust_flag = False
    rows = [_feature_row(item) for item in (history or [])]
    if len(rows) >= 30:
        matrix = np.asarray(rows[-300:], dtype=float)
        model = IsolationForest(
            n_estimators=100,
            contamination=0.05,
            random_state=42,
            n_jobs=1,
        )
        model.fit(matrix)
        decision = float(model.decision_function(np.asarray([values], dtype=float))[0])
        prediction = int(model.predict(np.asarray([values], dtype=float))[0])
        anomaly_score = float(np.clip((0.05 - decision) * 250.0, 0.0, 100.0))
        model_flag = prediction == -1

        # A robust median/MAD guard catches extreme shifts that tree isolation
        # can underweight in small or highly repetitive per-node histories.
        medians = np.median(matrix, axis=0)
        deviations = np.median(np.abs(matrix - medians), axis=0)
        standard_deviations = np.std(matrix, axis=0)
        scales = np.where(
            deviations > 1e-9,
            deviations,
            np.where(standard_deviations > 1e-9, standard_deviations, np.maximum(np.abs(medians) * 0.02, 1e-3)),
        )
        robust_z = float(np.max(0.6745 * np.abs(np.asarray(values) - medians) / scales))
        robust_flag = robust_z >= 6.0
        anomaly_score = max(anomaly_score, min(100.0, robust_z * 5.0))
        if model_flag:
            reasons.append("Isolation Forest detected an unusual resource profile")
        if robust_flag:
            reasons.append(f"Robust baseline deviation detected (max z-score {robust_z:.1f})")

    model_points = 65 if model_flag else int(round(anomaly_score * 0.45))
    statistical_points = 70 if robust_flag else 0
    risk_score = min(100, max(rule_points, model_points, statistical_points))
    if rule_points >= 55:
        risk_score = max(risk_score, 85)
    is_anomaly = model_flag or robust_flag or rule_points >= 55
    if not reasons and anomaly_score > 0:
        reasons.append("Resource profile deviates from the node's recent baseline")
    return Detection(round(anomaly_score, 2), risk_score, is_anomaly, reasons)
