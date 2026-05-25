# tests/test_anomaly.py
from clarity_triage.analyze import detect_anomalies


def _metrics(**kw):
    base = {"sessions": 100, "dead_clicks": 0, "rage_clicks": 0, "quickbacks": 0,
            "excessive_scroll": 0, "script_errors": 0, "error_clicks": 0}
    base.update(kw)
    return base


def test_spike_detected_above_multiplier_and_floor():
    today = {("/checkout",): _metrics(rage_clicks=40)}
    baseline = [
        {("/checkout",): _metrics(rage_clicks=10)},
        {("/checkout",): _metrics(rage_clicks=10)},
    ]
    spikes = detect_anomalies(today, baseline, spike_multiplier=3.0, spike_floor=5)["spikes"]
    assert any(s["key"] == ("/checkout",) and s["metric"] == "rage_clicks" for s in spikes)


def test_no_spike_below_floor():
    today = {("/x",): _metrics(rage_clicks=4)}        # below floor of 5
    baseline = [{("/x",): _metrics(rage_clicks=0)}]
    spikes = detect_anomalies(today, baseline, spike_multiplier=3.0, spike_floor=5)["spikes"]
    assert spikes == []


def test_new_error_flagged_when_absent_in_baseline():
    today = {("/new",): _metrics(script_errors=12)}
    baseline = [{("/old",): _metrics(script_errors=3)}]
    new_errors = detect_anomalies(today, baseline, spike_multiplier=3.0, spike_floor=5)["new_errors"]
    assert any(e["key"] == ("/new",) for e in new_errors)


def test_empty_baseline_returns_no_anomalies():
    today = {("/x",): _metrics(script_errors=99)}
    result = detect_anomalies(today, [], spike_multiplier=3.0, spike_floor=5)
    assert result["spikes"] == [] and result["new_errors"] == []
    assert result["has_baseline"] is False
