# tests/test_normalize.py
from clarity_triage.normalize import normalize, to_number


def test_to_number_handles_strings_and_none():
    assert to_number("123") == 123.0
    assert to_number(45) == 45.0
    assert to_number(None) == 0.0
    assert to_number("") == 0.0
    assert to_number("1,234") == 1234.0


def test_normalize_real_shape_uses_subtotal_and_percentage():
    raw = [
        {"metricName": "Traffic", "information": [
            {"Url": "/checkout", "totalSessionCount": "200"},
            {"Url": "/home", "totalSessionCount": "1500"},
        ]},
        {"metricName": "DeadClickCount", "information": [
            {"sessionsCount": "200", "sessionsWithMetricPercentage": 6, "subTotal": "12", "Url": "/checkout"},
        ]},
        {"metricName": "ScriptErrorCount", "information": [
            {"sessionsCount": "200", "sessionsWithMetricPercentage": 4, "subTotal": "8", "Url": "/checkout"},
        ]},
    ]
    r = normalize(raw, ["URL"])
    assert r[("/checkout",)]["sessions"] == 200.0
    assert r[("/checkout",)]["dead_clicks"] == 12.0
    assert r[("/checkout",)]["dead_clicks_pct"] == 6.0
    assert r[("/checkout",)]["script_errors"] == 8.0
    assert r[("/home",)]["dead_clicks"] == 0.0
    assert r[("/home",)]["sessions"] == 1500.0


def test_sessions_fall_back_to_sessionsCount_when_no_traffic_row():
    raw = [
        {"metricName": "RageClickCount", "information": [
            {"sessionsCount": "40", "sessionsWithMetricPercentage": 10, "subTotal": "4", "Url": "/x"},
        ]},
    ]
    r = normalize(raw, ["URL"])
    assert r[("/x",)]["sessions"] == 40.0
    assert r[("/x",)]["rage_clicks"] == 4.0
    assert r[("/x",)]["rage_clicks_pct"] == 10.0
