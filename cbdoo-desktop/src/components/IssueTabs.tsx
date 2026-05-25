import { useState } from "react";
import { IssueTable } from "./IssueTable";
import { useSidecarStore } from "../store/sidecar";
import "./IssueTabs.css";

type IssueTab = "script_errors" | "rage_clicks" | "dead_clicks" | "quickbacks";

const TABS: { id: IssueTab; label: string }[] = [
  { id: "script_errors", label: "Script Errors" },
  { id: "rage_clicks", label: "Rage" },
  { id: "dead_clicks", label: "Dead" },
  { id: "quickbacks", label: "Quickbacks" },
];

export function IssueTabs() {
  const [active, setActive] = useState<IssueTab>("script_errors");
  const report = useSidecarStore((s) => s.report);
  const rows = report?.[active] ?? [];

  return (
    <div className="issue-tabs">
      <div className="issue-tabs__bar" role="tablist">
        {TABS.map((tab) => (
          <button
            key={tab.id}
            role="tab"
            aria-selected={active === tab.id}
            className={`issue-tabs__tab${active === tab.id ? " issue-tabs__tab--active" : ""}`}
            onClick={() => setActive(tab.id)}
          >
            {tab.label}
          </button>
        ))}
      </div>
      <div className="issue-tabs__content" role="tabpanel">
        <IssueTable rows={rows} />
      </div>
    </div>
  );
}
