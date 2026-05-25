import type { Severity } from "../store/types";
import "./SeverityChip.css";

interface SeverityChipProps {
  severity: Severity;
  label: string;
}

export function SeverityChip({ severity, label }: SeverityChipProps) {
  return (
    <span className={`severity-chip severity-chip--${severity}`} role="status">
      {label}
    </span>
  );
}
