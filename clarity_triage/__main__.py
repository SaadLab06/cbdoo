"""Sidecar entrypoint: read newline-delimited JSON commands from stdin,
write newline-delimited JSON responses to stdout. Errors are JSON too.

Works both as:
  - python -m clarity_triage   (relative imports via package)
  - PyInstaller onefile bundle  (absolute imports via sys.path)
"""
import io
import json
import os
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
    env = os.environ.get("CBDOO_DATA_DIR")
    if env:
        return Path(env)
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
        return {
            "error": f"No snapshot for {d}",
            "error_code": "NOT_FOUND",
            "searched_dir": str(_state_dir() / "data" / "snapshots"),
        }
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


def _get_report_data(args: dict) -> dict:
    from datetime import date as _date
    try:
        from .analyze import detect_anomalies
        from .report import build_report_data
    except ImportError:
        from analyze import detect_anomalies
        from report import build_report_data

    d_str = args.get("date") or _date.today().isoformat()
    p = _state_dir() / "data" / "snapshots" / f"{d_str}.json"
    if not p.exists():
        return {
            "error": f"No snapshot for {d_str}",
            "error_code": "NOT_FOUND",
            "searched_dir": str(_state_dir() / "data" / "snapshots"),
        }
    raw = json.loads(p.read_text(encoding="utf-8"))
    # load_config looks for config.toml relative to cwd; honor CBDOO_DATA_DIR by chdir for the call.
    prev_cwd = Path.cwd()
    try:
        os.chdir(_state_dir())
        cfg = load_config()
    finally:
        os.chdir(prev_cwd)
    dims = cfg.dimension_sets[0] if cfg.dimension_sets else ["URL"]
    metrics = normalize(raw, dims)
    # No baseline yet for v1 desktop; pass empty list to keep anomalies graceful.
    baseline = load_baseline(_state_dir() / "data" / "snapshots",
                             before=_date.fromisoformat(d_str),
                             days=cfg.baseline_days,
                             dimensions=dims)
    anomalies = detect_anomalies(metrics, baseline,
                                 spike_multiplier=cfg.spike_multiplier,
                                 spike_floor=cfg.spike_floor)
    data = build_report_data(_date.fromisoformat(d_str), metrics, cfg.weights, anomalies,
                             dashboard_url=cfg.dashboard_url, top_n=cfg.top_n)
    # The report_data contains tuples as dict keys (("/url",)) — they must be JSON-serializable.
    # Convert any tuple keys in worst_pages.key / anomalies.*.key to strings (single-dim URL).
    def _stringify(items):
        for it in items:
            if isinstance(it.get("key"), (list, tuple)):
                it["key"] = it["key"][0] if len(it["key"]) == 1 else list(it["key"])
        return items

    data["worst_pages"] = _stringify(data["worst_pages"])
    for k in ("script_errors", "dead_clicks", "rage_clicks", "quickbacks"):
        data[k] = _stringify(data[k])
    if data.get("anomalies"):
        data["anomalies"]["spikes"] = _stringify(data["anomalies"].get("spikes", []))
        data["anomalies"]["new_errors"] = _stringify(data["anomalies"].get("new_errors", []))
    return data


def _update_config(args: dict) -> dict:
    """Update CLARITY_TOKEN in .env and dashboard_url in config.toml.

    Validates dashboard_url scheme (must be http/https or empty).
    Rewrites only the affected lines; preserves all other content and formatting.
    """
    import re as _re
    from urllib.parse import urlparse as _urlparse

    token = args.get("clarity_token", "")
    url = args.get("dashboard_url", "")

    # Validate URL scheme
    if url:
        parsed = _urlparse(url)
        if parsed.scheme not in ("http", "https", ""):
            return {"error": f"Invalid dashboard_url scheme: {parsed.scheme!r}. Must be http or https.",
                    "error_code": "INVALID_URL"}

    state = _state_dir()

    # --- Update .env: rewrite CLARITY_TOKEN line, preserve other keys ---
    env_path = state / ".env"
    if env_path.exists():
        lines = env_path.read_text(encoding="utf-8").splitlines(keepends=True)
        new_lines = []
        found = False
        for line in lines:
            if line.startswith("CLARITY_TOKEN="):
                new_lines.append(f"CLARITY_TOKEN={token}\n")
                found = True
            else:
                new_lines.append(line)
        if not found:
            new_lines.append(f"CLARITY_TOKEN={token}\n")
        env_path.write_text("".join(new_lines), encoding="utf-8")
    else:
        env_path.write_text(f"CLARITY_TOKEN={token}\n", encoding="utf-8")

    # --- Update config.toml: replace only the dashboard_url = "..." line ---
    cfg_path = state / "config.toml"
    if cfg_path.exists():
        cfg_text = cfg_path.read_text(encoding="utf-8")
        # Replace existing dashboard_url line (with or without spaces around =)
        new_cfg = _re.sub(
            r'^dashboard_url\s*=\s*"[^"]*"',
            f'dashboard_url = "{url}"',
            cfg_text,
            flags=_re.MULTILINE,
        )
        cfg_path.write_text(new_cfg, encoding="utf-8")

    return {"ok": True}


_HANDLERS = {
    "get_quota": _get_quota,
    "list_snapshots": _list_snapshots,
    "load_snapshot": _load_snapshot,
    "get_report_data": _get_report_data,
    "update_config": _update_config,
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
