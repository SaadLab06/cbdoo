import { useCallback, useState } from "react";
import { List } from "react-window";
import { SeverityChip } from "./SeverityChip";
import { useSidecarStore } from "../store/sidecar";
import type { PageRow } from "../store/types";
import "./PriorityList.css";


const ROW_HEIGHT = 40;

interface ExtraRowProps {
  items: PageRow[];
  selectedPage: string | null;
  onSelect: (key: string) => void;
}

function RowComponent({
  index,
  style,
  ariaAttributes,
  items,
  selectedPage,
  onSelect,
}: {
  index: number;
  style: React.CSSProperties;
  ariaAttributes: { "aria-posinset": number; "aria-setsize": number; role: "listitem" };
} & ExtraRowProps) {
  const page = items[index];
  if (!page) return null;
  const isSelected = page.key === selectedPage;

  const url = page.key;
  const maxLen = 48;
  const displayUrl =
    url.length > maxLen
      ? url.slice(0, Math.floor(maxLen / 2)) + "…" + url.slice(-Math.floor(maxLen / 2))
      : url;

  const visibleChips = (page.issues ?? []).slice(0, 3);
  const overflow = (page.issues ?? []).length - 3;

  return (
    <div
      style={style}
      {...ariaAttributes}
      className={`priority-row${isSelected ? " priority-row--selected" : ""}`}
      onClick={() => onSelect(page.key)}
      aria-selected={isSelected}
    >
      <span className="priority-row__rank mono">{index + 1}</span>
      <span className="priority-row__url mono" title={url}>{displayUrl}</span>
      <span className="priority-row__chips">
        {visibleChips.map((chip, i) => (
          <SeverityChip key={chip.key ?? String(i)} severity={chip.severity} label={chip.name} />
        ))}
        {overflow > 0 && (
          <span className="priority-row__overflow">+{overflow}</span>
        )}
      </span>
      <span className="priority-row__score mono">{page.score?.toFixed(1) ?? "—"}</span>
      <span className="priority-row__sessions mono">{page.sessions ?? "—"}</span>
    </div>
  );
}

export function PriorityList() {
  const report = useSidecarStore((s) => s.report);
  const selectedPage = useSidecarStore((s) => s.selectedPage);
  const selectPage = useSidecarStore((s) => s.selectPage);
  const setActiveSection = useSidecarStore((s) => s.setActiveSection);

  const pages = report?.worst_pages ?? [];
  const [height, setHeight] = useState(300);

  const refCallback = useCallback((el: HTMLDivElement | null) => {
    if (!el) return;
    const observer = new ResizeObserver(([entry]) => {
      setHeight(entry.contentRect.height);
    });
    observer.observe(el);
  }, []);

  const selectedIndex = pages.findIndex((p) => p.key === selectedPage);

  function handleKeyDown(e: React.KeyboardEvent) {
    if (!pages.length) return;
    if (e.key === "ArrowDown") {
      e.preventDefault();
      const next = Math.min(selectedIndex + 1, pages.length - 1);
      selectPage(pages[next].key);
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      const prev = Math.max(selectedIndex - 1, 0);
      selectPage(pages[prev].key);
    }
  }

  if (!pages.length) {
    return (
      <div className="priority-list priority-list--empty">
        <span className="priority-list__empty-text">
          No data — click Refresh to fetch today's report
        </span>
        <span className="priority-list__empty-hint">
          Or{" "}
          <strong>set your data directory</strong> if your snapshots live
          elsewhere →{" "}
          <button
            type="button"
            className="priority-list__settings-link"
            onClick={() => setActiveSection("settings")}
          >
            Open Settings
          </button>
        </span>
      </div>
    );
  }

  const listHeight = Math.max(height - ROW_HEIGHT, ROW_HEIGHT);

  return (
    <div
      className="priority-list"
      ref={refCallback}
      tabIndex={0}
      onKeyDown={handleKeyDown}
      role="grid"
      aria-label="Priority pages"
    >
      <div className="priority-list__header">
        <span className="priority-row__rank">#</span>
        <span className="priority-row__url">Page</span>
        <span className="priority-row__chips">Issues</span>
        <span className="priority-row__score">Score</span>
        <span className="priority-row__sessions">Sessions</span>
      </div>
      <List<ExtraRowProps>
        rowCount={pages.length}
        rowHeight={ROW_HEIGHT}
        rowComponent={RowComponent}
        rowProps={{ items: pages, selectedPage, onSelect: selectPage }}
        defaultHeight={listHeight}
        style={{ width: "100%" }}
      />
    </div>
  );
}
