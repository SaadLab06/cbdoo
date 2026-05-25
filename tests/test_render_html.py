# tests/test_render_html.py
from datetime import date

from clarity_triage.report import build_report_data, render_html

WEIGHTS = {"script_errors": 5, "error_clicks": 4, "rage_clicks": 3,
           "dead_clicks": 2, "quickbacks": 1, "excessive_scroll": 0.5}


def _full_metrics(**kw):
    base = {"sessions": 0, "script_errors": 0, "script_errors_pct": 0,
            "rage_clicks": 0, "rage_clicks_pct": 0, "dead_clicks": 0, "dead_clicks_pct": 0,
            "quickbacks": 0, "quickbacks_pct": 0, "excessive_scroll": 0,
            "excessive_scroll_pct": 0, "error_clicks": 0}
    base.update(kw)
    return base


def _data(dashboard_url):
    metrics = {
        ("https://ex.com/checkout",): _full_metrics(
            sessions=200, script_errors=11, script_errors_pct=5.5,
            rage_clicks=15, rage_clicks_pct=7.5, dead_clicks=27, dead_clicks_pct=13.5),
        ("https://ex.com/home",): _full_metrics(
            sessions=1500, dead_clicks=4, dead_clicks_pct=0.27),
    }
    anomalies = {"has_baseline": False, "spikes": [], "new_errors": []}
    return build_report_data(date(2026, 5, 25), metrics, WEIGHTS, anomalies,
                             dashboard_url=dashboard_url, top_n=10)


def test_render_html_compiles_and_contains_data():
    html = render_html(_data("https://clarity.microsoft.com/projects/view/abc123/dashboard"))
    assert "<html" in html.lower()
    assert "Clarity Triage" in html
    assert "/checkout" in html
    assert "Watch" in html               # watch button rendered when recordings_url set
    assert "impressions" in html         # recordings_url derived from dashboard_url


def test_kpis_render_totals():
    data = _data("")
    # 11 script errors total, on 1 page
    assert data["kpis"]["script_errors"]["total"] == 11
    assert data["kpis"]["script_errors"]["pages"] == 1
    html = render_html(data)
    assert "<html" in html.lower()


def test_render_html_no_watch_button_without_dashboard():
    html = render_html(_data(""))
    assert "<html" in html.lower()
    assert 'class="watch"' not in html   # no recordings_url -> no Watch buttons


def test_recordings_url_blocks_dangerous_scheme():
    data = _data("javascript:alert(1)")
    assert data["dashboard_url"] == ""
    assert data["recordings_url"] == ""
