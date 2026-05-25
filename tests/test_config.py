# tests/test_config.py
from pathlib import Path
import textwrap
from clarity_triage.config import load_config


def test_load_config_reads_toml_and_token(tmp_path, monkeypatch):
    cfg_file = tmp_path / "config.toml"
    cfg_file.write_text(textwrap.dedent("""
        [clarity]
        num_days = 2
        dimension_sets = [["URL"], ["Browser", "OS"]]
        dashboard_url = "https://clarity.microsoft.com/projects/view/abc/dashboard"
        [weights]
        script_errors = 5
        error_clicks = 4
        rage_clicks = 3
        dead_clicks = 2
        quickbacks = 1
        excessive_scroll = 0.5
        [anomaly]
        baseline_days = 7
        spike_multiplier = 3.0
        spike_floor = 5
        [report]
        top_n = 10
    """))
    monkeypatch.setenv("CLARITY_TOKEN", "test-token")

    cfg = load_config(cfg_file)

    assert cfg.token == "test-token"
    assert cfg.num_days == 2
    assert cfg.dimension_sets == [["URL"], ["Browser", "OS"]]
    assert cfg.weights["script_errors"] == 5
    assert cfg.spike_multiplier == 3.0
    assert cfg.top_n == 10


def test_load_config_missing_token_raises(tmp_path, monkeypatch):
    cfg_file = tmp_path / "config.toml"
    cfg_file.write_text("[clarity]\nnum_days = 1\ndimension_sets = [[\"URL\"]]\ndashboard_url = \"\"\n[weights]\n[anomaly]\n[report]\n")
    monkeypatch.delenv("CLARITY_TOKEN", raising=False)
    import pytest
    with pytest.raises(ValueError):
        load_config(cfg_file)
