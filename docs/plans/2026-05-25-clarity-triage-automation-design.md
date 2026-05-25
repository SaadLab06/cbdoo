# Clarity Triage Automation — Design

**Date:** 2026-05-25
**Project:** cbdoo
**Status:** Approved (ready for implementation planning)

## Goal

A daily automation that consumes the **Microsoft Clarity Data Export API** to pinpoint *where* bugs and user frustration concentrate on the cbdoo website, then hands the user a prioritized triage report with deep links into Clarity to review the relevant recordings. Closest signals to "bugs": `Script Error Count` (JS errors) and `Error Click Count`; frustration signals: `Dead Click Count`, `Rage Click Count`, `Quickback Click`, `Excessive Scroll`.

## Hard constraints (from the Clarity Data Export API)

Source: https://learn.microsoft.com/en-us/clarity/setup-and-installation/clarity-data-export-api

- Endpoint: `GET https://www.clarity.ms/export-data/api/v1/project-live-insights`
- Auth: `Authorization: Bearer <token>` (JWT; token identifies the project — no separate project ID param).
- Params: `numOfDays` (1, 2, or 3) + `dimension1/2/3` from `{Browser, Device, Country/Region, OS, Source, Medium, Campaign, Channel, URL}`.
- Returns **aggregated counts only** (no session recordings/video). Metrics include `Dead Click Count`, `Rage Click Count`, `Quickback Click`, `Excessive Scroll`, `Script Error Count`, `Error Click Count`, plus `Traffic`, `Scroll Depth`, `Engagement Time`, `Popular Pages`.
- **10 requests per project per day.** Data limited to the **previous 1–3 days**. Max 3 dimensions/request. Response capped at **1,000 rows, no pagination.** UTC timezone.
- Errors: 401 (bad/expired token), 403 (not authorized), 400 (bad params), 429 (daily limit exceeded).

**Architectural consequence:** because the API only retains 1–3 days, the automation must run daily and **persist its own snapshots** to build the history that powers spike/regression detection.

## Chosen approach: B — Triage + anomaly detection

Daily severity-ranked report **plus** comparison against a rolling baseline from stored snapshots to flag spikes and brand-new script errors. Snapshots stored from day one so a charts/dashboard layer (approach C) can be added later without rework.

- Stack: **Python** (single package).
- Delivery: **Markdown + HTML report file** on disk.
- Scheduling: **Windows Task Scheduler**, daily 9:00 AM, run-only-when-logged-on (no stored password).

## Architecture & data flow

```
Task Scheduler (daily 9:00 AM)
  └─ run_daily.ps1  →  python -m clarity_triage.main
       1. Load config + token (.env)
       2. Fetch insights (3 requests, under 10/day cap)
       3. Save raw snapshot → data/snapshots/YYYY-MM-DD.json   (FIRST, before analysis)
       4. Load last 7 snapshots → baseline medians
       5. Analyze → severity scores, spikes, NEW script errors
       6. Render → reports/YYYY-MM-DD-clarity-triage.{md,html}
       7. Log run outcome
```

## API request budget (3 of 10/day)

| # | Request | Purpose |
|---|---------|---------|
| 1 | `numOfDays=1 & dimension1=URL` | Primary — all metrics per page |
| 2 | `numOfDays=1 & dimension1=URL & dimension2=Device` | Mobile-only breakage |
| 3 | `numOfDays=1 & dimension1=Browser & dimension2=OS` | Browser-specific JS bugs |

Dimensions and `numOfDays` are config-driven. High-cardinality cross-tabs are sorted by traffic; truncation at the 1,000-row cap is flagged in the report.

Parsing note: the API returns an array of `{metricName, information[...rows]}` objects. Each metric is a separate block; rows carry the dimension value(s) + metric fields. The parser normalizes/joins all metric blocks into per-dimension-key records.

## Scoring & anomaly logic

Per-page severity score (weights configurable, bugs weighted highest):

```
score = 5·ScriptErrors + 4·ErrorClicks + 3·RageClicks + 2·DeadClicks + 1·Quickbacks + 0.5·ExcessiveScroll
```

Report shows both **raw counts** and **rate per 100 sessions** so low-traffic-but-broken pages surface.

Anomaly detection (activates once ≥2 snapshots exist):
- **Spike**: today ≥ `spike_multiplier` (default 3×) of the 7-day median AND ≥ absolute floor (default 5).
- **NEW error**: `(page, browser)` script error present today but absent across baseline window → 🆕.
- First run / insufficient history → "no baseline yet" (graceful).

## Report layout (Markdown + HTML, identical content)

1. Summary — date, total sessions, one-line health verdict
2. 🔴 What changed — spikes + NEW script errors (only if baseline exists)
3. 🐞 Script errors — by page × browser, with 🆕 badges
4. 👆 Dead clicks / 😡 Rage clicks / ↩️ Quickbacks — top pages + rate
5. 📊 Worst pages overall — ranked by blended severity score

Each row links into Clarity. Dashboard base URL is a config value the user pastes once; rows append the page filter to apply.

## Project layout

```
E:\saad\cbdoo\
  clarity_triage\
    main.py            # orchestrator / entrypoint (argparse: --once, --use-fixture, --dry-run)
    clarity_api.py     # API client: fetch, retry/backoff, rate-limit + error handling
    analyze.py         # scoring + anomaly detection
    report.py          # markdown + html rendering (jinja2)
    config.py          # load .env + config.toml (weights, thresholds, dimensions, dashboard URL)
    templates\report.html.j2
  .env                 # CLARITY_TOKEN=…  (gitignored)
  .env.example
  config.toml
  data\snapshots\YYYY-MM-DD.json
  data\fixtures\sample_response.json   # for --use-fixture tests
  reports\YYYY-MM-DD-clarity-triage.{md,html}
  tests\              # parser, scoring, anomaly unit tests
  run_daily.ps1        # venv activate + run module
  setup_task.ps1       # register Windows scheduled task
  requirements.txt     # requests, jinja2, python-dotenv, tomli (py<3.11)
  README.md
```

Security: the token moves OUT of the memory file into a gitignored `.env`. `.env.example` documents the variable.

## Error handling

- 401/403 → clear message, exit non-zero, **do not overwrite the last good report**.
- 429 → log + skip run, keep prior data; small backoff-retry.
- Network/timeout → 3 retries with backoff.
- Low/no-traffic day → still emit a report noting it.
- Snapshot written **before** analysis so raw data survives a rendering failure.
- Run outcomes logged to `data/logs/run.log`.

## Testing

- `--use-fixture`: run the full pipeline against `data/fixtures/sample_response.json` — no API call, **zero quota burn**. Primary dev/test path.
- Unit tests: JSON parser (sample → normalized rows), scoring math, anomaly logic (synthetic baseline vs today).
- `--once`: manual real data pull for first verification.

## Open config values to supply later

- Clarity **dashboard URL** (for deep links).
- Confirm **9:00 AM** daily run time (default).

## Out of scope (deferred)

- Approach C: SQLite + interactive charts dashboard.
- Secondary delivery channels (Discord/Slack/email/Sheets) — easy to add on top of the report later.
- Per-day historical backfill beyond what the 1–3 day window allows.
