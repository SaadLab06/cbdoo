# tests/test_normalize.py
from clarity_triage.normalize import normalize, to_number


def test_to_number_handles_strings_and_none():
    assert to_number("123") == 123.0
    assert to_number(45) == 45.0
    assert to_number(None) == 0.0
    assert to_number("") == 0.0


def test_normalize_joins_metrics_by_url():
    raw = [
        {"metricName": "Traffic", "information": [
            {"URL": "/checkout", "totalSessionCount": "100"},
            {"URL": "/home", "totalSessionCount": "500"},
        ]},
        {"metricName": "DeadClickCount", "information": [
            {"URL": "/checkout", "deadClickCount": "30"},
        ]},
        {"metricName": "ScriptErrorCount", "information": [
            {"URL": "/checkout", "scriptErrorCount": "7"},
        ]},
    ]
    result = normalize(raw, ["URL"])

    assert result[("/checkout",)]["sessions"] == 100.0
    assert result[("/checkout",)]["dead_clicks"] == 30.0
    assert result[("/checkout",)]["script_errors"] == 7.0
    # Missing metrics default to 0
    assert result[("/home",)]["dead_clicks"] == 0.0
    assert result[("/home",)]["sessions"] == 500.0


def test_metric_row_with_session_count_not_mistaken_for_metric():
    raw = [
        {"metricName": "Traffic", "information": [{"URL": "/x", "totalSessionCount": "1000"}]},
        {"metricName": "DeadClickCount", "information": [
            {"URL": "/x", "totalSessionCount": "1000", "deadClickCount": "7"},
        ]},
    ]
    result = normalize(raw, ["URL"])
    assert result[("/x",)]["sessions"] == 1000.0
    assert result[("/x",)]["dead_clicks"] == 7.0
