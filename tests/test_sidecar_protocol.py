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


def test_update_config_writes_token_and_dashboard_url(tmp_path, monkeypatch):
    (tmp_path / "config.toml").write_text(
        '[clarity]\nnum_days=1\ndimension_sets=[["URL"]]\ndashboard_url=""\n'
        '[weights]\n[anomaly]\n[report]\ntop_n=15\n')
    (tmp_path / ".env").write_text("CLARITY_TOKEN=old-token\n")
    monkeypatch.setenv("CBDOO_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("CLARITY_TOKEN", "old-token")
    result = handle_command({"cmd": "update_config",
                             "clarity_token": "new-token",
                             "dashboard_url": "https://clarity.microsoft.com/projects/view/xx/dashboard"})
    assert result.get("ok") is True
    env_content = (tmp_path / ".env").read_text()
    assert "CLARITY_TOKEN=new-token" in env_content
    cfg_content = (tmp_path / "config.toml").read_text()
    assert 'dashboard_url = "https://clarity.microsoft.com/projects/view/xx/dashboard"' in cfg_content


def test_update_config_blocks_javascript_url(tmp_path, monkeypatch):
    (tmp_path / "config.toml").write_text('[clarity]\ndashboard_url=""\n[weights]\n[anomaly]\n[report]\n')
    (tmp_path / ".env").write_text("CLARITY_TOKEN=t\n")
    monkeypatch.setenv("CBDOO_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("CLARITY_TOKEN", "t")
    result = handle_command({"cmd": "update_config",
                             "clarity_token": "t",
                             "dashboard_url": "javascript:alert(1)"})
    assert "error" in result


def test_load_snapshot_not_found_includes_searched_dir(tmp_path, monkeypatch):
    """NOT_FOUND responses must include searched_dir so the user can debug."""
    monkeypatch.setenv("CBDOO_DATA_DIR", str(tmp_path))
    result = handle_command({"cmd": "load_snapshot", "date": "2000-01-01"})
    assert result["error_code"] == "NOT_FOUND"
    assert "searched_dir" in result
    assert "snapshots" in result["searched_dir"]


def test_get_report_data_not_found_includes_searched_dir(tmp_path, monkeypatch):
    """get_report_data NOT_FOUND must also include searched_dir."""
    monkeypatch.setenv("CBDOO_DATA_DIR", str(tmp_path))
    result = handle_command({"cmd": "get_report_data", "date": "2000-01-01"})
    assert result["error_code"] == "NOT_FOUND"
    assert "searched_dir" in result
    assert "snapshots" in result["searched_dir"]
