"""Sidecar entrypoint: read newline-delimited JSON commands from stdin,
write newline-delimited JSON responses to stdout. Errors are JSON too.

Works both as:
  - python -m clarity_triage   (relative imports via package)
  - PyInstaller onefile bundle  (absolute imports via sys.path)
"""
import io
import json
import sys
from datetime import date
from pathlib import Path

try:
    # Running as part of the clarity_triage package (pytest, python -m)
    from .config import load_config
    from .storage import load_baseline
    from .normalize import normalize
except ImportError:
    # Running as a PyInstaller-bundled standalone binary
    from config import load_config
    from storage import load_baseline
    from normalize import normalize


SIDECAR_VERSION = "1.0.0"


def _state_dir() -> Path:
    return Path.cwd()  # caller (Tauri) sets cwd to project root


def _get_quota(_args: dict) -> dict:
    # Best-effort: count today's API calls from log file; 10/day cap.
    log_path = _state_dir() / "data" / "logs" / "run.log"
    used_today = 0
    if log_path.exists():
        today = date.today().isoformat()
        for line in log_path.read_text(encoding="utf-8").splitlines():
            if line.startswith(today) and "Fetched" in line:
                used_today += 1
    return {"quota_remaining": max(0, 10 - used_today), "quota_used_today": used_today}


def _list_snapshots(_args: dict) -> dict:
    snaps_dir = _state_dir() / "data" / "snapshots"
    if not snaps_dir.exists():
        return {"snapshots": []}
    out = []
    for f in sorted(snaps_dir.glob("*.json"), reverse=True):
        if f.name.startswith("_"):
            continue
        out.append({"date": f.stem, "path": str(f)})
    return {"snapshots": out}


def _load_snapshot(args: dict) -> dict:
    d = args.get("date") or date.today().isoformat()
    p = _state_dir() / "data" / "snapshots" / f"{d}.json"
    if not p.exists():
        return {"error": f"No snapshot for {d}", "error_code": "NOT_FOUND"}
    raw = json.loads(p.read_text(encoding="utf-8"))
    cfg = load_config()
    metrics = normalize(raw, cfg.dimension_sets[0] if cfg.dimension_sets else ["URL"])
    return {
        "date": d,
        "pages": [
            {"url": list(k)[0] if k else "", **{m: v for m, v in vals.items()}}
            for k, vals in metrics.items()
        ],
    }


_HANDLERS = {
    "get_quota": _get_quota,
    "list_snapshots": _list_snapshots,
    "load_snapshot": _load_snapshot,
    "version": lambda _: {"version": SIDECAR_VERSION},
}


def handle_command(msg: dict) -> dict:
    cmd = msg.get("cmd")
    handler = _HANDLERS.get(cmd)
    if not handler:
        return {"error": f"Unknown command: {cmd!r}", "error_code": "UNKNOWN_COMMAND"}
    try:
        return handler(msg)
    except Exception as e:
        return {"error": str(e), "error_code": "HANDLER_EXCEPTION"}


def serve():
    # Reconfigure stdin to utf-8-sig so a Windows BOM is automatically stripped
    stdin = sys.stdin.buffer if hasattr(sys.stdin, "buffer") else sys.stdin
    reader = io.TextIOWrapper(stdin, encoding="utf-8-sig", newline="\n")
    for line in reader:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError as e:
            sys.stdout.write(json.dumps({"error": f"bad json: {e}", "error_code": "BAD_JSON"}) + "\n")
            sys.stdout.flush()
            continue
        resp = handle_command(msg)
        sys.stdout.write(json.dumps(resp) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    serve()
