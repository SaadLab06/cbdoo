# clarity_triage/analyze.py
SCORED_METRICS = ["script_errors", "error_clicks", "rage_clicks",
                  "dead_clicks", "quickbacks", "excessive_scroll"]


def score_page(metrics: dict, weights: dict) -> float:
    return float(sum(weights.get(m, 0) * metrics.get(m, 0) for m in SCORED_METRICS))


def rank_pages(metrics_by_key: dict, weights: dict) -> list[dict]:
    ranked = []
    for key, metrics in metrics_by_key.items():
        score = score_page(metrics, weights)
        sessions = metrics.get("sessions", 0) or 0
        rate = round(score / sessions * 100, 2) if sessions else 0.0
        ranked.append({"key": key, "score": score, "rate_per_100": rate, "metrics": metrics})
    ranked.sort(key=lambda r: r["score"], reverse=True)
    return ranked


from statistics import median

SPIKE_METRICS = ["script_errors", "error_clicks", "rage_clicks",
                 "dead_clicks", "quickbacks", "excessive_scroll"]


def detect_anomalies(today: dict, baseline: list[dict], *, spike_multiplier: float, spike_floor: float) -> dict:
    if not baseline:
        return {"spikes": [], "new_errors": [], "has_baseline": False}

    spikes = []
    for key, metrics in today.items():
        for m in SPIKE_METRICS:
            current = metrics.get(m, 0)
            if current < spike_floor:
                continue
            history = [snap[key][m] for snap in baseline if key in snap]
            base = median(history) if history else 0.0
            if current >= max(base * spike_multiplier, spike_floor):
                spikes.append({"key": key, "metric": m, "current": current,
                               "baseline": round(base, 2)})

    # NEW script errors: page with script errors today that had none across baseline
    new_errors = []
    for key, metrics in today.items():
        if metrics.get("script_errors", 0) <= 0:
            continue
        had_before = any(snap.get(key, {}).get("script_errors", 0) > 0 for snap in baseline)
        if not had_before:
            new_errors.append({"key": key, "script_errors": metrics["script_errors"]})

    spikes.sort(key=lambda s: s["current"], reverse=True)
    new_errors.sort(key=lambda e: e["script_errors"], reverse=True)
    return {"spikes": spikes, "new_errors": new_errors, "has_baseline": True}
