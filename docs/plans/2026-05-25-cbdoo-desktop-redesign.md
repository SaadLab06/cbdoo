# cbdoo Clarity Triage — Desktop Redesign (Design Plan)

**Date:** 2026-05-25
**Status:** Approved (decisions locked); implementation plan at `2026-05-25-cbdoo-desktop-rebuild.md`.
**Author:** oh-my-claudecode designer agent, anchored to design-intelligence DB findings.

## 1. Design intelligence summary

- **Data-Dense Dashboard direction** (style DB): increase row density, shrink padding to desktop norms (~4px base unit), maximize data per viewport. WCAG AA minimum.
- **OLED dark variant** (palette DB): `#000000 / #121212 / #0A0E27` as a true second theme — daily-use tool, often at a desk, sometimes at night.
- **Fira family** (typography DB): Fira Code for URLs, page paths, stack traces, numeric IDs; Fira Sans for UI labels, headings, column headers.
- **Line chart with anomaly highlights** (chart DB): normal in `#0080FF`, anomalies in red with inline text alert; pattern overlays for colorblind a11y.
- **Lucide icon system**: pixel-perfect, consistent stroke weight, no emoji substitution.
- **Keyboard-first UX**: command palette (Ctrl+K), logical tab order, visible `focus:ring-2`, skip links, table horizontal-scroll wrappers. Non-negotiable.

## 2. Selected design skills

- `design-intelligence` — anchors palette/typography/chart/UX decisions.
- `ui-icons` — Lucide integration, ensures no emoji/ad-hoc icons.
- `web-design-guidelines` — enforces WCAG AA (light) / AAA (dark) contrast.
- `oh-my-claudecode:designer` — framework-idiomatic component implementation.
- `polish` — final pass: focus rings, motion review, spacing rhythm audit.

## 3. Desktop framework choice — Tauri v2

**Why**: WebView2 on Windows 11 gives Chromium-grade rendering, persistent cookie storage (essential for embedded Clarity sign-in), 10–15 MB installer, ~80–120 MB resident. Python pipeline reused unchanged as a PyInstaller sidecar via stdin/stdout JSON IPC. Native NSIS/MSI packaging. Tauri v2's `tauri-plugin-shell` `sidecar` pattern handles the binary lifecycle.

**Honest weaknesses**: WebView2 is Chromium-under-Edge; verify Clarity's recording player works during a Phase 1 spike. Rust build adds CI time. **Electron is the fallback** if Rust tooling becomes a blocker — same UX, ~170 MB heavier on disk, ~250 MB heavier in RAM.

## 4. Information architecture

- **Left side-nav** (200px expanded / 48px collapsed, Ctrl+B to toggle): Today / History / Pages / Errors / Settings.
- **Top status bar** (32px): app name (Fira Code small caps), last fetch, snapshot count, API quota, theme toggle, refresh.
- **Primary work area** = split pane (default 40/60, drag-resize, persisted to localStorage).
  - Left pane: KPI strip (5 cards, 64px); "What changed" alert band (conditional); virtualized priority pages list (40px rows); per-issue tabs (Script Errors / Rage / Dead / Quickbacks).
  - Right pane: selected-page header; embedded Clarity WebView2 panel (~60% of right pane); below-player issue detail table; expandable error detail drawer.
- **Command palette** (Ctrl+K): fuzzy search across pages, errors, snapshots, nav, actions.

### Current-report → desktop mapping

| Current report | Desktop home |
|---|---|
| Gradient header | Status bar (no dedicated header) |
| 5 KPI cards | Left-pane KPI strip |
| "What changed" alert band | Left pane, conditional |
| Top priority pages list | Left pane, virtualized table |
| Per-issue tables (4×) | Tabs + right-pane detail |
| Severity chips + % bars | Preserved, same semantics |
| Watch buttons | Row-click → embedded WebView |

**Dropped:** gradient hero, standalone HTML report as primary output, Watch button that opens external tab.

## 5. Inline video integration

- **Placement**: embedded WebView2 panel, upper ~60% of right pane (~400px at 1080p). Fixed region, not floating.
- **Playback controls**: Clarity's native controls (play/pause/seek/speed). Only custom control: a fullscreen button (Lucide `maximize-2`) in the right-pane header that expands the WebView2 to fill the app window.
- **State model**: row-click in left pane → updates `(selectedPageUrl, selectedIssueType)` → sets WebView2 src to Clarity recordings URL with filter params → issue detail table re-filters. Switching issue tab updates the filter. Deselect → WebView navigates to blank (avoid off-screen recordings).
- **Auth**: WebView2 uses an isolated `UserDataFolder` (`%APPDATA%/cbdoo-clarity/WebView2/Clarity`). First launch: operator signs in to Clarity in the embedded panel; session cookie persists; subsequent launches reuse. When the cookie expires (typically 30 days rolling), WebView redirects to sign-in; operator re-authenticates; cookie refreshes. No special auth handling in the app.

### Option ranking

| # | Option | v1 status |
|---|---|---|
| a | Embedded WebView2 of Clarity recordings (filters via URL params if stable, otherwise one manual click per session) | **Implement** |
| b | Richer API-derived overlay alongside the embedded player (counts, % bars, error messages where API exposes them) | **Implement** alongside (a) |
| c | Self-hosted session replay (OpenReplay/Rrweb) — own the video pipeline | **Future work** |

## 6. Redesign decisions

### Color tokens

```css
/* Light */
--bg-primary:#F8FAFC; --bg-surface:#FFFFFF; --bg-surface-2:#F1F5F9;
--text-primary:#1E293B; --text-secondary:#64748B;
--accent-primary:#3B82F6; --accent-secondary:#60A5FA;
--cta:#F97316;  /* reserved for Watch / active nav indicator */
--sev-green:#16A34A; --sev-amber:#D97706; --sev-red:#DC2626;
--border:#E2E8F0;

/* OLED dark */
--bg-primary:#000000; --bg-surface:#121212; --bg-surface-2:#1A1A1A;
--text-primary:#E2E8F0; --text-secondary:#94A3B8;
--accent-primary:#3B82F6; --cta:#F97316;
--sev-green:#4ADE80; --sev-amber:#FCD34D; --sev-red:#F87171;
--border:#262626;
```

Severity thresholds carried over: ≥20% red, 5–20% amber, <5% green. CTA orange reserved exclusively for Watch / active nav.

### Typography

- Fira Sans (400/500/600): all UI text.
- Fira Code (400/500): URLs, error strings, stack traces, IDs, timestamps, quota numbers.
- Line heights: 1.5 body, 1.3 table rows, 1.0 mono data fields.
- Type scale: 11 / 12 / 13 / 15 / 18px. No decorative large headings.

### Components

- **Split pane**: 4px drag handle, `cursor: col-resize`, min-widths enforced, sizes persisted.
- **Virtualized tables**: `react-window` `FixedSizeList`, 40px row height, columns URL / Issue / Count / % / Trend / Severity chip. Horizontal scroll wrappers on narrow viewports.
- **KPI strip**: 5 cards × 64px in a single grid row, Fira Code number + Fira Sans small-caps label, border only (no drop shadow), delta indicator vs previous snapshot.
- **Severity chips**: square (border-radius 3px), 15% opacity bg + 1px border + colored text, 18px height, 6px horizontal padding.
- **Command palette**: 560px overlay modal, Lucide `search` icon, grouped results (Pages / Actions / Snapshots), 150ms ease-out scale animation.
- **Anomaly chart**: Recharts `LineChart`, normal line `#0080FF` 2px solid, anomaly markers red filled circles with text callout, optional confidence band (`rgba(59,130,246,0.1)`), pattern-overlay toggle.
- **Focus rings**: `outline: 2px solid var(--accent-primary); outline-offset: 2px` everywhere. Never strip without an equivalent replacement.

### Density

Current web report row height ≈ 56–72px. Desktop target: 40px data rows, 4px base padding unit, 8/12/16 spacing steps. Nav 36px. Status bar 32px. KPI 64px. Matches VS Code / Linear density.

### Anti-patterns avoided

No ornate hero/gradients on text/decorative illustrations. No unfiltered data dumps — left pane always ranked. No autoplay (loads list, operator clicks). No purple-on-white AI slop. No Inter/system fonts.

## 7. Migration path (summary)

Detailed steps in `2026-05-25-cbdoo-desktop-rebuild.md`.

1. Keep Python pipeline → PyInstaller sidecar.
2. Define stdin/stdout JSON IPC contract (`fetch_today`, `list_snapshots`, `load_snapshot`, `get_quota`, …).
3. Tauri v2 + React + TS scaffold.
4. Desktop layout (nav, status bar, split pane) against fixture data.
5. Migrate report sections to desktop components.
6. Embedded Clarity WebView2 panel + cookie persistence + filter URL plumbing (Phase 0.1 spike resolves the format).
7. Recharts anomaly chart + history view.
8. Command palette + a11y pass.
9. Replace Task Scheduler invocation with sidecar `--headless` mode.
10. Verify against existing tests.

**Survives unchanged:** all Python pipeline + tests, snapshot JSON format, severity thresholds, scoring weights, `--use-fixture` mode.

**Dropped:** HTML report as primary output (becomes optional export), Watch external-tab button, gradient hero.

## 8. Locked decisions

1. **Phase 0.1 user spike** — paste a sample filtered Clarity recordings URL before Phase 3 code starts.
2. **Tauri v2** (over Electron).
3. **Theme**: follow Windows 11 system on launch, in-app toggle override.
4. **Frontend**: React + TS + Vite (over Svelte).
5. **Scheduled run**: keep, via sidecar `--headless` flag.
6. **Charts**: Recharts (over Chart.js/ApexCharts).
7. **i18n**: English-only v1, scaffolding from day one.
8. **HTML export**: optional on-demand only (no longer primary artifact).
