import { create } from "zustand";
import { invoke } from "@tauri-apps/api/core";
import type { ReportData, QuotaInfo, SnapshotMeta } from "./types";

interface SidecarState {
  report: ReportData | null;
  quota: QuotaInfo | null;
  snapshots: SnapshotMeta[] | null;
  selectedPage: string | null;
  selectedIssue: string | null;
  loading: boolean;
  error: string | null;
  lastFetch: string | null;

  refresh: () => Promise<void>;
  refreshQuota: () => Promise<void>;
  listSnapshots: () => Promise<void>;
  selectPage: (url: string | null) => void;
  selectIssue: (key: string | null) => void;
}

export const useSidecarStore = create<SidecarState>((set, _get) => ({
  report: null,
  quota: null,
  snapshots: null,
  selectedPage: null,
  selectedIssue: null,
  loading: false,
  error: null,
  lastFetch: null,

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

  selectPage: (url) => set({ selectedPage: url }),
  selectIssue: (key) => set({ selectedIssue: key }),
}));
