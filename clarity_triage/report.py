# clarity_triage/report.py
import re
from datetime import date as date_cls, datetime
from pathlib import Path
from urllib.parse import urlparse

from jinja2 import Environment, FileSystemLoader

from .analyze import rank_pages

_TEMPLATES = Path(__file__).parent / "templates"

_METRIC_LABELS = {
    "script_errors": "Script errors",
    "rage_clicks": "Rage clicks",
    "dead_clicks": "Dead clicks",
    "quickbacks": "Quickbacks",
    "excessive_scroll": "Excessive scroll",
}


def _page_label(key: tuple) -> str:
    return " / ".join(str(k) for k in key)


def _safe_url(url: str) -> str:
    if not url:
        return ""
    scheme = urlparse(url).scheme.lower()
    return url if scheme in ("http", "https", "") else ""


def _recordings_url(dashboard_url: str) -> str:
    """Best-effort: turn a project dashboard URL into its recordings (impressions) URL."""
    url = _safe_url(dashboard_url)
    if not url:
        return ""
    m = re.search(r"(https://[^/]+/projects/view/[^/]+)", url)
    return m.group(1) + "/impressions" if m else url


def _severity(pct: float) -> str:
    if pct >= 20:
        return "crit"
    if pct >= 5:
        return "warn"
    return "ok"


def _top_by_metric(metrics_by_key: dict, metric: str, n: int) -> list[dict]:
    rows = []
    for k, m in metrics_by_key.items():
        val = m.get(metric, 0)
        if val <= 0:
            continue
        pct = m.get(f"{metric}_pct", 0)
        rows.append({
            "key": k, "label": _page_label(k), "value": val, "pct": pct,
            "sessions": m.get("sessions", 0), "severity": _severity(pct),
        })
    rows.sort(key=lambda r: r["value"], reverse=True)
    return rows[:n]


def build_report_data(run_date, metrics_by_url, weights, anomalies, *, dashboard_url, top_n):
    ranked = rank_pages(metrics_by_url, weights)
    issue_metrics = ["script_errors", "rage_clicks", "dead_clicks", "quickbacks", "excessive_scroll"]
    for r in ranked:
        r["label"] = _page_label(r["key"])
        m = r["metrics"]
        r["sessions"] = int(m.get("sessions", 0))
        r["issues"] = [
            {"name": _METRIC_LABELS[k], "key": k, "count": int(m.get(k, 0)),
             "pct": m.get(f"{k}_pct", 0), "severity": _severity(m.get(f"{k}_pct", 0))}
            for k in issue_metrics if m.get(k, 0) > 0
        ]

    def total(metric):
        return int(sum(mm.get(metric, 0) for mm in metrics_by_url.values()))

    def pages_with(metric):
        return sum(1 for mm in metrics_by_url.values() if mm.get(metric, 0) > 0)

    return {
        "date": run_date.isoformat() if isinstance(run_date, date_cls) else str(run_date),
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "dashboard_url": _safe_url(dashboard_url),
        "recordings_url": _recordings_url(dashboard_url),
        "total_sessions": int(sum(m.get("sessions", 0) for m in metrics_by_url.values())),
        "kpis": {
            "script_errors": {"total": total("script_errors"), "pages": pages_with("script_errors")},
            "rage_clicks": {"total": total("rage_clicks"), "pages": pages_with("rage_clicks")},
            "dead_clicks": {"total": total("dead_clicks"), "pages": pages_with("dead_clicks")},
            "quickbacks": {"total": total("quickbacks"), "pages": pages_with("quickbacks")},
        },
        "worst_pages": ranked[:top_n],
        "script_errors": _top_by_metric(metrics_by_url, "script_errors", top_n),
        "dead_clicks": _top_by_metric(metrics_by_url, "dead_clicks", top_n),
        "rage_clicks": _top_by_metric(metrics_by_url, "rage_clicks", top_n),
        "quickbacks": _top_by_metric(metrics_by_url, "quickbacks", top_n),
        "anomalies": {
            "has_baseline": anomalies.get("has_baseline", False),
            "spikes": [{**s, "label": _page_label(s["key"])} for s in anomalies.get("spikes", [])],
            "new_errors": [{**e, "label": _page_label(e["key"])} for e in anomalies.get("new_errors", [])],
        },
    }


def render_markdown(data: dict) -> str:
    k = data["kpis"]
    lines = [
        f"# Clarity Triage - {data['date']}",
        "",
        (f"**Total sessions:** {data['total_sessions']}  |  "
         f"**Script errors:** {k['script_errors']['total']} ({k['script_errors']['pages']} pages)  |  "
         f"**Rage:** {k['rage_clicks']['total']}  |  "
         f"**Dead:** {k['dead_clicks']['total']}  |  "
         f"**Quickbacks:** {k['quickbacks']['total']}"),
        "",
    ]
    a = data["anomalies"]
    lines.append("## What changed")
    if not a["has_baseline"]:
        lines.append("_No baseline yet - anomaly detection activates after a few daily runs._")
    elif not a["spikes"] and not a["new_errors"]:
        lines.append("_No spikes or new script errors vs. baseline._")
    else:
        for e in a["new_errors"]:
            lines.append(f"- NEW script errors on `{e['label']}` - {int(e['script_errors'])}")
        for s in a["spikes"]:
            lines.append(f"- {s['metric']} spike on `{s['label']}` - {int(s['current'])} (baseline {s['baseline']})")
    lines.append("")

    def table(title, rows, value_label):
        out = [f"## {title}", ""]
        if not rows:
            return out + ["_None._", ""]
        out.append(f"| Page | {value_label} | % sessions | Sessions |")
        out.append("| --- | ---: | ---: | ---: |")
        for r in rows:
            out.append(f"| `{r['label']}` | {int(r['value'])} | {r['pct']}% | {int(r['sessions'])} |")
        return out + [""]

    lines += table("Script errors", data["script_errors"], "Errors")
    lines += table("Rage clicks", data["rage_clicks"], "Rage")
    lines += table("Dead clicks", data["dead_clicks"], "Dead")
    lines += table("Quickbacks", data["quickbacks"], "Quickbacks")

    lines += ["## Worst pages overall", "", "| Page | Score | Rate/100 | Sessions |", "| --- | ---: | ---: | ---: |"]
    for r in data["worst_pages"]:
        lines.append(f"| `{r['label']}` | {r['score']:.0f} | {r['rate_per_100']} | {int(r['metrics'].get('sessions', 0))} |")
    lines.append("")
    if data["dashboard_url"]:
        lines += ["---", f"Review recordings in Clarity: {data['dashboard_url']}"]
    return "\n".join(lines)


def render_html(data: dict) -> str:
    env = Environment(loader=FileSystemLoader(_TEMPLATES), autoescape=True)
    return env.get_template("report.html.j2").render(**data)


def write_reports(reports_dir, data: dict) -> tuple[Path, Path]:
    Path(reports_dir).mkdir(parents=True, exist_ok=True)
    md_path = Path(reports_dir) / f"{data['date']}-clarity-triage.md"
    html_path = Path(reports_dir) / f"{data['date']}-clarity-triage.html"
    md_path.write_text(render_markdown(data), encoding="utf-8")
    # utf-8-sig (BOM) so browsers reliably detect UTF-8 regardless of OS locale.
    html_path.write_text(render_html(data), encoding="utf-8-sig")
    return md_path, html_path
