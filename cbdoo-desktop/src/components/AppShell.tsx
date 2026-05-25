import { SideNav } from "./SideNav";
import { StatusBar } from "./StatusBar";
import { SplitPane } from "./SplitPane";
import { Today } from "../views/Today";
import { DetailPane } from "../views/DetailPane";
import { Settings } from "../views/Settings";
import { useSidecarStore } from "../store/sidecar";
import "./AppShell.css";

export function AppShell() {
  const activeSection = useSidecarStore((s) => s.activeSection);
  const setActiveSection = useSidecarStore((s) => s.setActiveSection);

  const leftContent =
    activeSection === "settings" ? <Settings /> : <Today />;

  const rightContent = <DetailPane />;

  return (
    <div className="app-shell">
      <StatusBar />
      <div className="app-shell__body">
        <SideNav active={activeSection} onNavigate={setActiveSection} />
        <main className="app-shell__content">
          <SplitPane left={leftContent} right={rightContent} />
        </main>
      </div>
    </div>
  );
}
