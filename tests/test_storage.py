# tests/test_storage.py
import json
from datetime import date
from clarity_triage.storage import save_snapshot, load_baseline


def test_save_and_load_baseline(tmp_path):
    raw_a = [{"metricName": "Traffic", "information": [{"URL": "/x", "totalSessionCount": "10"}]}]
    save_snapshot(tmp_path, date(2026, 5, 20), raw_a)
    save_snapshot(tmp_path, date(2026, 5, 21), raw_a)

    # Baseline before 2026-05-25, last 7 days, dimension URL
    baseline = load_baseline(tmp_path, before=date(2026, 5, 25), days=7, dimensions=["URL"])
    assert len(baseline) == 2
    assert baseline[0][("/x",)]["sessions"] == 10.0


def test_load_baseline_excludes_today_and_old(tmp_path):
    raw = [{"metricName": "Traffic", "information": [{"URL": "/x", "totalSessionCount": "1"}]}]
    save_snapshot(tmp_path, date(2026, 5, 25), raw)   # today -> excluded
    save_snapshot(tmp_path, date(2026, 1, 1), raw)    # too old -> excluded
    baseline = load_baseline(tmp_path, before=date(2026, 5, 25), days=7, dimensions=["URL"])
    assert baseline == []
