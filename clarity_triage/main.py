# clarity_triage/main.py
import argparse
import json
import sys
from datetime import date
from pathlib import Path

from .config import load_config
from .clarity_api import fetch_insights, ClarityAPIError
from .normalize import normalize
from .storage import save_snapshot, load_baseline
from .analyze import detect_anomalies
from .report import build_report_data, write_reports


def _log(base_dir, msg):
    logs = Path(base_dir) / "data" / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    with open(logs / "run.log", "a", encoding="utf-8") as f:
        f.write(f"{date.today().isoformat()} {msg}\n")
    print(msg)


def run(*, use_fixture=False, from_snapshot=False, base_dir=".", config_path="config.toml", open_report=False):
    base = Path(base_dir)
    cfg = load_config(config_path)
    run_date = date.today()
    primary_dims = cfg.dimension_sets[0] if cfg.dimension_sets else ["URL"]

    # 1. Acquire raw data
    if use_fixture:
        fixture = base / "data" / "fixtures" / "sample_response.json"
        raw = json.loads(fixture.read_text(encoding="utf-8"))
        _log(base, "Loaded fixture (no API call).")
    elif from_snapshot:
        snap = base / "data" / "snapshots" / f"{run_date.isoformat()}.json"
        if not snap.exists():
            raise ClarityAPIError(f"No snapshot found for {run_date} at {snap}")
        raw = json.loads(snap.read_text(encoding="utf-8"))
        _log(base, f"Loaded snapshot {snap.name} (no API call, re-render).")
    else:
        # Only the primary dimension set is fetched today: the report is URL-level.
        # Device/Browser breakdowns are future work; fetching extra sets would waste
        # quota and corrupt URL-keyed normalization.
        primary = cfg.dimension_sets[0] if cfg.dimension_sets else ["URL"]
        try:
            raw = fetch_insights(cfg.token, cfg.num_days, primary)
        except ClarityAPIError as e:
            _log(base, f"Fetch failed: {e}. Previous report left intact.")
            raise
        if not raw:
            _log(base, "Clarity returned no data; aborting (previous report left intact).")
            raise ClarityAPIError("No data returned from Clarity API")
        save_snapshot(base / "data" / "snapshots", run_date, raw)
        _log(base, "Fetched primary dimension set; snapshot saved.")

    # 3. Normalize by primary dimension (URL)
    metrics = normalize(raw, primary_dims)

    # 4. Baseline + anomalies
    baseline = load_baseline(base / "data" / "snapshots", before=run_date,
                             days=cfg.baseline_days, dimensions=primary_dims)
    anomalies = detect_anomalies(metrics, baseline,
                                 spike_multiplier=cfg.spike_multiplier,
                                 spike_floor=cfg.spike_floor)

    # 5. Render
    data = build_report_data(run_date, metrics, cfg.weights, anomalies,
                             dashboard_url=cfg.dashboard_url, top_n=cfg.top_n)
    md, html = write_reports(base / "reports", data)
    _log(base, f"Report written: {md}")
    if open_report:
        try:
            import webbrowser
            webbrowser.open(Path(html).resolve().as_uri())
            _log(base, f"Opened report in browser: {html}")
        except Exception as e:  # never fail a run just because the browser didn't open
            _log(base, f"Could not auto-open report: {e}")
    return md, html


def capture_fixture(*, base_dir=".", config_path="config.toml"):
    base = Path(base_dir)
    cfg = load_config(config_path)
    dims = cfg.dimension_sets[0] if cfg.dimension_sets else ["URL"]
    raw = fetch_insights(cfg.token, cfg.num_days, dims)
    out = base / "data" / "fixtures" / "sample_response.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(raw, indent=2), encoding="utf-8")
    print(f"Fixture saved to {out} (spent 1 API request).")


def main(argv=None):
    p = argparse.ArgumentParser(description="Clarity triage automation")
    p.add_argument("--use-fixture", action="store_true", help="Run offline using saved fixture (no quota).")
    p.add_argument("--capture-fixture", action="store_true", help="Make ONE real API call and save a fixture.")
    p.add_argument("--no-open", action="store_true", help="Do not auto-open the HTML report.")
    p.add_argument("--from-snapshot", action="store_true", help="Re-render today's saved snapshot (no API call).")
    args = p.parse_args(argv)
    try:
        if args.capture_fixture:
            capture_fixture()
        else:
            run(use_fixture=args.use_fixture, from_snapshot=args.from_snapshot, open_report=not args.no_open)
    except ClarityAPIError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
