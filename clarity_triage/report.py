# clarity_triage/report.py
from datetime import date as date_cls
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from .analyze import rank_pages

_TEMPLATES = Path(__file__).parent / "templates"


def _page_label(key: tuple) -> str:
    return " / ".join(str(k) for k in key)


def _top_by_metric(metrics_by_key: dict, metric: str, n: int) -> list[dict]:
    rows = [
        {"key": k, "label": _page_label(k), "value": m.get(metric, 0),
         "sessions": m.get("sessions", 0)}
        for k, m in metrics_by_key.items() if m.get(metric, 0) > 0
    ]
    rows.sort(key=lambda r: r["value"], reverse=True)
    return rows[:n]


def build_report_data(run_date, metrics_by_url, weights, anomalies, *, dashboard_url, top_n):
    ranked = rank_pages(metrics_by_url, weights)
    for r in ranked:
        r["label"] = _page_label(r["key"])
    return {
        "date": run_date.isoformat() if isinstance(run_date, date_cls) else str(run_date),
        "dashboard_url": dashboard_url,
        "total_sessions": int(sum(m.get("sessions", 0) for m in metrics_by_url.values())),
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
    lines = [f"# Clarity Triage — {data['date']}", ""]
    lines.append(f"**Total sessions:** {data['total_sessions']}")
    lines.append("")

    a = data["anomalies"]
    lines.append("## 🔴 What changed")
    if not a["has_baseline"]:
        lines.append("_No baseline yet — anomaly detection activates after a few daily runs._")
    elif not a["spikes"] and not a["new_errors"]:
        lines.append("_No spikes or new script errors vs. baseline. 🎉_")
    else:
        for e in a["new_errors"]:
            lines.append(f"- 🆕 **NEW script errors** on `{e['label']}` — {int(e['script_errors'])}")
        for s in a["spikes"]:
            lines.append(f"- 📈 **{s['metric']}** spike on `{s['label']}` — {int(s['current'])} (baseline {s['baseline']})")
    lines.append("")

    def table(title, rows, value_label):
        out = [f"## {title}", ""]
        if not rows:
            out.append("_None._"); out.append(""); return out
        out.append(f"| Page | {value_label} | Sessions |")
        out.append("| --- | ---: | ---: |")
        for r in rows:
            out.append(f"| `{r['label']}` | {int(r['value'])} | {int(r['sessions'])} |")
        out.append("")
        return out

    lines += table("🐞 Script errors", data["script_errors"], "Errors")
    lines += table("😡 Rage clicks", data["rage_clicks"], "Rage")
    lines += table("👆 Dead clicks", data["dead_clicks"], "Dead")
    lines += table("↩️ Quickbacks", data["quickbacks"], "Quickbacks")

    lines += ["## 📊 Worst pages overall", ""]
    lines += ["| Page | Score | Rate/100 | Sessions |", "| --- | ---: | ---: | ---: |"]
    for r in data["worst_pages"]:
        lines.append(f"| `{r['label']}` | {r['score']:.0f} | {r['rate_per_100']} | {int(r['metrics'].get('sessions', 0))} |")
    lines.append("")

    if data["dashboard_url"]:
        lines += ["---", f"Review recordings in Clarity: {data['dashboard_url']}"]
    return "\n".join(lines)


def render_html(data: dict) -> str:
    env = Environment(loader=FileSystemLoader(_TEMPLATES),
                      autoescape=select_autoescape(["html"]))
    return env.get_template("report.html.j2").render(**data)


def write_reports(reports_dir, data: dict) -> tuple[Path, Path]:
    Path(reports_dir).mkdir(parents=True, exist_ok=True)
    md_path = Path(reports_dir) / f"{data['date']}-clarity-triage.md"
    html_path = Path(reports_dir) / f"{data['date']}-clarity-triage.html"
    md_path.write_text(render_markdown(data), encoding="utf-8")
    html_path.write_text(render_html(data), encoding="utf-8")
    return md_path, html_path
