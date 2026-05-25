# clarity_triage/config.py
import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv


@dataclass
class Config:
    token: str
    num_days: int
    dimension_sets: list[list[str]]
    dashboard_url: str
    weights: dict[str, float]
    baseline_days: int
    spike_multiplier: float
    spike_floor: float
    top_n: int


def load_config(config_path: str | Path = "config.toml") -> Config:
    # Load .env from the same directory as config_path (not via parent-dir search).
    # This means test tmp_path directories with no .env file won't accidentally
    # pick up the project's real .env, so monkeypatch.delenv works correctly.
    config_dir = Path(config_path).parent
    dotenv_file = config_dir / ".env"
    if dotenv_file.exists():
        load_dotenv(dotenv_path=dotenv_file, override=False)
    token = os.environ.get("CLARITY_TOKEN", "").strip()
    if not token:
        raise ValueError("CLARITY_TOKEN is not set (check your .env file)")

    with open(config_path, "rb") as f:
        data = tomllib.load(f)

    clarity = data.get("clarity", {})
    weights = data.get("weights", {})
    anomaly = data.get("anomaly", {})
    report = data.get("report", {})

    return Config(
        token=token,
        num_days=int(clarity.get("num_days", 1)),
        dimension_sets=[list(d) for d in clarity.get("dimension_sets", [["URL"]])],
        dashboard_url=clarity.get("dashboard_url", ""),
        weights={
            "script_errors": float(weights.get("script_errors", 5)),
            "error_clicks": float(weights.get("error_clicks", 4)),
            "rage_clicks": float(weights.get("rage_clicks", 3)),
            "dead_clicks": float(weights.get("dead_clicks", 2)),
            "quickbacks": float(weights.get("quickbacks", 1)),
            "excessive_scroll": float(weights.get("excessive_scroll", 0.5)),
        },
        baseline_days=int(anomaly.get("baseline_days", 7)),
        spike_multiplier=float(anomaly.get("spike_multiplier", 3.0)),
        spike_floor=float(anomaly.get("spike_floor", 5)),
        top_n=int(report.get("top_n", 15)),
    )
