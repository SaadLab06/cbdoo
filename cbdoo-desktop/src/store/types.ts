export type Severity = "ok" | "warn" | "crit";

export interface IssueChip {
  name: string;
  key: string;
  count: number;
  pct: number;
  severity: Severity;
}

export interface PageRow {
  key: string;
  label: string;
  score: number;
  rate_per_100: number;
  sessions: number;
  issues: IssueChip[];
  metrics: Record<string, number>;
}

export interface IssueListRow {
  key: string;
  label: string;
  value: number;
  pct: number;
  sessions: number;
  severity: Severity;
}

export interface Kpi {
  total: number;
  pages: number;
}

export interface Anomaly {
  key: string;
  label: string;
}

export interface SpikeAnomaly extends Anomaly {
  metric: string;
  current: number;
  baseline: number;
}

export interface NewErrorAnomaly extends Anomaly {
  script_errors: number;
}

export interface ReportData {
  date: string;
  generated_at: string;
  dashboard_url: string;
  recordings_url: string;
  total_sessions: number;
  kpis: {
    script_errors: Kpi;
    rage_clicks: Kpi;
    dead_clicks: Kpi;
    quickbacks: Kpi;
  };
  worst_pages: PageRow[];
  script_errors: IssueListRow[];
  dead_clicks: IssueListRow[];
  rage_clicks: IssueListRow[];
  quickbacks: IssueListRow[];
  anomalies: {
    has_baseline: boolean;
    spikes: SpikeAnomaly[];
    new_errors: NewErrorAnomaly[];
  };
}

export interface QuotaInfo {
  quota_remaining: number;
  quota_used_today: number;
}

export interface SnapshotMeta {
  date: string;
  path: string;
}
