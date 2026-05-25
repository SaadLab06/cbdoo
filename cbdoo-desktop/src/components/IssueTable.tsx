import { List } from "react-window";
import { PercentBar } from "./PercentBar";
import { useSidecarStore } from "../store/sidecar";
import type { IssueListRow } from "../store/types";
import "./IssueTable.css";

const ROW_HEIGHT = 40;

interface ExtraRowProps {
  items: IssueListRow[];
  onSelect: (key: string) => void;
  selectedPage: string | null;
}

function RowComponent({
  index,
  style,
  ariaAttributes,
  items,
  onSelect,
  selectedPage,
}: {
  index: number;
  style: React.CSSProperties;
  ariaAttributes: { "aria-posinset": number; "aria-setsize": number; role: "listitem" };
} & ExtraRowProps) {
  const row = items[index];
  if (!row) return null;
  const isSelected = row.key === selectedPage;

  const url = row.key;
  const maxLen = 40;
  const displayUrl =
    url.length > maxLen
      ? url.slice(0, Math.floor(maxLen / 2)) + "…" + url.slice(-Math.floor(maxLen / 2))
      : url;

  return (
    <div
      style={style}
      {...ariaAttributes}
      className={`issue-row${isSelected ? " issue-row--selected" : ""}`}
      onClick={() => onSelect(row.key)}
    >
      <span className="issue-row__url mono" title={url}>{displayUrl}</span>
      <span className="issue-row__count mono">{row.value}</span>
      <span className="issue-row__bar">
        <PercentBar pct={row.pct} severity={row.severity} />
      </span>
      <span className="issue-row__sessions mono">{row.sessions}</span>
    </div>
  );
}

interface IssueTableProps {
  rows: IssueListRow[];
}

export function IssueTable({ rows }: IssueTableProps) {
  const selectPage = useSidecarStore((s) => s.selectPage);
  const selectedPage = useSidecarStore((s) => s.selectedPage);

  if (!rows.length) {
    return (
      <div className="issue-table-empty">No issues for this category</div>
    );
  }

  return (
    <List<ExtraRowProps>
      rowCount={rows.length}
      rowHeight={ROW_HEIGHT}
      rowComponent={RowComponent}
      rowProps={{ items: rows, onSelect: selectPage, selectedPage }}
      defaultHeight={160}
      style={{ width: "100%" }}
    />
  );
}
