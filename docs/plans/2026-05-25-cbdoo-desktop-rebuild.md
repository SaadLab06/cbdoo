# cbdoo Clarity Triage — Desktop App Rebuild Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan phase-by-phase. Each phase must produce a demoable, committed increment. Stop at the end of each phase for user verification.

**Goal:** Rebuild the existing Python-only Clarity triage tool as a native Windows desktop application with inline session-recording playback embedded in the app window.

**Architecture:** Tauri v2 shell (Rust + WebView2) + React + TypeScript frontend + the existing Python pipeline reused unchanged as a PyInstaller sidecar binary communicating over stdin/stdout JSON. A second isolated WebView2 instance embeds Clarity's authenticated recordings page so the operator never leaves the app.

**Design reference:** `docs/plans/2026-05-25-cbdoo-desktop-redesign.md` (style: Data-Dense Dashboard; Fira Sans + Fira Code; OLED dark variant; severity preserved red/amber/green; #F97316 CTA reserved for Watch action).

**Tech stack:** Tauri v2, Rust 1.75+, Node 20+, pnpm, React 18, TypeScript 5, Vite, Recharts, react-window, cmdk (command palette), Lucide icons, PyInstaller. Existing Python 3.11+ code is untouched.

**Locked decisions** (see prior conversation §1):
- Tauri v2 over Electron (size/memory)
- React+TS+Vite over Svelte (ecosystem)
- Recharts over Chart.js/ApexCharts (React-native, themable)
- Follow Windows 11 system theme on launch, in-app toggle override
- Keep headless scheduled run (sidecar `--headless` flag)
- English-only v1 with i18n scaffolding from day one
- HTML report becomes optional on-demand export

---

## Phase 0 — User actions required before code starts

### 0.1 Clarity filter-URL spike (5 minutes, user does this)

Open Clarity in your browser, navigate to Recordings, apply the filter **Visited URL = `https://cbdoo.fr/en/checkout/`** plus Advanced filter **JavaScript errors: include**. Copy the resulting address-bar URL and paste it into the conversation.

**Why this matters now:** Determines Phase 3 Task 3.5 implementation. If filter state is in URL query params, row-click auto-applies filters (one-click Watch). If filter state is in JS-only React-router state, row-click loads recordings page and operator clicks filters once per session.

### 0.2 Toolchain install (one-time)

Run, in PowerShell as Administrator:
```powershell
# Rust (for Tauri)
winget install Rustlang.Rustup
# Node.js 20+ + pnpm
winget install OpenJS.NodeJS.LTS
npm install -g pnpm
# WebView2 runtime — usually preinstalled on Windows 11; verify
Get-AppxPackage -Name *WebView2* | Format-Table Name,Version
```
Verify with `rustc --version`, `pnpm --version`, `cargo --version`. Restart PowerShell after install.

No commit for Phase 0.

---

## Phase 1 — Foundation: Tauri scaffold + Python sidecar + end-to-end IPC

**Goal of phase:** A Tauri window opens, shows a button, the button invokes a Tauri command that spawns the Python sidecar, the sidecar returns today's KPI counts as JSON, the React UI displays them. Nothing fancy — proves the entire data path works before any UI is built.

### Task 1.1 — Tauri scaffold

**Step 1:** From `E:\saad\cbdoo`, run:
```powershell
pnpm create tauri-app
```
Answer prompts:
- Project name: `cbdoo-desktop`
- Identifier: `fr.cbdoo.triage`
- Frontend language: TypeScript
- Package manager: pnpm
- UI template: React
- UI flavor: TypeScript

This creates `cbdoo-desktop/` subdirectory. Do NOT nest the existing Python code into it; keep them siblings.

**Step 2:** Smoke test the scaffold.
```powershell
cd cbdoo-desktop
pnpm install
pnpm tauri dev
```
Expected: a window opens with the default Tauri+React greeting. Close it.

**Step 3:** Add baseline frontend dependencies.
```powershell
pnpm add lucide-react recharts react-window cmdk zustand
pnpm add -D @types/react-window
```

**Step 4:** Commit.
```bash
git add cbdoo-desktop/
git commit -m "feat(desktop): scaffold Tauri v2 + React + TS"
```

### Task 1.2 — Python sidecar build (PyInstaller)

**Files:**
- Create: `clarity_triage/__main__.py` (sidecar IPC entrypoint, distinct from `main.py`)
- Create: `build_sidecar.ps1`
- Modify: `requirements.txt` (add `pyinstaller`)

**Step 1:** Write failing IPC test.
```python
# tests/test_sidecar_protocol.py
import json
from clarity_triage.__main__ import handle_command


def test_get_quota_returns_int():
    result = handle_command({"cmd": "get_quota"})
    assert "quota_remaining" in result
    assert isinstance(result["quota_remaining"], int)
    assert 0 <= result["quota_remaining"] <= 10


def test_unknown_command_returns_error():
    result = handle_command({"cmd": "doesnotexist"})
    assert "error" in result
    assert result["error_code"] == "UNKNOWN_COMMAND"
```

Run: `pytest tests/test_sidecar_protocol.py -v` → FAIL.

**Step 2:** Implement `clarity_triage/__main__.py`.
```python
"""Sidecar entrypoint: read newline-delimited JSON commands from stdin,
write newline-delimited JSON responses to stdout. Errors are JSON too."""
import json
import sys
from datetime import date
from pathlib import Path

from .config import load_config
from .storage import load_baseline
from .normalize import normalize


SIDECAR_VERSION = "1.0.0"


def _state_dir() -> Path:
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
        return {"error": f"No snapshot for {d}", "error_code": "NOT_FOUND"}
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


_HANDLERS = {
    "get_quota": _get_quota,
    "list_snapshots": _list_snapshots,
    "load_snapshot": _load_snapshot,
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
    for line in sys.stdin:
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
```

Run: `pytest tests/test_sidecar_protocol.py -v` → PASS (2 tests).

**Step 3:** Manual sidecar smoke.
```powershell
echo '{"cmd":"version"}' | .venv\Scripts\python.exe -m clarity_triage
```
Expected JSON line: `{"version": "1.0.0"}`.

**Step 4:** Add PyInstaller and build script.

`requirements.txt`: add `pyinstaller>=6.0`.

`build_sidecar.ps1`:
```powershell
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
& ".venv\Scripts\python.exe" -m PyInstaller `
  --onefile `
  --name "clarity-sidecar-x86_64-pc-windows-msvc" `
  --add-data "config.toml;." `
  --hidden-import "clarity_triage" `
  -p . `
  clarity_triage\__main__.py
Move-Item -Force "dist\clarity-sidecar-x86_64-pc-windows-msvc.exe" "cbdoo-desktop\src-tauri\binaries\" -ErrorAction SilentlyContinue
Write-Host "Sidecar built. Place in cbdoo-desktop/src-tauri/binaries/"
```

```powershell
.venv\Scripts\python.exe -m pip install pyinstaller
.\build_sidecar.ps1
```

Verify: `cbdoo-desktop\src-tauri\binaries\clarity-sidecar-x86_64-pc-windows-msvc.exe` exists.

Smoke: `echo '{"cmd":"version"}' | cbdoo-desktop\src-tauri\binaries\clarity-sidecar-x86_64-pc-windows-msvc.exe`. Expected: same `{"version": "1.0.0"}`.

**Step 5:** Commit.
```bash
git add clarity_triage/__main__.py tests/test_sidecar_protocol.py requirements.txt build_sidecar.ps1
git commit -m "feat(sidecar): IPC protocol + handlers + pyinstaller build script"
```

### Task 1.3 — Tauri sidecar wiring + first command

**Files:** `cbdoo-desktop/src-tauri/tauri.conf.json`, `cbdoo-desktop/src-tauri/src/main.rs`, `cbdoo-desktop/src-tauri/Cargo.toml`, `cbdoo-desktop/src/App.tsx`.

**Step 1:** Register the sidecar in `tauri.conf.json` under `bundle.externalBin`:
```json
"externalBin": ["binaries/clarity-sidecar"]
```
Tauri appends the platform triple automatically when matching the file you placed.

**Step 2:** Add a Tauri command `sidecar_call(cmd: serde_json::Value) -> Result<serde_json::Value, String>` in `src-tauri/src/main.rs`. It spawns the sidecar binary, writes one JSON line to stdin, reads one line from stdout, returns parsed JSON. Use `tauri_plugin_shell` for command execution (Tauri v2 pattern). Persist sidecar process across calls is OUT OF SCOPE for Phase 1 (spawn-per-call is acceptable for now; revisit in Phase 5 if startup latency hurts).

**Step 3:** In `App.tsx`, add a button "Get quota" that calls `invoke('sidecar_call', { cmd: { cmd: 'get_quota' } })` and renders the result.

**Step 4:** Test end-to-end with `pnpm tauri dev`. Click button → see `{"quota_remaining": N, "quota_used_today": M}` rendered. Take a screenshot, drop it in `docs/screenshots/phase-1-quota.png`.

**Step 5:** Commit.
```bash
git add cbdoo-desktop/src-tauri/tauri.conf.json cbdoo-desktop/src-tauri/src/main.rs cbdoo-desktop/src-tauri/Cargo.toml cbdoo-desktop/src/App.tsx docs/screenshots/phase-1-quota.png
git commit -m "feat(desktop): wire Python sidecar into Tauri + end-to-end get_quota"
```

**Phase 1 done criteria:** `pnpm tauri dev` opens a window, button click returns sidecar JSON. Stop here for user verification.

---

## Phase 2 — Read-only UI: layout + theme + snapshot data render

**Goal of phase:** A polished desktop layout (left nav, status bar, split pane, KPI strip, virtualized priority list, per-issue tabs) renders today's snapshot data exactly as the current HTML report does, but with desktop density and themability. No WebView, no charts, no commands beyond what already exists.

### Task 2.1 — Design tokens + theme system

**Files:** `cbdoo-desktop/src/theme/tokens.css`, `cbdoo-desktop/src/theme/ThemeProvider.tsx`, `cbdoo-desktop/src/main.tsx`.

`tokens.css`: define all CSS variables under `:root[data-theme="light"]` and `:root[data-theme="dark"]` exactly as the redesign plan §6 specifies. Include color, spacing (4/8/12/16/24/32), font sizes, line heights, border radii.

`ThemeProvider`: a tiny React context that reads `window.matchMedia('(prefers-color-scheme: dark)')` on mount, listens for changes, and sets `document.documentElement.dataset.theme`. Provides `useTheme()` hook returning `{theme, setTheme}` for the toggle.

Add Fira Sans + Fira Code via `@fontsource/fira-sans` and `@fontsource/fira-code` (pnpm add them) so the app works fully offline.

Commit: `feat(desktop): theme tokens + system theme detection`.

### Task 2.2 — App shell (nav + status bar + split pane)

**Files:** `cbdoo-desktop/src/components/AppShell.tsx`, `SideNav.tsx`, `StatusBar.tsx`, `SplitPane.tsx`.

- `SideNav`: 200px wide expanded / 48px collapsed, sections Today/History/Pages/Errors/Settings as Lucide icons + labels. Active section highlighted with #F97316 left border. Persist collapse state to `localStorage`.
- `StatusBar`: 32px high, contents per redesign plan §4 (app name in Fira Code, last fetch time, snapshot count from sidecar, quota remaining, theme toggle button, refresh button).
- `SplitPane`: 4px draggable handle, min-width 280px each side, persists ratio to `localStorage`. Use `react-resizable-panels` (`pnpm add react-resizable-panels`) — production-quality, accessible.

The shell renders even with no data: empty states say "Click Refresh to load today's snapshot."

Commit: `feat(desktop): app shell with nav, status bar, split pane`.

### Task 2.3 — Sidecar client hook

**Files:** `cbdoo-desktop/src/hooks/useSidecar.ts`.

Wrap `invoke('sidecar_call', ...)` in a typed React Query–style hook (or Zustand store) with cache + loading state. Define TypeScript types matching the sidecar contract: `Snapshot`, `Page`, `Quota`, etc.

Add a sidecar smoke test in `src/hooks/__tests__/useSidecar.test.ts` using Vitest (scaffold added). Mock `invoke` via `@tauri-apps/api/core`'s testability hooks.

Commit: `feat(desktop): typed sidecar client + tests`.

### Task 2.4 — KPI strip + "What changed" band

**Files:** `cbdoo-desktop/src/views/Today.tsx`, `components/KpiStrip.tsx`, `components/AlertBand.tsx`.

`KpiStrip`: 5 cards in a grid, height 64px each. Card content per redesign plan §6: Fira Code number, Fira Sans small-caps label, count/pages-affected meta. Computes totals from sidecar snapshot data.

`AlertBand`: conditional render — shows "What changed" alerts from the sidecar's anomaly output (Phase 2 just shows the empty/no-baseline state; populated by Phase 4 when we wire history).

Commit: `feat(desktop): Today view with KPI strip and alert band`.

### Task 2.5 — Virtualized priority pages list + severity chips

**Files:** `cbdoo-desktop/src/components/PriorityList.tsx`, `SeverityChip.tsx`, `PercentBar.tsx`.

Use `react-window` `FixedSizeList`, 40px row height. Columns: URL (Fira Code, truncated middle), severity chips inline, score, sessions. Click selects the page → updates Zustand store's `selectedPage`. Keyboard arrows navigate selection. Enter triggers detail-pane focus (Phase 3 wires recordings; for now it just sets state).

`SeverityChip`: square (border-radius 3px), color rules match `_severity()` in `report.py` exactly (≥20% red, 5–20% amber, <5% green) — copy thresholds to a shared TS module.

`PercentBar`: horizontal track with severity-colored fill.

Commit: `feat(desktop): virtualized priority list with selection`.

### Task 2.6 — Per-issue tables + right-pane detail

**Files:** `cbdoo-desktop/src/components/IssueTabs.tsx`, `IssueTable.tsx`, `DetailPane.tsx`.

`IssueTabs`: Script Errors / Rage / Dead / Quickbacks tabs in the left pane below the priority list. Tab selection in Zustand store.

`IssueTable`: same virtualized pattern, filtered to the selected issue. Click row → updates `selectedPage` + `selectedIssueType`.

`DetailPane` (right side of split): for now, shows selected page header (URL, severity chips, all metrics). Leaves a placeholder box where the WebView will land in Phase 3.

Commit: `feat(desktop): issue tabs, tables, detail pane shell`.

### Task 2.7 — Settings: token & dashboard URL

**File:** `cbdoo-desktop/src/views/Settings.tsx`.

Form to edit `.env`'s `CLARITY_TOKEN` and `config.toml`'s `dashboard_url`. Calls a new sidecar command `update_config` (add to `__main__.py` with a regression test).

Commit: `feat(desktop): settings view + update_config sidecar handler`.

**Phase 2 done criteria:** opening the app shows today's snapshot data in the new dense layout. Toggle dark mode works. Selecting a row updates the right pane. Visually compare with the current HTML report — same information, denser, better. Screenshot to `docs/screenshots/phase-2-today.png`. Stop here for user verification.

---

## Phase 3 — Embedded Clarity recordings WebView (the headline feature)

**Goal of phase:** Selecting a priority page in the left pane loads Clarity recordings for that page in an embedded WebView2 inside the right pane. Cookies persist across launches.

### Task 3.1 — Sign-in WebView (isolated context)

**Files:** `cbdoo-desktop/src-tauri/src/main.rs`, `tauri.conf.json` (a second WebView config), `cbdoo-desktop/src/components/ClarityPanel.tsx`.

Add a second Tauri `WebviewWindow` (or use `Webview::new` to create a child webview embedded in the main window) with a custom `data_directory` (`%APPDATA%/cbdoo-clarity/WebView2/Clarity`). This isolates Clarity's cookies from the app's own webview.

`ClarityPanel`: when no page is selected → empty state with a Sign-in button that navigates the embedded webview to `https://clarity.microsoft.com`. When page is selected → navigates to the recordings URL (Task 3.5 builds the URL).

Commit: `feat(desktop): isolated WebView for Clarity recordings`.

### Task 3.2 — Cookie persistence verification

Run the app, sign in to Clarity in the embedded panel. Close the app. Reopen. Verify still signed in (no sign-in prompt). Document the `%APPDATA%` path in README.

Commit: `docs: verify WebView2 cookie persistence`.

### Task 3.3 — Selection → recordings URL plumbing

`useSidecar`'s `selectedPage` state drives the WebView URL prop. Use a `useEffect` to set `webview.src` when selection changes. If the URL is unchanged, no-op (avoid reload flashing).

Commit: `feat(desktop): page selection drives WebView URL`.

### Task 3.4 — Fullscreen toggle

`DetailPane` header has a fullscreen button (Lucide `maximize-2`) that resizes the WebView to fill the app window. Escape or click again restores.

Commit: `feat(desktop): WebView fullscreen toggle`.

### Task 3.5 — Filter URL auto-apply (depends on Phase 0.1 spike)

Based on the URL the user pasted in 0.1, write `cbdoo-desktop/src/lib/clarityUrl.ts`:
```typescript
export function buildRecordingsUrl(projectId: string, pageUrl: string, issueType?: IssueType): string {
  // If filters live in URL params (likely): construct the URL.
  // If filter state is JS-only: return the bare recordings URL + a `pendingFilter` payload
  //   that ClarityPanel passes to the user as a hint.
}
```

Unit test the URL builder with the example URL the user provided.

Commit: `feat(desktop): clarity recordings URL builder + auto-applied filters`.

### Task 3.6 — API-derived overlay below the WebView

In the right pane below the WebView panel, render the selected page's issue detail table (script errors with messages if the API surfaces them, otherwise just counts + %). This is the "richer than the old report" experience the redesign plan §5 (b) calls for.

Commit: `feat(desktop): API-derived issue overlay alongside WebView`.

**Phase 3 done criteria:** select a page → recordings load filtered (or with a 1-click filter hint) → click a recording → it plays inside the app. Screenshot to `docs/screenshots/phase-3-inline-video.png`. Stop here for user verification.

---

## Phase 4 — History + anomaly chart

**Goal:** History section shows snapshot calendar/list, picking a date loads that snapshot. The Today view also shows a small line-with-highlights chart of the last N days' counts so spike detection becomes visual.

### Task 4.1 — Sidecar `compare_snapshots` command + tests

Returns time-series arrays `{date, sessions, script_errors, rage, dead, quickbacks}` for the last 30 days. TDD as before.

Commit: `feat(sidecar): compare_snapshots time-series command`.

### Task 4.2 — Recharts anomaly line chart

`cbdoo-desktop/src/components/AnomalyChart.tsx`: Recharts `LineChart` with custom dot rendering — anomalous days (per the existing anomaly detection module's spike rule, ported to TS or fetched from sidecar) get a red filled circle + a callout label. Colorblind-safe pattern overlay toggle.

Commit: `feat(desktop): anomaly line chart with marked outliers`.

### Task 4.3 — History view

Calendar grid of snapshots; click loads that day's snapshot into Today view. Compare-two-snapshots mode shows side-by-side KPI deltas.

Commit: `feat(desktop): history view with snapshot calendar + compare`.

**Phase 4 done criteria:** Anomaly chart appears once ≥3 days of snapshots accumulate; history picker works. Screenshot. Stop for verification.

---

## Phase 5 — Command palette + keyboard nav polish

### Task 5.1 — Cmd-K palette with `cmdk`

Fuzzy search across nav sections, page URLs (from loaded snapshot), actions (refresh, export, toggle theme, sign in to Clarity). 150ms ease-out scale-from-95% animation.

Commit: `feat(desktop): command palette (Ctrl+K)`.

### Task 5.2 — Skip links, tab order audit, focus rings

Pass through every interactive element. Add visible `outline: 2px solid var(--accent-primary); outline-offset: 2px` focus styling. Verify with keyboard-only navigation top-to-bottom.

Commit: `chore(desktop): a11y pass — focus rings, tab order, skip link`.

### Task 5.3 — Sidecar long-lived process (perf)

Phase 1's spawn-per-call works but adds 200–400ms latency. Refactor `sidecar_call` to keep the sidecar process alive, communicating via persistent pipes. Use the `tokio` runtime that Tauri already includes.

Commit: `perf(desktop): keep sidecar process alive across calls`.

**Phase 5 done criteria:** Cmd-K, full keyboard navigation works, sidecar latency <50ms. Stop for verification.

---

## Phase 6 — Packaging, headless mode, ship

### Task 6.1 — Headless sidecar mode

Add `--headless` flag to `clarity_triage/__main__.py`: when set, runs the full fetch/snapshot/analysis pipeline without IPC (equivalent to today's `python -m clarity_triage.main`) and exits. Update existing `setup_task.ps1` to call `clarity-sidecar.exe --headless` instead of the Python script. Old Python entrypoint stays available for backward compat.

Commit: `feat(sidecar): --headless flag for scheduled runs`.

### Task 6.2 — Tauri bundle config

`cbdoo-desktop/src-tauri/tauri.conf.json`: configure NSIS installer, app name, icon (Lucide-style flat target icon, see `docs/branding/`), file associations, single-instance lock. Generate icons via `pnpm tauri icon path/to/icon.png`.

Build: `pnpm tauri build`. Output: `cbdoo-desktop/src-tauri/target/release/bundle/nsis/cbdoo-desktop_X.Y.Z_x64-setup.exe`.

Commit: `build(desktop): NSIS installer config + icons`.

### Task 6.3 — README + first-run docs

Update root `README.md`: add the desktop app section. Document the Phase 0.1 Clarity sign-in flow inside the embedded WebView on first launch. Snapshot the installer size and memory footprint.

Commit: `docs: update README for desktop app`.

### Task 6.4 — Optional HTML export

Add an "Export report" menu item that calls a sidecar `export_html` command, which reuses the existing Jinja template to write today's report to disk. Open the file when complete.

Commit: `feat(desktop): on-demand HTML report export`.

### Task 6.5 — Final verification

- `pnpm tauri build` produces an installer.
- Install on a clean Windows 11 VM (or another user account) — first launch shows sign-in WebView.
- Sign in once, restart — still signed in.
- Refresh — data appears within 2s.
- Select a problematic page — recording plays inline.
- Switch to dark mode — no contrast regressions.
- All Python tests still green: `.venv\Scripts\python.exe -m pytest -q`.

Commit: `release: v2.0.0 — desktop app GA`.

---

## Done criteria (whole plan)

- [ ] Desktop installer < 30 MB
- [ ] Memory at rest < 200 MB
- [ ] Cold-start to first data render < 3s (with cached snapshot)
- [ ] All 24+ Python tests still pass
- [ ] All Vitest frontend tests pass
- [ ] Sign-in persists across restarts
- [ ] Inline recording playback works for at least one bug found in the wild
- [ ] Headless scheduled run still produces a daily snapshot (no UI required)
- [ ] Old standalone `python -m clarity_triage.main` still works (kept for backward compat)
- [ ] OLED dark mode WCAG AAA contrast verified

## What gets dropped vs current tool

- Standalone HTML report as primary artifact (becomes on-demand export only)
- The single-page web report aesthetic — gradient hero, large emoji-icons, web-density spacing
- "Watch in Clarity" button that opens an external browser tab

## What survives unchanged

- All Python pipeline logic and tests (`config`, `clarity_api`, `normalize`, `analyze`, `storage`, `report.build_report_data`)
- Snapshot JSON storage format (no schema migration)
- Severity thresholds, scoring weights, anomaly detection rules
- `--use-fixture` offline development mode
- Daily Windows Scheduled Task (just points to a new binary)

---

## Risk register

| Risk | Likelihood | Mitigation |
|---|---|---|
| Clarity filter URL not in query params | Medium | Phase 0.1 spike resolves this; fallback is one-click manual filter per session, documented in UX. |
| WebView2 missing on user's Windows | Low | Bundled with Windows 11; verify in Phase 0.2; Tauri can prompt to install if absent. |
| PyInstaller misses a hidden import | Medium | Phase 1.2 step 4 explicitly tests the built binary; if it fails, add `--hidden-import`. |
| Rust build times annoy operator | Low | One-time cost; Phase 5.3's long-lived process keeps runtime fast. |
| Clarity changes their dashboard URL/auth | Medium-term | WebView2 just renders whatever page; cookies still persist; URL builder lives in one file (`clarityUrl.ts`). |
| User decides desktop is too heavy for the value | — | Plan is phased; you can stop after Phase 2 and still have a polished read-only desktop tool, no inline video. |
