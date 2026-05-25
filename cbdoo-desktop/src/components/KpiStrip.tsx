import { Users, Bug, Flame, MousePointerClick, RotateCcw } from "lucide-react";
import { useSidecarStore } from "../store/sidecar";
import "./KpiStrip.css";

interface KpiCardProps {
  icon: React.ReactNode;
  label: string;
  value: string | number;
  meta?: string;
  color: string;
}

function KpiCard({ icon, label, value, meta, color }: KpiCardProps) {
  return (
    <div className="kpi-card">
      <div className="kpi-card__top">
        <div className="kpi-card__icon-wrap" style={{ background: `color-mix(in srgb, ${color} 20%, transparent)` }}>
          <span style={{ color }}>{icon}</span>
        </div>
        <span className="kpi-card__label">{label}</span>
      </div>
      <div className="kpi-card__bottom">
        <span className="kpi-card__value mono">{value}</span>
        {meta && <span className="kpi-card__meta">{meta}</span>}
      </div>
    </div>
  );
}

export function KpiStrip() {
  const report = useSidecarStore((s) => s.report);
  const kpis = report?.kpis;

  return (
    <div className="kpi-strip">
      <KpiCard
        icon={<Users size={16} />}
        label="Sessions"
        value={report?.total_sessions ?? "—"}
        color="var(--accent-primary)"
      />
      <KpiCard
        icon={<Bug size={16} />}
        label="Script Errors"
        value={kpis?.script_errors.total ?? "—"}
        meta={kpis ? `${kpis.script_errors.pages}p` : undefined}
        color="var(--sev-crit)"
      />
      <KpiCard
        icon={<Flame size={16} />}
        label="Rage Clicks"
        value={kpis?.rage_clicks.total ?? "—"}
        meta={kpis ? `${kpis.rage_clicks.pages}p` : undefined}
        color="var(--sev-warn)"
      />
      <KpiCard
        icon={<MousePointerClick size={16} />}
        label="Dead Clicks"
        value={kpis?.dead_clicks.total ?? "—"}
        meta={kpis ? `${kpis.dead_clicks.pages}p` : undefined}
        color="var(--sev-amber)"
      />
      <KpiCard
        icon={<RotateCcw size={16} />}
        label="Quickbacks"
        value={kpis?.quickbacks.total ?? "—"}
        meta={kpis ? `${kpis.quickbacks.pages}p` : undefined}
        color="var(--accent-secondary)"
      />
    </div>
  );
}
