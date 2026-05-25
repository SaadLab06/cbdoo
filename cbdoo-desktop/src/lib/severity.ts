import type { Severity } from "../store/types";

export function severity(pct: number): Severity {
  if (pct >= 20) return "crit";
  if (pct >= 5) return "warn";
  return "ok";
}
