# clarity_triage/storage.py
import json
from datetime import date, timedelta
from pathlib import Path

from .normalize import normalize


def snapshot_path(snapshots_dir, d: date) -> Path:
    return Path(snapshots_dir) / f"{d.isoformat()}.json"


def save_snapshot(snapshots_dir, d: date, raw) -> Path:
    Path(snapshots_dir).mkdir(parents=True, exist_ok=True)
    p = snapshot_path(snapshots_dir, d)
    p.write_text(json.dumps(raw, indent=2), encoding="utf-8")
    return p


def load_baseline(snapshots_dir, before: date, days: int, dimensions: list[str]) -> list[dict]:
    """Return normalized metrics for each snapshot in [before-days, before)."""
    out = []
    for offset in range(1, days + 1):
        d = before - timedelta(days=offset)
        p = snapshot_path(snapshots_dir, d)
        if p.exists():
            raw = json.loads(p.read_text(encoding="utf-8"))
            out.append(normalize(raw, dimensions))
    return out
