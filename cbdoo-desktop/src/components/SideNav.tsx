import { useEffect, useState } from "react";
import {
  LayoutDashboard,
  Calendar,
  FileText,
  AlertCircle,
  Settings,
  PanelLeft,
} from "lucide-react";
import "./SideNav.css";

export type NavSection = "today" | "history" | "pages" | "errors" | "settings";

interface NavItem {
  id: NavSection;
  label: string;
  icon: React.ReactNode;
}

const NAV_ITEMS: NavItem[] = [
  { id: "today", label: "Today", icon: <LayoutDashboard size={16} /> },
  { id: "history", label: "History", icon: <Calendar size={16} /> },
  { id: "pages", label: "Pages", icon: <FileText size={16} /> },
  { id: "errors", label: "Errors", icon: <AlertCircle size={16} /> },
  { id: "settings", label: "Settings", icon: <Settings size={16} /> },
];

const COLLAPSED_KEY = "cbdoo-nav-collapsed";

interface SideNavProps {
  active: NavSection;
  onNavigate: (section: NavSection) => void;
}

export function SideNav({ active, onNavigate }: SideNavProps) {
  const [collapsed, setCollapsed] = useState<boolean>(() => {
    return localStorage.getItem(COLLAPSED_KEY) === "true";
  });

  useEffect(() => {
    localStorage.setItem(COLLAPSED_KEY, String(collapsed));
  }, [collapsed]);

  return (
    <nav
      className={`side-nav${collapsed ? " side-nav--collapsed" : ""}`}
      aria-label="Main navigation"
    >
      <ul className="side-nav__list" role="list">
        {NAV_ITEMS.map((item) => (
          <li key={item.id}>
            <button
              className={`side-nav__item${active === item.id ? " side-nav__item--active" : ""}`}
              onClick={() => onNavigate(item.id)}
              title={collapsed ? item.label : undefined}
              aria-current={active === item.id ? "page" : undefined}
            >
              <span className="side-nav__icon">{item.icon}</span>
              {!collapsed && (
                <span className="side-nav__label">{item.label}</span>
              )}
            </button>
          </li>
        ))}
      </ul>
      <button
        className="side-nav__toggle"
        onClick={() => setCollapsed((c) => !c)}
        title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
        aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
      >
        <PanelLeft size={16} />
      </button>
    </nav>
  );
}
