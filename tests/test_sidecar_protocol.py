import json
from clarity_triage.__main__ import handle_command


def test_get_quota_returns_int():
    result = handle_command({"cmd": "get_quota"})
    assert "quota_remaining" in result
    assert isinstance(result["quota_remaining"], int)
    assert 0 <= result["quota_remaining"] <= 10


def test_unknown_command_returns_error():
    result = handle_command({"cmd": "doesnotexist"})
    assert "error" in result
    assert result["error_code"] == "UNKNOWN_COMMAND"


def test_get_report_data_returns_full_shape(tmp_path, monkeypatch):
    import json as _json
    snaps = tmp_path / "data" / "snapshots"
    snaps.mkdir(parents=True)
    (snaps / "2026-05-25.json").write_text(_json.dumps([
        {"metricName": "Traffic", "information": [{"Url": "/x", "totalSessionCount": "100"}]},
        {"metricName": "DeadClickCount", "information": [
            {"sessionsCount": "100", "sessionsWithMetricPercentage": 5, "subTotal": "5", "Url": "/x"}]},
    ]), encoding="utf-8")
    # Need a config.toml in the data dir for load_config to find it.
    (tmp_path / "config.toml").write_text(
        '[clarity]\nnum_days=1\ndimension_sets=[["URL"]]\ndashboard_url="https://clarity.microsoft.com/projects/view/wt0qqg5zud/dashboard"\n'
        '[weights]\n[anomaly]\n[report]\ntop_n=15\n')
    monkeypatch.setenv("CBDOO_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("CLARITY_TOKEN", "x")
    result = handle_command({"cmd": "get_report_data", "date": "2026-05-25"})
    assert "date" in result and result["date"] == "2026-05-25"
    assert "kpis" in result
    assert "worst_pages" in result
    assert isinstance(result["worst_pages"], list)
    # Severity buckets must come through.
    assert "anomalies" in result


def test_data_dir_env_var_overrides_cwd(tmp_path, monkeypatch):
    import json as _json
    snaps = tmp_path / "data" / "snapshots"; snaps.mkdir(parents=True)
    (snaps / "2026-05-25.json").write_text(_json.dumps([]), encoding="utf-8")
    monkeypatch.setenv("CBDOO_DATA_DIR", str(tmp_path))
    result = handle_command({"cmd": "list_snapshots"})
    assert any(s["date"] == "2026-05-25" for s in result["snapshots"])
