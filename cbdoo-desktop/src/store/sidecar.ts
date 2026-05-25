import { create } from "zustand";
import { invoke } from "@tauri-apps/api/core";
import type { ReportData, QuotaInfo, SnapshotMeta } from "./types";
import type { IssueType } from "../lib/clarityUrl";
import type { NavSection } from "../components/SideNav";

interface SidecarState {
  report: ReportData | null;
  quota: QuotaInfo | null;
  snapshots: SnapshotMeta[] | null;
  selectedPage: string | null;
  selectedIssue: string | null;
  selectedIssueType: IssueType | null;
  projectId: string | null;
  clarityFullscreen: boolean;
  loading: boolean;
  error: string | null;
  lastFetch: string | null;
  activeSection: NavSection;

  refresh: () => Promise<void>;
  refreshQuota: () => Promise<void>;
  listSnapshots: () => Promise<void>;
  fetchProjectId: () => Promise<void>;
  selectPage: (url: string | null) => void;
  selectIssue: (key: string | null) => void;
  selectIssueType: (type: IssueType | null) => void;
  setClarityFullscreen: (val: boolean) => void;
  setActiveSection: (section: NavSection) => void;
}

export const useSidecarStore = create<SidecarState>((set, get) => ({
  report: null,
  quota: null,
  snapshots: null,
  selectedPage: null,
  selectedIssue: null,
  selectedIssueType: null,
  projectId: null,
  clarityFullscreen: false,
  loading: false,
  error: null,
  lastFetch: null,
  activeSection: "today" as NavSection,

  refresh: async () => {
    set({ loading: true, error: null });
    try {
      const data = await invoke<ReportData>("sidecar_call", {
        cmd: { cmd: "get_report_data" },
      });
      set({ report: data, loading: false, lastFetch: new Date().toISOString() });
    } catch (e) {
      set({ loading: false, error: String(e) });
    }
  },

  refreshQuota: async () => {
    try {
      const data = await invoke<QuotaInfo>("sidecar_call", {
        cmd: { cmd: "get_quota" },
      });
      set({ quota: data });
    } catch (e) {
      // non-fatal
    }
  },

  listSnapshots: async () => {
    try {
      const data = await invoke<{ snapshots: SnapshotMeta[] }>("sidecar_call", {
        cmd: { cmd: "list_snapshots" },
      });
      set({ snapshots: data.snapshots });
    } catch (e) {
      // non-fatal
    }
  },

  fetchProjectId: async () => {
    try {
      // Prefer extracting from an already-loaded report's dashboard_url
      const report = get().report;
      if (report?.dashboard_url) {
        const match = report.dashboard_url.match(/\/projects\/view\/([^/]+)\//);
        if (match) {
          set({ projectId: match[1] });
          return;
        }
      }
      // Fallback: ask sidecar for config which contains dashboard_url
      const config = await invoke<{ dashboard_url?: string }>("sidecar_call", {
        cmd: { cmd: "get_config" },
      });
      if (config?.dashboard_url) {
        const match = config.dashboard_url.match(/\/projects\/view\/([^/]+)\//);
        if (match) {
          set({ projectId: match[1] });
        }
      }
    } catch {
      // non-fatal — projectId stays null
    }
  },

  selectPage: (url) => set({ selectedPage: url }),
  selectIssue: (key) => set({ selectedIssue: key }),
  selectIssueType: (type) => set({ selectedIssueType: type }),
  setClarityFullscreen: (val) => set({ clarityFullscreen: val }),
  setActiveSection: (section) => set({ activeSection: section }),
}));
