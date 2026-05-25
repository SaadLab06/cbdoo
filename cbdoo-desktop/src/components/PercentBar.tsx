import type { Severity } from "../store/types";
import "./PercentBar.css";

interface PercentBarProps {
  pct: number;
  severity: Severity;
}

export function PercentBar({ pct, severity }: PercentBarProps) {
  const clamped = Math.min(100, Math.max(0, pct));
  return (
    <div className="percent-bar">
      <div className="percent-bar__track">
        <div
          className={`percent-bar__fill percent-bar__fill--${severity}`}
          style={{ width: `${clamped}%` }}
        />
      </div>
      <span className={`percent-bar__label mono`}>{pct.toFixed(1)}%</span>
    </div>
  );
}
