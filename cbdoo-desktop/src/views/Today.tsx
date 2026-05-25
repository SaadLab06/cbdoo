import { useEffect } from "react";
import { KpiStrip } from "../components/KpiStrip";
import { AlertBand } from "../components/AlertBand";
import { PriorityList } from "../components/PriorityList";
import { IssueTabs } from "../components/IssueTabs";
import { useSidecarStore } from "../store/sidecar";
import "./Today.css";

export function Today() {
  const { listSnapshots } = useSidecarStore();

  useEffect(() => {
    listSnapshots();
  }, []);

  return (
    <div className="today">
      <KpiStrip />
      <AlertBand />
      <PriorityList />
      <IssueTabs />
    </div>
  );
}
