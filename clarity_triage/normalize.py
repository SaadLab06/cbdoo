# clarity_triage/normalize.py
"""Normalize Clarity API responses into {dim_tuple: {metric: value}}.

NOTE: metricName strings and value-field names are matched loosely (lowercased,
stripped of spaces/underscores) because Clarity's exact casing is undocumented.
After capturing the real fixture (Task 3), verify METRIC_ALIASES below matches
the real metricName values and adjust if needed.
"""

# Map a normalized metricName -> internal metric key.
METRIC_ALIASES = {
    "deadclickcount": "dead_clicks",
    "deadclick": "dead_clicks",
    "rageclickcount": "rage_clicks",
    "rageclick": "rage_clicks",
    "quickbackclick": "quickbacks",
    "quickback": "quickbacks",
    "excessivescroll": "excessive_scroll",
    "scripterrorcount": "script_errors",
    "scripterror": "script_errors",
    "errorclickcount": "error_clicks",
    "errorclick": "error_clicks",
}

ALL_METRICS = [
    "sessions", "dead_clicks", "rage_clicks", "quickbacks",
    "excessive_scroll", "script_errors", "error_clicks",
]

# Fields that hold session/user counts — never treat as a behaviour metric value.
SESSION_FIELDS = {"totalsessioncount", "sessioncount", "sessions", "totalbotsessioncount", "distantusercount", "distinctusercount"}


def _get_ci(row: dict, key: str):
    key_l = key.lower()
    for k, v in row.items():
        if k.lower() == key_l:
            return v
    return None


def _key(s: str) -> str:
    return "".join(s.lower().split()).replace("_", "")


def to_number(x) -> float:
    if x is None:
        return 0.0
    try:
        return float(str(x).replace(",", "").strip() or 0)
    except (ValueError, TypeError):
        return 0.0


def _dim_value(row: dict, dimension: str) -> str | None:
    # Match dimension column case-insensitively (e.g. "URL", "Url").
    for k, v in row.items():
        if k.lower() == dimension.lower():
            return str(v)
    return None


def _extract_value(row: dict, dimensions: list[str]) -> float:
    """Pick the metric value from a row: the numeric field that isn't a dimension or session field."""
    dim_lower = {d.lower() for d in dimensions}
    for k, v in row.items():
        lk = _key(k)
        if k.lower() in dim_lower or lk in SESSION_FIELDS:
            continue
        if "count" in lk or "scroll" in lk or "click" in lk:
            return to_number(v)
    # Fallback: first non-dimension, non-session numeric-looking value
    for k, v in row.items():
        lk = _key(k)
        if k.lower() in dim_lower or lk in SESSION_FIELDS:
            continue
        n = to_number(v)
        if n:
            return n
    return 0.0


def _empty_metrics() -> dict:
    return {m: 0.0 for m in ALL_METRICS}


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
                metrics[METRIC_ALIASES[name]] = _extract_value(row, dimensions)
    return result
