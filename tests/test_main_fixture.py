# tests/test_main_fixture.py
import json
from pathlib import Path
from clarity_triage.main import run


def test_run_with_fixture_writes_report(tmp_path, monkeypatch):
    # Minimal fixture
    fixture = [
        {"metricName": "Traffic", "information": [{"Url": "/x", "totalSessionCount": "50"}]},
        {"metricName": "ScriptErrorCount", "information": [
            {"sessionsCount": "50", "sessionsWithMetricPercentage": 18, "subTotal": "9", "Url": "/x"}]},
    ]
    fixtures_dir = tmp_path / "data" / "fixtures"
    fixtures_dir.mkdir(parents=True)
    (fixtures_dir / "sample_response.json").write_text(json.dumps(fixture), encoding="utf-8")

    monkeypatch.setenv("CLARITY_TOKEN", "x")
    cfg_file = tmp_path / "config.toml"
    cfg_file.write_text(
        '[clarity]\nnum_days=1\ndimension_sets=[["URL"]]\ndashboard_url=""\n'
        '[weights]\n[anomaly]\n[report]\ntop_n=5\n'
    )

    md, html = run(use_fixture=True, base_dir=tmp_path, config_path=cfg_file)

    assert Path(md).exists() and Path(html).exists()
    assert "/x" in Path(md).read_text(encoding="utf-8")
