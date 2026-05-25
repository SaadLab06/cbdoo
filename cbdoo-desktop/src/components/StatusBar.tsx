import { RefreshCw, Moon, Sun, MonitorCog } from "lucide-react";
import { useTheme, ThemeMode } from "../theme/ThemeProvider";
import { useSidecarStore } from "../store/sidecar";
import "./StatusBar.css";

function formatRelative(iso: string | null): string {
  if (!iso) return "never";
  const diff = Date.now() - new Date(iso).getTime();
  const mins = Math.floor(diff / 60000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins}m ago`;
  const hours = Math.floor(mins / 60);
  if (hours < 24) return `${hours}h ago`;
  return `${Math.floor(hours / 24)}d ago`;
}

const THEME_CYCLE: Record<ThemeMode, ThemeMode> = {
  system: "light",
  light: "dark",
  dark: "system",
};

const THEME_ICON: Record<ThemeMode, React.ReactNode> = {
  system: <MonitorCog size={14} />,
  light: <Sun size={14} />,
  dark: <Moon size={14} />,
};

export function StatusBar() {
  const { mode, setMode } = useTheme();
  const { report, snapshots, lastFetch, loading, refresh } = useSidecarStore();

  const quotaRemaining = report ? undefined : undefined; // will come from quota call
  const snapshotCount = snapshots?.length ?? 0;

  return (
    <div className="status-bar">
      <span className="status-bar__brand">cbdoo • clarity</span>
      <span className="status-bar__item">Last fetch: {formatRelative(lastFetch)}</span>
      <span className="status-bar__item">Snapshots: {snapshotCount}</span>
      <span className="status-bar__item">
        Quota: {quotaRemaining !== undefined ? `${quotaRemaining}/10` : "—/10"}
      </span>
      <div className="status-bar__actions">
        <button
          className="status-bar__btn"
          onClick={() => setMode(THEME_CYCLE[mode])}
          title={`Theme: ${mode}`}
          aria-label="Toggle theme"
        >
          {THEME_ICON[mode]}
        </button>
        <button
          className="status-bar__btn"
          onClick={() => refresh()}
          disabled={loading}
          title="Refresh report"
          aria-label="Refresh"
        >
          <RefreshCw size={14} className={loading ? "spin" : ""} />
        </button>
      </div>
    </div>
  );
}
