# tests/test_scoring.py
from clarity_triage.analyze import score_page, rank_pages

WEIGHTS = {
    "script_errors": 5, "error_clicks": 4, "rage_clicks": 3,
    "dead_clicks": 2, "quickbacks": 1, "excessive_scroll": 0.5,
}


def test_score_page_weighted_sum():
    m = {"script_errors": 2, "error_clicks": 1, "rage_clicks": 0,
         "dead_clicks": 5, "quickbacks": 0, "excessive_scroll": 0, "sessions": 100}
    # 5*2 + 4*1 + 2*5 = 24
    assert score_page(m, WEIGHTS) == 24.0


def test_rank_pages_sorts_descending_and_computes_rate():
    metrics = {
        ("/a",): {"script_errors": 0, "error_clicks": 0, "rage_clicks": 0,
                  "dead_clicks": 1, "quickbacks": 0, "excessive_scroll": 0, "sessions": 100},
        ("/b",): {"script_errors": 10, "error_clicks": 0, "rage_clicks": 0,
                  "dead_clicks": 0, "quickbacks": 0, "excessive_scroll": 0, "sessions": 100},
    }
    ranked = rank_pages(metrics, WEIGHTS)
    assert ranked[0]["key"] == ("/b",)        # higher score first
    assert ranked[0]["score"] == 50.0
    assert ranked[1]["rate_per_100"] == 2.0   # /a: score 2 over 100 sessions -> 2.0
