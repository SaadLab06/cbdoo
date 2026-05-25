# clarity_triage/normalize.py
"""Normalize Clarity API responses into {dim_tuple: {metric: value}}.

Field names verified against a real response (2026-05-25). Each frustration
metric block row carries:
  sessionsCount, sessionsWithMetricPercentage, sessionsWithoutMetricPercentage,
  pagesViews, subTotal, Url
where subTotal = sessions that experienced the metric and
sessionsWithMetricPercentage = % of that URL's sessions affected. The Traffic
block carries totalSessionCount per Url.
"""

METRIC_ALIASES = {
    "deadclickcount": "dead_clicks",
    "rageclickcount": "rage_clicks",
    "quickbackclick": "quickbacks",
    "excessivescroll": "excessive_scroll",
    "scripterrorcount": "script_errors",
    "errorclickcount": "error_clicks",
}

BASE_METRICS = [
    "dead_clicks", "rage_clicks", "quickbacks",
    "excessive_scroll", "script_errors", "error_clicks",
]
ALL_METRICS = ["sessions"] + BASE_METRICS


def _key(s) -> str:
    return "".join(str(s).lower().split()).replace("_", "")


def to_number(x) -> float:
    if x is None:
        return 0.0
    try:
        return float(str(x).replace(",", "").strip() or 0)
    except (ValueError, TypeError):
        return 0.0


def _get_ci(row: dict, key: str):
    key_l = key.lower()
    for k, v in row.items():
        if k.lower() == key_l:
            return v
    return None


def _dim_value(row: dict, dimension: str):
    v = _get_ci(row, dimension)
    return None if v is None else str(v)


def _empty_metrics() -> dict:
    d = {m: 0.0 for m in ALL_METRICS}
    for m in BASE_METRICS:
        d[f"{m}_pct"] = 0.0
    return d


def normalize(raw: list, dimensions: list[str]) -> dict:
    result: dict[tuple, dict] = {}

    def ensure(key):
        if key not in result:
            result[key] = _empty_metrics()
        return result[key]

    for block in raw or []:
        name = _key(block.get("metricName", ""))
        rows = block.get("information") or []
        for row in rows:
            key_parts = tuple(_dim_value(row, d) for d in dimensions)
            if any(p is None for p in key_parts):
                continue
            metrics = ensure(key_parts)
            if name == "traffic":
                metrics["sessions"] = to_number(_get_ci(row, "totalSessionCount"))
            elif name in METRIC_ALIASES:
                internal = METRIC_ALIASES[name]
                metrics[internal] = to_number(_get_ci(row, "subTotal"))
                metrics[f"{internal}_pct"] = to_number(_get_ci(row, "sessionsWithMetricPercentage"))
                if not metrics["sessions"]:
                    metrics["sessions"] = to_number(_get_ci(row, "sessionsCount"))
    return result
