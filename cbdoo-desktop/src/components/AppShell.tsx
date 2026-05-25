import { useState } from "react";
import { SideNav, NavSection } from "./SideNav";
import { StatusBar } from "./StatusBar";
import { SplitPane } from "./SplitPane";
import { Today } from "../views/Today";
import { DetailPane } from "../views/DetailPane";
import { Settings } from "../views/Settings";
import "./AppShell.css";

export function AppShell() {
  const [section, setSection] = useState<NavSection>("today");

  const leftContent =
    section === "settings" ? <Settings /> : <Today />;

  const rightContent = <DetailPane />;

  return (
    <div className="app-shell">
      <StatusBar />
      <div className="app-shell__body">
        <SideNav active={section} onNavigate={setSection} />
        <main className="app-shell__content">
          <SplitPane left={leftContent} right={rightContent} />
        </main>
      </div>
    </div>
  );
}
