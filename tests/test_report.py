# tests/test_report.py
from datetime import date
from clarity_triage.report import build_report_data, render_markdown


def _sample_context():
    weights = {"script_errors": 5, "error_clicks": 4, "rage_clicks": 3,
               "dead_clicks": 2, "quickbacks": 1, "excessive_scroll": 0.5}
    metrics_by_url = {
        ("/checkout",): {"sessions": 200, "script_errors": 8, "error_clicks": 0,
                         "rage_clicks": 12, "dead_clicks": 3, "quickbacks": 1, "excessive_scroll": 0},
        ("/home",): {"sessions": 1000, "script_errors": 0, "error_clicks": 0,
                     "rage_clicks": 1, "dead_clicks": 0, "quickbacks": 0, "excessive_scroll": 0},
    }
    anomalies = {"spikes": [{"key": ("/checkout",), "metric": "rage_clicks",
                             "current": 12, "baseline": 3}],
                 "new_errors": [{"key": ("/checkout",), "script_errors": 8}],
                 "has_baseline": True}
    return metrics_by_url, weights, anomalies


def test_build_report_data_ranks_and_keeps_anomalies():
    metrics_by_url, weights, anomalies = _sample_context()
    data = build_report_data(date(2026, 5, 25), metrics_by_url, weights, anomalies,
                             dashboard_url="https://clarity.microsoft.com/x", top_n=5)
    assert data["date"] == "2026-05-25"
    assert data["worst_pages"][0]["key"] == ("/checkout",)
    assert data["anomalies"]["has_baseline"] is True
    assert data["total_sessions"] == 1200


def test_render_markdown_contains_key_sections():
    metrics_by_url, weights, anomalies = _sample_context()
    data = build_report_data(date(2026, 5, 25), metrics_by_url, weights, anomalies,
                             dashboard_url="https://clarity.microsoft.com/x", top_n=5)
    md = render_markdown(data)
    assert "# Clarity Triage" in md
    assert "/checkout" in md
    assert "What changed" in md
    assert "Script errors" in md


def test_dashboard_url_blocks_javascript_scheme():
    from clarity_triage.report import build_report_data
    from datetime import date
    data = build_report_data(date(2026, 5, 25), {}, {},
                             {"has_baseline": False, "spikes": [], "new_errors": []},
                             dashboard_url="javascript:alert(1)", top_n=5)
    assert data["dashboard_url"] == ""
