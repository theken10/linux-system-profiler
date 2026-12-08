from gridpulse.anomaly import analyse


def sample(**overrides):
    data = {
        "cpu_percent": 35.0,
        "memory_percent": 48.0,
        "disk_percent": 55.0,
        "network_rx_mbps": 2.0,
        "network_tx_mbps": 1.0,
        "load_1m": 1.2,
    }
    data.update(overrides)
    return data


def test_rule_engine_flags_sustained_resource_pressure():
    result = analyse(sample(cpu_percent=96, memory_percent=95))
    assert result.is_anomaly is True
    assert result.risk_score >= 85
    assert any("CPU" in reason for reason in result.reasons)


def test_healthy_sample_has_no_rule_alert_during_model_warmup():
    result = analyse(sample(), history=[])
    assert result.is_anomaly is False
    assert result.risk_score == 0
    assert result.reasons == []


def test_isolation_forest_path_runs_after_warmup():
    history = [sample(cpu_percent=35 + (i % 5), memory_percent=45 + (i % 7)) for i in range(40)]
    result = analyse(sample(cpu_percent=99, memory_percent=98), history)
    assert result.risk_score >= 85
    assert result.is_anomaly is True


def test_robust_baseline_guard_detects_extreme_network_shift():
    history = [sample(network_rx_mbps=2 + (i % 3), network_tx_mbps=1 + (i % 2)) for i in range(60)]
    result = analyse(sample(network_rx_mbps=900, network_tx_mbps=1.0), history)
    assert result.is_anomaly is True
    assert result.risk_score >= 70
    assert any("Robust baseline deviation" in reason for reason in result.reasons)
