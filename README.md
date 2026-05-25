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
Edit `config.toml` -- set `dashboard_url` to your Clarity project URL and tune weights/thresholds.

## Usage
```powershell
python -m clarity_triage.main --use-fixture     # offline dev/test, no quota used
python -m clarity_triage.main --capture-fixture # one real call -> refresh fixture
python -m clarity_triage.main                   # real daily run (1 API request)
```
Reports land in `reports/`. Raw history accumulates in `data/snapshots/`.

Note: the daily run fetches only the primary `["URL"]` dimension set (1 request/run).
Device and browser breakdowns are future work.

## Schedule (daily)
```powershell
powershell -ExecutionPolicy Bypass -File .\setup_task.ps1
```

## Constraints
- Clarity API: 10 requests/project/day, last 1-3 days only, 1000-row cap.
- Real daily run uses 1 API request (URL dimension only).
- Anomaly detection needs a few days of snapshots before spikes/baselines appear.
- The API returns aggregated counts only (no recordings) -- the report points you
  to the pages/segments to watch inside the Clarity dashboard.
