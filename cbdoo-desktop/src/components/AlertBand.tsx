import { AlertTriangle, Bug, CheckCircle, Info } from "lucide-react";
import { useSidecarStore } from "../store/sidecar";
import "./AlertBand.css";

export function AlertBand() {
  const report = useSidecarStore((s) => s.report);
  const anomalies = report?.anomalies;

  if (!anomalies) return null;

  if (!anomalies.has_baseline) {
    return (
      <div className="alert-band alert-band--info">
        <Info size={14} />
        <span>No baseline yet — anomaly detection activates after a few daily runs</span>
      </div>
    );
  }

  if (!anomalies.spikes.length && !anomalies.new_errors.length) {
    return (
      <div className="alert-band alert-band--ok">
        <CheckCircle size={14} />
        <span>All clear</span>
      </div>
    );
  }

  return (
    <div className="alert-band alert-band--alerts">
      {anomalies.spikes.map((s) => (
        <div key={s.key} className="alert-band__item alert-band__item--warn">
          <AlertTriangle size={12} />
          <span className="alert-band__text">
            <strong>{s.label}</strong> — {s.metric} spike: {s.current} vs baseline {s.baseline}
          </span>
        </div>
      ))}
      {anomalies.new_errors.map((e) => (
        <div key={e.key} className="alert-band__item alert-band__item--crit">
          <Bug size={12} />
          <span className="alert-band__text">
            <strong>{e.label}</strong> — new script errors: {e.script_errors}
          </span>
        </div>
      ))}
    </div>
  );
}
