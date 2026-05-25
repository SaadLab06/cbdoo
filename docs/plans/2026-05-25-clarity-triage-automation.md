# Clarity Triage Automation Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build a Python automation that pulls Microsoft Clarity Data Export API metrics daily, stores snapshots, detects spikes/new JS errors, and writes a prioritized Markdown+HTML triage report pointing the user to the pages/segments to review in Clarity.

**Architecture:** A small Python package (`clarity_triage`) of pure, testable functions (config → fetch → normalize → score → detect anomalies → render) orchestrated by `main.py`. Raw API responses are persisted as daily JSON snapshots so historical baselines can be computed despite the API's 1–3 day retention. Windows Task Scheduler runs it daily. A captured real-response fixture enables full offline development without burning the 10-requests/day quota.

**Tech Stack:** Python 3.11+ (stdlib `tomllib`), `requests`, `jinja2`, `python-dotenv`; `pytest` for tests. PowerShell scripts for scheduling.

**Design reference:** `docs/plans/2026-05-25-clarity-triage-automation-design.md`

**Key external facts (verified):**
- Endpoint: `GET https://www.clarity.ms/export-data/api/v1/project-live-insights`
- Auth header: `Authorization: Bearer <token>`
- Params: `numOfDays` (1|2|3), `dimension1|2|3` ∈ {Browser, Device, Country/Region, OS, Source, Medium, Campaign, Channel, URL}
- Response: JSON array of `{"metricName": "...", "information": [ {row}, ... ]}`. Numeric values come back as **strings**. Traffic rows use fields like `totalSessionCount`, `totalBotSessionCount`, `distantUserCount`, `PagesPerSessionPercentage` + the dimension column(s).
- Limits: **10 requests/project/day**, data for **last 1–3 days only**, **1000-row** cap, no pagination.

> ⚠️ **Field-name uncertainty:** The exact `metricName` strings and per-row value field names for the frustration metrics (dead/rage/quickback/excessive-scroll/script-error/error-click) are **not fully documented**. Task 3 captures ONE real response into a fixture; Task 4 instructs you to read that fixture and adjust the `METRIC_ALIASES` / value-extraction constants to match reality. Until then, code is written defensively.

---

## Task 0: Verify prerequisites

**Step 1: Confirm Python 3.11+ is available**

Run: `python --version`
Expected: `Python 3.11.x` or higher. If lower than 3.11, install 3.11+ first (the plan relies on stdlib `tomllib`).

**Step 2: Confirm git is available**

Run: `git --version`
Expected: a version string. If missing, install Git for Windows.

No commit for this task.

---

## Task 1: Project scaffold, venv, dependencies, git, secrets

**Files:**
- Create: `E:\saad\cbdoo\.gitignore`
- Create: `E:\saad\cbdoo\requirements.txt`
- Create: `E:\saad\cbdoo\config.toml`
- Create: `E:\saad\cbdoo\.env.example`
- Create: `E:\saad\cbdoo\.env` (real token — gitignored)
- Create: `E:\saad\cbdoo\clarity_triage\__init__.py`
- Create: `E:\saad\cbdoo\tests\__init__.py`
- Create dirs: `data\snapshots\`, `data\fixtures\`, `data\logs\`, `reports\`, `clarity_triage\templates\`

**Step 1: Create directory structure**

Run (PowerShell):
```powershell
cd E:\saad\cbdoo
New-Item -ItemType Directory -Force clarity_triage\templates, tests, data\snapshots, data\fixtures, data\logs, reports | Out-Null
New-Item -ItemType File -Force clarity_triage\__init__.py, tests\__init__.py | Out-Null
```

**Step 2: Write `.gitignore`**

```gitignore
.venv/
__pycache__/
*.pyc
.env
data/snapshots/
data/logs/
reports/
.pytest_cache/
```

**Step 3: Write `requirements.txt`**

```
requests>=2.31
jinja2>=3.1
python-dotenv>=1.0
pytest>=8.0
```

**Step 4: Write `config.toml`**

```toml
[clarity]
num_days = 1
# Each inner list is one API request's dimensions (max 3 each). Keep total requests <= 10/day.
dimension_sets = [
  ["URL"],
  ["URL", "Device"],
  ["Browser", "OS"],
]
# Paste your Clarity project dashboard URL here for deep links, e.g.
# https://clarity.microsoft.com/projects/view/<projectId>/dashboard
dashboard_url = ""

[weights]
script_errors = 5
error_clicks = 4
rage_clicks = 3
dead_clicks = 2
quickbacks = 1
excessive_scroll = 0.5

[anomaly]
baseline_days = 7
spike_multiplier = 3.0
spike_floor = 5

[report]
top_n = 15
```

**Step 5: Write `.env.example`**

```
CLARITY_TOKEN=your-clarity-data-export-jwt-here
```

**Step 6: Write `.env` with the real token**

Copy the token from the project memory file
`C:\Users\LENOVO\.claude\projects\E--saad-cbdoo\memory\clarity-api-token.md`
into `.env` as:
```
CLARITY_TOKEN=eyJhbGciOiJSUzI1NiIsImtpZCI6...<full token>
```

**Step 7: Create venv and install deps**

Run (PowerShell):
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```
Expected: installs without error.

**Step 8: Init git and commit scaffold**

```bash
git init
git add .gitignore requirements.txt config.toml .env.example clarity_triage tests
git commit -m "chore: scaffold clarity_triage project"
```
Verify `.env` is NOT staged (it must be gitignored). Run `git status` and confirm `.env` is untracked/ignored.

---

## Task 2: Config loader

**Files:**
- Create: `clarity_triage\config.py`
- Test: `tests\test_config.py`

**Step 1: Write the failing test**

```python
# tests/test_config.py
from pathlib import Path
import textwrap
from clarity_triage.config import load_config


def test_load_config_reads_toml_and_token(tmp_path, monkeypatch):
    cfg_file = tmp_path / "config.toml"
    cfg_file.write_text(textwrap.dedent("""
        [clarity]
        num_days = 2
        dimension_sets = [["URL"], ["Browser", "OS"]]
        dashboard_url = "https://clarity.microsoft.com/projects/view/abc/dashboard"
        [weights]
        script_errors = 5
        error_clicks = 4
        rage_clicks = 3
        dead_clicks = 2
        quickbacks = 1
        excessive_scroll = 0.5
        [anomaly]
        baseline_days = 7
        spike_multiplier = 3.0
        spike_floor = 5
        [report]
        top_n = 10
    """))
    monkeypatch.setenv("CLARITY_TOKEN", "test-token")

    cfg = load_config(cfg_file)

    assert cfg.token == "test-token"
    assert cfg.num_days == 2
    assert cfg.dimension_sets == [["URL"], ["Browser", "OS"]]
    assert cfg.weights["script_errors"] == 5
    assert cfg.spike_multiplier == 3.0
    assert cfg.top_n == 10


def test_load_config_missing_token_raises(tmp_path, monkeypatch):
    cfg_file = tmp_path / "config.toml"
    cfg_file.write_text("[clarity]\nnum_days = 1\ndimension_sets = [[\"URL\"]]\ndashboard_url = \"\"\n[weights]\n[anomaly]\n[report]\n")
    monkeypatch.delenv("CLARITY_TOKEN", raising=False)
    import pytest
    with pytest.raises(ValueError):
        load_config(cfg_file)
```

**Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_config.py -v`
Expected: FAIL (ModuleNotFoundError: clarity_triage.config).

**Step 3: Write minimal implementation**

```python
# clarity_triage/config.py
import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv


@dataclass
class Config:
    token: str
    num_days: int
    dimension_sets: list[list[str]]
    dashboard_url: str
    weights: dict[str, float]
    baseline_days: int
    spike_multiplier: float
    spike_floor: float
    top_n: int


def load_config(config_path: str | Path = "config.toml") -> Config:
    load_dotenv()  # loads .env from cwd if present
    token = os.environ.get("CLARITY_TOKEN", "").strip()
    if not token:
        raise ValueError("CLARITY_TOKEN is not set (check your .env file)")

    with open(config_path, "rb") as f:
        data = tomllib.load(f)

    clarity = data.get("clarity", {})
    weights = data.get("weights", {})
    anomaly = data.get("anomaly", {})
    report = data.get("report", {})

    return Config(
        token=token,
        num_days=int(clarity.get("num_days", 1)),
        dimension_sets=[list(d) for d in clarity.get("dimension_sets", [["URL"]])],
        dashboard_url=clarity.get("dashboard_url", ""),
        weights={
            "script_errors": float(weights.get("script_errors", 5)),
            "error_clicks": float(weights.get("error_clicks", 4)),
            "rage_clicks": float(weights.get("rage_clicks", 3)),
            "dead_clicks": float(weights.get("dead_clicks", 2)),
            "quickbacks": float(weights.get("quickbacks", 1)),
            "excessive_scroll": float(weights.get("excessive_scroll", 0.5)),
        },
        baseline_days=int(anomaly.get("baseline_days", 7)),
        spike_multiplier=float(anomaly.get("spike_multiplier", 3.0)),
        spike_floor=float(anomaly.get("spike_floor", 5)),
        top_n=int(report.get("top_n", 15)),
    )
```

**Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_config.py -v`
Expected: 2 passed.

**Step 5: Commit**

```bash
git add clarity_triage/config.py tests/test_config.py
git commit -m "feat: config loader for clarity_triage"
```

---

## Task 3: API client + capture a real fixture

**Files:**
- Create: `clarity_triage\clarity_api.py`
- Test: `tests\test_clarity_api.py`

**Step 1: Write the failing test (error handling, mocked — no real call)**

```python
# tests/test_clarity_api.py
import pytest
from unittest.mock import MagicMock
from clarity_triage.clarity_api import (
    fetch_insights, RateLimitError, AuthError, ClarityAPIError,
)


def _resp(status, json_data=None):
    m = MagicMock()
    m.status_code = status
    m.json.return_value = json_data or []
    return m


def test_fetch_insights_success():
    session = MagicMock()
    session.get.return_value = _resp(200, [{"metricName": "Traffic", "information": []}])
    data = fetch_insights("tok", 1, ["URL"], session=session, max_retries=1)
    assert data == [{"metricName": "Traffic", "information": []}]
    # Verify params + auth header were sent correctly
    _, kwargs = session.get.call_args
    assert kwargs["params"]["numOfDays"] == 1
    assert kwargs["params"]["dimension1"] == "URL"
    assert kwargs["headers"]["Authorization"] == "Bearer tok"


def test_fetch_insights_401_raises_auth():
    session = MagicMock()
    session.get.return_value = _resp(401)
    with pytest.raises(AuthError):
        fetch_insights("tok", 1, ["URL"], session=session, max_retries=1)


def test_fetch_insights_429_raises_ratelimit():
    session = MagicMock()
    session.get.return_value = _resp(429)
    with pytest.raises(RateLimitError):
        fetch_insights("tok", 1, ["URL"], session=session, max_retries=1)
```

**Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_clarity_api.py -v`
Expected: FAIL (module not found).

**Step 3: Write minimal implementation**

```python
# clarity_triage/clarity_api.py
import time
import requests

API_URL = "https://www.clarity.ms/export-data/api/v1/project-live-insights"


class ClarityAPIError(Exception):
    pass


class AuthError(ClarityAPIError):
    pass


class RateLimitError(ClarityAPIError):
    pass


def fetch_insights(token, num_days, dimensions, *, session=None, max_retries=3, timeout=30):
    """Fetch one insights request. `dimensions` is a list of up to 3 dimension names."""
    session = session or requests.Session()
    params = {"numOfDays": num_days}
    for i, dim in enumerate(dimensions[:3], start=1):
        params[f"dimension{i}"] = dim
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    last_exc = None
    for attempt in range(max_retries):
        try:
            resp = session.get(API_URL, params=params, headers=headers, timeout=timeout)
        except requests.RequestException as e:
            last_exc = e
            time.sleep(2 ** attempt)
            continue

        if resp.status_code == 200:
            return resp.json()
        if resp.status_code in (401, 403):
            raise AuthError(f"Auth failed ({resp.status_code}): token missing/invalid/expired")
        if resp.status_code == 429:
            raise RateLimitError("Exceeded Clarity daily request limit (10/day)")
        if resp.status_code == 400:
            raise ClarityAPIError(f"Bad request (400): check dimensions/params {params}")
        last_exc = ClarityAPIError(f"Unexpected status {resp.status_code}")
        time.sleep(2 ** attempt)

    raise last_exc or ClarityAPIError("Request failed")
```

**Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_clarity_api.py -v`
Expected: 3 passed.

**Step 5: Capture ONE real response into a fixture (spends 1 of 10 daily requests)**

Run this throwaway one-liner from the project root (venv active):
```powershell
.venv\Scripts\Activate.ps1
python -c "import json; from clarity_triage.config import load_config; from clarity_triage.clarity_api import fetch_insights; c=load_config(); d=fetch_insights(c.token,1,['URL']); open('data/fixtures/sample_response.json','w',encoding='utf-8').write(json.dumps(d,indent=2))"
```
Expected: `data/fixtures/sample_response.json` now contains a real API response.

**Step 6: Inspect the fixture and record the real field names**

Open `data/fixtures/sample_response.json`. Note:
- The exact `metricName` strings present (e.g. is it `"DeadClickCount"` or `"Dead Click Count"`?).
- For each frustration metric block, the exact numeric value field name inside each `information` row.
- The dimension column name for URL rows.

You will use these in Task 4. The fixture is committed so unit tests and offline dev work without the API.

**Step 7: Commit (client + fixture)**

```bash
git add clarity_triage/clarity_api.py tests/test_clarity_api.py data/fixtures/sample_response.json -f
git commit -m "feat: clarity api client + captured real-response fixture"
```
(Note: `-f` forces the fixture in despite `data/` being gitignored — the fixture is the one data file we DO want tracked.)

---

## Task 4: Response normalizer

Converts the raw `[{metricName, information[...]}]` structure into a flat dict keyed by dimension tuple, with normalized numeric metrics.

**Files:**
- Create: `clarity_triage\normalize.py`
- Test: `tests\test_normalize.py`

**Step 1: Write the failing test**

```python
# tests/test_normalize.py
from clarity_triage.normalize import normalize, to_number


def test_to_number_handles_strings_and_none():
    assert to_number("123") == 123.0
    assert to_number(45) == 45.0
    assert to_number(None) == 0.0
    assert to_number("") == 0.0


def test_normalize_joins_metrics_by_url():
    raw = [
        {"metricName": "Traffic", "information": [
            {"URL": "/checkout", "totalSessionCount": "100"},
            {"URL": "/home", "totalSessionCount": "500"},
        ]},
        {"metricName": "DeadClickCount", "information": [
            {"URL": "/checkout", "deadClickCount": "30"},
        ]},
        {"metricName": "ScriptErrorCount", "information": [
            {"URL": "/checkout", "scriptErrorCount": "7"},
        ]},
    ]
    result = normalize(raw, ["URL"])

    assert result[("/checkout",)]["sessions"] == 100.0
    assert result[("/checkout",)]["dead_clicks"] == 30.0
    assert result[("/checkout",)]["script_errors"] == 7.0
    # Missing metrics default to 0
    assert result[("/home",)]["dead_clicks"] == 0.0
    assert result[("/home",)]["sessions"] == 500.0
```

**Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_normalize.py -v`
Expected: FAIL (module not found).

**Step 3: Write minimal implementation**

```python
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
    """Pick the metric value from a row: the numeric field that isn't a dimension."""
    dim_lower = {d.lower() for d in dimensions}
    for k, v in row.items():
        if k.lower() in dim_lower:
            continue
        lk = _key(k)
        if "count" in lk or "scroll" in lk or "click" in lk:
            return to_number(v)
    # Fallback: first non-dimension numeric-looking value
    for k, v in row.items():
        if k.lower() in dim_lower:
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
                metrics["sessions"] = to_number(
                    row.get("totalSessionCount") or row.get("totalSessionCount".lower())
                )
            elif name in METRIC_ALIASES:
                metrics[METRIC_ALIASES[name]] = _extract_value(row, dimensions)
    return result
```

**Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_normalize.py -v`
Expected: 2 passed.

**Step 5: Validate against the real fixture (manual)**

Run:
```powershell
python -c "import json; from clarity_triage.normalize import normalize; raw=json.load(open('data/fixtures/sample_response.json',encoding='utf-8')); n=normalize(raw,['URL']); import pprint; pprint.pprint(list(n.items())[:5])"
```
Confirm sessions and at least one frustration metric are non-zero for busy pages. If everything is 0, the `metricName`/value field names differ — update `METRIC_ALIASES` and/or `_extract_value` and the Step 1 test to match the fixture, then re-run.

**Step 6: Commit**

```bash
git add clarity_triage/normalize.py tests/test_normalize.py
git commit -m "feat: normalize clarity responses into per-dimension metrics"
```

---

## Task 5: Severity scoring

**Files:**
- Create: `clarity_triage\analyze.py`
- Test: `tests\test_scoring.py`

**Step 1: Write the failing test**

```python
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
```

**Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_scoring.py -v`
Expected: FAIL (module not found).

**Step 3: Write minimal implementation**

```python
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
```

**Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_scoring.py -v`
Expected: 2 passed.

**Step 5: Commit**

```bash
git add clarity_triage/analyze.py tests/test_scoring.py
git commit -m "feat: severity scoring and page ranking"
```

---

## Task 6: Snapshot storage + baseline loading

**Files:**
- Create: `clarity_triage\storage.py`
- Test: `tests\test_storage.py`

**Step 1: Write the failing test**

```python
# tests/test_storage.py
import json
from datetime import date
from clarity_triage.storage import save_snapshot, load_baseline


def test_save_and_load_baseline(tmp_path):
    raw_a = [{"metricName": "Traffic", "information": [{"URL": "/x", "totalSessionCount": "10"}]}]
    save_snapshot(tmp_path, date(2026, 5, 20), raw_a)
    save_snapshot(tmp_path, date(2026, 5, 21), raw_a)

    # Baseline before 2026-05-25, last 7 days, dimension URL
    baseline = load_baseline(tmp_path, before=date(2026, 5, 25), days=7, dimensions=["URL"])
    assert len(baseline) == 2
    assert baseline[0][("/x",)]["sessions"] == 10.0


def test_load_baseline_excludes_today_and_old(tmp_path):
    raw = [{"metricName": "Traffic", "information": [{"URL": "/x", "totalSessionCount": "1"}]}]
    save_snapshot(tmp_path, date(2026, 5, 25), raw)   # today -> excluded
    save_snapshot(tmp_path, date(2026, 1, 1), raw)    # too old -> excluded
    baseline = load_baseline(tmp_path, before=date(2026, 5, 25), days=7, dimensions=["URL"])
    assert baseline == []
```

**Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_storage.py -v`
Expected: FAIL (module not found).

**Step 3: Write minimal implementation**

```python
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
```

**Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_storage.py -v`
Expected: 2 passed.

**Step 5: Commit**

```bash
git add clarity_triage/storage.py tests/test_storage.py
git commit -m "feat: snapshot storage and baseline loading"
```

---

## Task 7: Anomaly detection (spikes + new errors)

**Files:**
- Modify: `clarity_triage\analyze.py`
- Test: `tests\test_anomaly.py`

**Step 1: Write the failing test**

```python
# tests/test_anomaly.py
from clarity_triage.analyze import detect_anomalies


def _metrics(**kw):
    base = {"sessions": 100, "dead_clicks": 0, "rage_clicks": 0, "quickbacks": 0,
            "excessive_scroll": 0, "script_errors": 0, "error_clicks": 0}
    base.update(kw)
    return base


def test_spike_detected_above_multiplier_and_floor():
    today = {("/checkout",): _metrics(rage_clicks=40)}
    baseline = [
        {("/checkout",): _metrics(rage_clicks=10)},
        {("/checkout",): _metrics(rage_clicks=10)},
    ]
    spikes = detect_anomalies(today, baseline, spike_multiplier=3.0, spike_floor=5)["spikes"]
    assert any(s["key"] == ("/checkout",) and s["metric"] == "rage_clicks" for s in spikes)


def test_no_spike_below_floor():
    today = {("/x",): _metrics(rage_clicks=4)}        # below floor of 5
    baseline = [{("/x",): _metrics(rage_clicks=0)}]
    spikes = detect_anomalies(today, baseline, spike_multiplier=3.0, spike_floor=5)["spikes"]
    assert spikes == []


def test_new_error_flagged_when_absent_in_baseline():
    today = {("/new",): _metrics(script_errors=12)}
    baseline = [{("/old",): _metrics(script_errors=3)}]
    new_errors = detect_anomalies(today, baseline, spike_multiplier=3.0, spike_floor=5)["new_errors"]
    assert any(e["key"] == ("/new",) for e in new_errors)


def test_empty_baseline_returns_no_anomalies():
    today = {("/x",): _metrics(script_errors=99)}
    result = detect_anomalies(today, [], spike_multiplier=3.0, spike_floor=5)
    assert result["spikes"] == [] and result["new_errors"] == []
    assert result["has_baseline"] is False
```

**Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_anomaly.py -v`
Expected: FAIL (detect_anomalies not defined).

**Step 3: Add implementation to `analyze.py`**

```python
# append to clarity_triage/analyze.py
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
```

**Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_anomaly.py -v`
Expected: 4 passed.

**Step 5: Commit**

```bash
git add clarity_triage/analyze.py tests/test_anomaly.py
git commit -m "feat: anomaly detection for spikes and new script errors"
```

---

## Task 8: Report rendering (Markdown + HTML)

**Files:**
- Create: `clarity_triage\report.py`
- Create: `clarity_triage\templates\report.html.j2`
- Test: `tests\test_report.py`

**Step 1: Write the failing test**

```python
# tests/test_report.py
from datetime import date
from clarity_triage.report import build_report_data, render_markdown


def _sample_context():
    weights = {"script_errors": 5, "error_clicks": 4, "rage_clicks": 3,
               "dead_clicks": 2, "quickbacks": 1, "excessive_scroll": 0.5}
    metrics_by_url = {
        ("/checkout",): {"sessions": 200, "script_errors": 8, "error_clicks": 0,
                         "rage_clicks": 12, "dead_clicks": 3, "quickbacks": 1, "excessive_scroll": 0},
        ("/home",): {"sessions": 1000, "script_errors": 0, "error_clicks": 0,
                     "rage_clicks": 1, "dead_clicks": 0, "quickbacks": 0, "excessive_scroll": 0},
    }
    anomalies = {"spikes": [{"key": ("/checkout",), "metric": "rage_clicks",
                             "current": 12, "baseline": 3}],
                 "new_errors": [{"key": ("/checkout",), "script_errors": 8}],
                 "has_baseline": True}
    return metrics_by_url, weights, anomalies


def test_build_report_data_ranks_and_keeps_anomalies():
    metrics_by_url, weights, anomalies = _sample_context()
    data = build_report_data(date(2026, 5, 25), metrics_by_url, weights, anomalies,
                             dashboard_url="https://clarity.microsoft.com/x", top_n=5)
    assert data["date"] == "2026-05-25"
    assert data["worst_pages"][0]["key"] == ("/checkout",)
    assert data["anomalies"]["has_baseline"] is True
    assert data["total_sessions"] == 1200


def test_render_markdown_contains_key_sections():
    metrics_by_url, weights, anomalies = _sample_context()
    data = build_report_data(date(2026, 5, 25), metrics_by_url, weights, anomalies,
                             dashboard_url="https://clarity.microsoft.com/x", top_n=5)
    md = render_markdown(data)
    assert "# Clarity Triage" in md
    assert "/checkout" in md
    assert "What changed" in md
    assert "Script errors" in md
```

**Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_report.py -v`
Expected: FAIL (module not found).

**Step 3: Write minimal implementation**

```python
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
```

**Step 4: Create the HTML template**

```jinja
{# clarity_triage/templates/report.html.j2 #}
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Clarity Triage — {{ date }}</title>
<style>
  body { font-family: system-ui, sans-serif; max-width: 900px; margin: 2rem auto; padding: 0 1rem; color: #1a1a1a; }
  h1 { border-bottom: 2px solid #eee; padding-bottom: .3rem; }
  h2 { margin-top: 2rem; }
  table { border-collapse: collapse; width: 100%; margin: .5rem 0; }
  th, td { border: 1px solid #ddd; padding: .4rem .6rem; text-align: left; }
  th { background: #f5f5f5; }
  td.num, th.num { text-align: right; }
  .badge-new { background: #d32f2f; color: #fff; border-radius: 4px; padding: 0 .4rem; font-size: .8rem; }
  .spike { color: #b26a00; }
  .muted { color: #777; font-style: italic; }
  code { background: #f3f3f3; padding: .1rem .3rem; border-radius: 3px; }
</style>
</head>
<body>
  <h1>Clarity Triage — {{ date }}</h1>
  <p><strong>Total sessions:</strong> {{ total_sessions }}</p>

  <h2>🔴 What changed</h2>
  {% if not anomalies.has_baseline %}
    <p class="muted">No baseline yet — anomaly detection activates after a few daily runs.</p>
  {% elif not anomalies.spikes and not anomalies.new_errors %}
    <p class="muted">No spikes or new script errors vs. baseline. 🎉</p>
  {% else %}
    <ul>
      {% for e in anomalies.new_errors %}
        <li><span class="badge-new">NEW</span> script errors on <code>{{ e.label }}</code> — {{ e.script_errors|int }}</li>
      {% endfor %}
      {% for s in anomalies.spikes %}
        <li class="spike">📈 {{ s.metric }} spike on <code>{{ s.label }}</code> — {{ s.current|int }} (baseline {{ s.baseline }})</li>
      {% endfor %}
    </ul>
  {% endif %}

  {% macro mtable(title, rows, vlabel) %}
    <h2>{{ title }}</h2>
    {% if not rows %}<p class="muted">None.</p>{% else %}
    <table><thead><tr><th>Page</th><th class="num">{{ vlabel }}</th><th class="num">Sessions</th></tr></thead>
    <tbody>
    {% for r in rows %}<tr><td><code>{{ r.label }}</code></td><td class="num">{{ r.value|int }}</td><td class="num">{{ r.sessions|int }}</td></tr>{% endfor %}
    </tbody></table>
    {% endif %}
  {% endmacro %}

  {{ mtable("🐞 Script errors", script_errors, "Errors") }}
  {{ mtable("😡 Rage clicks", rage_clicks, "Rage") }}
  {{ mtable("👆 Dead clicks", dead_clicks, "Dead") }}
  {{ mtable("↩️ Quickbacks", quickbacks, "Quickbacks") }}

  <h2>📊 Worst pages overall</h2>
  <table><thead><tr><th>Page</th><th class="num">Score</th><th class="num">Rate/100</th><th class="num">Sessions</th></tr></thead>
  <tbody>
  {% for r in worst_pages %}<tr><td><code>{{ r.label }}</code></td><td class="num">{{ "%.0f"|format(r.score) }}</td><td class="num">{{ r.rate_per_100 }}</td><td class="num">{{ r.metrics.sessions|int }}</td></tr>{% endfor %}
  </tbody></table>

  {% if dashboard_url %}<hr><p>Review recordings in <a href="{{ dashboard_url }}">Clarity</a>.</p>{% endif %}
</body>
</html>
```

**Step 5: Run test to verify it passes**

Run: `python -m pytest tests/test_report.py -v`
Expected: 2 passed.

**Step 6: Commit**

```bash
git add clarity_triage/report.py clarity_triage/templates/report.html.j2 tests/test_report.py
git commit -m "feat: markdown + html triage report rendering"
```

---

## Task 9: Orchestrator (`main.py`)

Wires everything; supports `--use-fixture` (no quota) and `--capture-fixture`.

**Files:**
- Create: `clarity_triage\main.py`
- Test: `tests\test_main_fixture.py`

**Step 1: Write the failing test (fixture-mode end-to-end, no network)**

```python
# tests/test_main_fixture.py
import json
from pathlib import Path
from clarity_triage.main import run


def test_run_with_fixture_writes_report(tmp_path, monkeypatch):
    # Minimal fixture
    fixture = [{"metricName": "Traffic", "information": [{"URL": "/x", "totalSessionCount": "50"}]},
               {"metricName": "ScriptErrorCount", "information": [{"URL": "/x", "scriptErrorCount": "9"}]}]
    fixtures_dir = tmp_path / "data" / "fixtures"
    fixtures_dir.mkdir(parents=True)
    (fixtures_dir / "sample_response.json").write_text(json.dumps(fixture), encoding="utf-8")

    monkeypatch.setenv("CLARITY_TOKEN", "x")
    cfg_file = tmp_path / "config.toml"
    cfg_file.write_text(
        '[clarity]\nnum_days=1\ndimension_sets=[["URL"]]\ndashboard_url=""\n'
        '[weights]\n[anomaly]\n[report]\ntop_n=5\n'
    )

    md, html = run(use_fixture=True, base_dir=tmp_path, config_path=cfg_file)

    assert Path(md).exists() and Path(html).exists()
    assert "/x" in Path(md).read_text(encoding="utf-8")
```

**Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_main_fixture.py -v`
Expected: FAIL (module not found).

**Step 3: Write minimal implementation**

```python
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


def run(*, use_fixture=False, base_dir=".", config_path="config.toml"):
    base = Path(base_dir)
    cfg = load_config(config_path)
    run_date = date.today()
    primary_dims = cfg.dimension_sets[0] if cfg.dimension_sets else ["URL"]

    # 1. Acquire raw data
    if use_fixture:
        fixture = base / "data" / "fixtures" / "sample_response.json"
        raw = json.loads(fixture.read_text(encoding="utf-8"))
        _log(base, "Loaded fixture (no API call).")
    else:
        # Fetch primary request; merge any extra dimension sets into one combined list.
        raw = []
        for dims in cfg.dimension_sets:
            raw.extend(fetch_insights(cfg.token, cfg.num_days, dims))
        # 2. Persist snapshot FIRST (before analysis), so data is never lost.
        save_snapshot(base / "data" / "snapshots", run_date, raw)
        _log(base, f"Fetched {len(cfg.dimension_sets)} request(s), snapshot saved.")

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
    args = p.parse_args(argv)
    try:
        if args.capture_fixture:
            capture_fixture()
        else:
            run(use_fixture=args.use_fixture)
    except ClarityAPIError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
```

**Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_main_fixture.py -v`
Expected: 1 passed.

**Step 5: Full offline smoke test against the REAL captured fixture**

Run:
```powershell
python -m clarity_triage.main --use-fixture
```
Expected: writes `reports/<today>-clarity-triage.md` and `.html`. Open the HTML in a browser and sanity-check the tables. If metric tables are empty but the fixture has data, revisit `METRIC_ALIASES` in `normalize.py` (Task 4 Step 5).

**Step 6: Commit**

```bash
git add clarity_triage/main.py tests/test_main_fixture.py
git commit -m "feat: orchestrator with fixture and capture modes"
```

---

## Task 10: Windows Task Scheduler wrappers

**Files:**
- Create: `run_daily.ps1`
- Create: `setup_task.ps1`

**Step 1: Write `run_daily.ps1`**

```powershell
# run_daily.ps1 — activates venv and runs the triage automation
$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot
& "$PSScriptRoot\.venv\Scripts\python.exe" -m clarity_triage.main
```

**Step 2: Write `setup_task.ps1`**

```powershell
# setup_task.ps1 — registers a daily Windows Scheduled Task (run only when logged on)
$taskName = "ClarityTriage-cbdoo"
$script   = Join-Path $PSScriptRoot "run_daily.ps1"
$action   = New-ScheduledTaskAction -Execute "powershell.exe" `
            -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$script`""
$trigger  = New-ScheduledTaskTrigger -Daily -At 9:00AM
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -DontStopOnIdleEnd

Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger `
  -Settings $settings -Description "Daily Microsoft Clarity triage report for cbdoo" -Force

Write-Host "Registered scheduled task '$taskName' (daily 9:00 AM)."
```

**Step 3: Manual verification**

Run:
```powershell
powershell -ExecutionPolicy Bypass -File .\setup_task.ps1
Get-ScheduledTask -TaskName "ClarityTriage-cbdoo"
```
Expected: task listed with `State Ready`. Then test it end-to-end (this spends real API requests):
```powershell
Start-ScheduledTask -TaskName "ClarityTriage-cbdoo"
```
Check `data/logs/run.log` and that a fresh report appeared in `reports/`.

**Step 4: Commit**

```bash
git add run_daily.ps1 setup_task.ps1
git commit -m "feat: windows task scheduler setup scripts"
```

---

## Task 11: README + first real run

**Files:**
- Create: `README.md`

**Step 1: Write `README.md`**

````markdown
# Clarity Triage (cbdoo)

Daily Microsoft Clarity triage: pulls Data Export API metrics, stores snapshots,
detects spikes / new JS errors, and writes a prioritized Markdown + HTML report
telling you which pages and segments to review in Clarity.

## Setup
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env   # then paste your CLARITY_TOKEN
```
Edit `config.toml` — set `dashboard_url` to your Clarity project URL and tune weights/thresholds.

## Usage
```powershell
python -m clarity_triage.main --use-fixture     # offline dev/test, no quota used
python -m clarity_triage.main --capture-fixture # one real call -> refresh fixture
python -m clarity_triage.main                    # real daily run (3 API requests)
```
Reports land in `reports/`. Raw history accumulates in `data/snapshots/`.

## Schedule (daily)
```powershell
powershell -ExecutionPolicy Bypass -File .\setup_task.ps1
```

## Constraints
- Clarity API: 10 requests/project/day, last 1–3 days only, 1000-row cap.
- Anomaly detection needs a few days of snapshots before spikes/baselines appear.
- The API returns aggregated counts only (no recordings) — the report points you
  to the pages/segments to watch inside the Clarity dashboard.
````

**Step 2: Run the full test suite**

Run: `python -m pytest -v`
Expected: all tests pass.

**Step 3: First real run**

Run:
```powershell
python -m clarity_triage.main
```
Expected: 3 API requests spent, snapshot saved to `data/snapshots/<today>.json`, report in `reports/`. (No baseline yet — "What changed" will say so until ~2+ days of history exist.)

**Step 4: Commit**

```bash
git add README.md
git commit -m "docs: add README and finalize clarity_triage"
```

---

## Done criteria

- [ ] `python -m pytest -v` → all green
- [ ] `python -m clarity_triage.main --use-fixture` produces a sensible HTML report from real captured data
- [ ] Scheduled task `ClarityTriage-cbdoo` registered and runs successfully
- [ ] `.env` is gitignored; token is NOT in git history
- [ ] After a few daily runs, "What changed" shows spikes / new errors
```
