import { MousePointer2, Video } from "lucide-react";
import { useSidecarStore } from "../store/sidecar";
import { SeverityChip } from "../components/SeverityChip";
import { PercentBar } from "../components/PercentBar";
import "./DetailPane.css";

const ISSUE_KEYS = [
  { key: "script_errors", label: "Script Errors" },
  { key: "rage_clicks", label: "Rage Clicks" },
  { key: "dead_clicks", label: "Dead Clicks" },
  { key: "quickbacks", label: "Quickbacks" },
] as const;

export function DetailPane() {
  const { report, selectedPage } = useSidecarStore();

  if (!selectedPage || !report) {
    return (
      <div className="detail-pane detail-pane--empty">
        <MousePointer2 size={32} className="detail-pane__empty-icon" />
        <span className="detail-pane__empty-text">
          Select a page from the priority list
        </span>
      </div>
    );
  }

  const page = report.worst_pages.find((p) => p.key === selectedPage);

  // Collect per-issue rows for selected page
  const pageIssues = ISSUE_KEYS.map(({ key, label }) => {
    const rows = (report[key as keyof typeof report] as any[]) ?? [];
    const row = rows.find((r: any) => r.key === selectedPage);
    return row ? { key, label, ...row } : null;
  }).filter(Boolean) as any[];

  return (
    <div className="detail-pane">
      {page && (
        <div className="detail-pane__header">
          <div className="detail-pane__url">{page.key}</div>
          <div className="detail-pane__chips">
            {pageIssues.map((issue) => (
              <SeverityChip key={issue.key} severity={issue.severity} label={issue.label} />
            ))}
          </div>
          <div className="detail-pane__stats">
            <span className="mono">{page.sessions} sessions</span>
            <span className="mono">Score {page.score?.toFixed(1) ?? "—"}</span>
            <span className="mono">{page.rate_per_100?.toFixed(1) ?? "—"}/100</span>
          </div>
        </div>
      )}

      {/* WebView placeholder — wired in Phase 3 */}
      <div className="detail-pane__webview-placeholder">
        <Video size={32} className="detail-pane__video-icon" />
        <span className="detail-pane__placeholder-title">
          Session recordings will load here in Phase 3
        </span>
        <span className="detail-pane__placeholder-sub">
          Embedded Clarity WebView2 panel
        </span>
      </div>

      {/* Per-issue summary table for selected page */}
      {pageIssues.length > 0 && (
        <div className="detail-pane__issue-table">
          {pageIssues.map((issue) => (
            <div key={issue.key} className="detail-pane__issue-row">
              <span className="detail-pane__issue-label">{issue.label}</span>
              <span className="mono detail-pane__issue-count">{issue.value ?? issue.count ?? 0}</span>
              <PercentBar pct={issue.pct ?? 0} severity={issue.severity} />
              <span className="mono detail-pane__issue-sessions">{issue.sessions}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
