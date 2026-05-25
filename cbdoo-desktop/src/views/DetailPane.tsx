import { useEffect, useRef, useCallback, useState } from "react";
import { MousePointer2, Video, Maximize2, Minimize2, Copy, Check } from "lucide-react";
import { invoke } from "@tauri-apps/api/core";
import { useSidecarStore } from "../store/sidecar";
import { SeverityChip } from "../components/SeverityChip";
import { PercentBar } from "../components/PercentBar";
import { buildRecordingsUrl } from "../lib/clarityUrl";
import type { IssueType } from "../lib/clarityUrl";
import "./DetailPane.css";

const ISSUE_KEYS: { key: IssueType; label: string }[] = [
  { key: "script_errors", label: "Script Errors" },
  { key: "rage_clicks", label: "Rage Clicks" },
  { key: "dead_clicks", label: "Dead Clicks" },
  { key: "quickbacks", label: "Quickbacks" },
];

// Debounce hook — prevents rapid-fire navigate calls when selection changes
function useDebounce<T>(value: T, delay: number): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const t = setTimeout(() => setDebounced(value), delay);
    return () => clearTimeout(t);
  }, [value, delay]);
  return debounced;
}

export function DetailPane() {
  const {
    report,
    selectedPage,
    selectedIssueType,
    projectId,
    clarityFullscreen,
    fetchProjectId,
    setClarityFullscreen,
  } = useSidecarStore();

  const webviewSlotRef = useRef<HTMLDivElement>(null);
  const [copied, setCopied] = useState(false);

  // Debounce selectedPage 150ms to avoid rapid navigation
  const debouncedPage = useDebounce(selectedPage, 150);

  // Fetch project ID on mount if not already set
  useEffect(() => {
    if (!projectId) {
      fetchProjectId();
    }
  }, [projectId, fetchProjectId]);

  // Compute bounds of the webview slot in logical pixels
  const getSlotBounds = useCallback(() => {
    const el = webviewSlotRef.current;
    if (!el) return null;
    const rect = el.getBoundingClientRect();
    return { x: rect.left, y: rect.top, width: rect.width, height: rect.height };
  }, []);

  // Show/navigate the embedded webview when selection changes
  useEffect(() => {
    if (!debouncedPage || !projectId) {
      invoke("clarity_hide").catch(() => {});
      return;
    }
    const bounds = getSlotBounds();
    if (!bounds) return;

    const { url } = buildRecordingsUrl({
      projectId,
      issueType: selectedIssueType ?? undefined,
      visitedUrl: debouncedPage,
    });

    invoke("clarity_show", { bounds })
      .then(() => invoke("clarity_navigate", { url }))
      .catch(() => {});
  }, [debouncedPage, projectId, selectedIssueType, getSlotBounds]);

  // Recompute bounds on resize (ResizeObserver on the slot div)
  useEffect(() => {
    const el = webviewSlotRef.current;
    if (!el || !debouncedPage || !projectId) return;
    const observer = new ResizeObserver(() => {
      const bounds = getSlotBounds();
      if (bounds) invoke("clarity_set_bounds", { bounds }).catch(() => {});
    });
    observer.observe(el);
    return () => observer.disconnect();
  }, [debouncedPage, projectId, getSlotBounds]);

  // Recompute bounds on fullscreen toggle (wait one frame for CSS to settle)
  useEffect(() => {
    if (!debouncedPage || !projectId) return;
    const t = setTimeout(() => {
      const bounds = getSlotBounds();
      if (bounds) invoke("clarity_set_bounds", { bounds }).catch(() => {});
    }, 50);
    return () => clearTimeout(t);
  }, [clarityFullscreen, debouncedPage, projectId, getSlotBounds]);

  // Escape key exits fullscreen
  useEffect(() => {
    if (!clarityFullscreen) return;
    const handler = (e: KeyboardEvent) => {
      if (e.key === "Escape") setClarityFullscreen(false);
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [clarityFullscreen, setClarityFullscreen]);

  // Hide webview when component unmounts
  useEffect(() => {
    return () => { invoke("clarity_hide").catch(() => {}); };
  }, []);

  // --- Empty state ---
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

  // Build URL result for pending-filter hint
  const urlResult = projectId
    ? buildRecordingsUrl({
        projectId,
        issueType: selectedIssueType ?? undefined,
        visitedUrl: selectedPage,
      })
    : null;

  const pendingFilter = urlResult?.pendingFilter ?? null;

  function handleCopy() {
    if (pendingFilter?.value) {
      navigator.clipboard.writeText(pendingFilter.value).then(() => {
        setCopied(true);
        setTimeout(() => setCopied(false), 2000);
      });
    }
  }

  return (
    <div className={`detail-pane${clarityFullscreen ? " detail-pane--fullscreen" : ""}`}>
      {/* 1. Page header */}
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

      {/* 2. Clarity WebView region */}
      <div className="detail-pane__webview-region">
        {/* WebView header bar */}
        <div className="detail-pane__webview-header">
          <Video size={14} className="detail-pane__video-icon" />
          <span className="detail-pane__webview-title">Clarity recordings</span>
          <button
            className="detail-pane__fullscreen-btn"
            onClick={() => setClarityFullscreen(!clarityFullscreen)}
            aria-label={clarityFullscreen ? "Exit fullscreen" : "Fullscreen"}
            title={clarityFullscreen ? "Exit fullscreen (Esc)" : "Fullscreen"}
          >
            {clarityFullscreen ? <Minimize2 size={14} /> : <Maximize2 size={14} />}
          </button>
        </div>

        {/* Pending-filter hint bar */}
        {pendingFilter && (
          <div className="detail-pane__filter-hint">
            <span className="detail-pane__filter-hint-text">
              Filter pending: Visited URL =&nbsp;
              <code className="mono">{pendingFilter.value}</code>
              &nbsp;&mdash; apply once in Clarity&apos;s filter panel
            </span>
            <button
              className="detail-pane__copy-btn"
              onClick={handleCopy}
              aria-label="Copy visited URL"
              title="Copy URL"
            >
              {copied ? <Check size={12} /> : <Copy size={12} />}
            </button>
          </div>
        )}

        {/* Empty div the native WebView2 child webview floats over */}
        <div ref={webviewSlotRef} className="detail-pane__webview-slot" />
      </div>

      {/* 3. API breakdown table */}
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

      {/* 4. Stack trace placeholder */}
      <div className="detail-pane__trace-placeholder">
        No detailed errors from Clarity API &mdash; see embedded recordings above
      </div>
    </div>
  );
}