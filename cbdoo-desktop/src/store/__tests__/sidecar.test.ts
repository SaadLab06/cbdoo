import { describe, it, expect, vi, beforeEach } from "vitest";
import { useSidecarStore } from "../sidecar";

// Mock @tauri-apps/api/core invoke
vi.mock("@tauri-apps/api/core", () => ({
  invoke: vi.fn(),
}));

import { invoke } from "@tauri-apps/api/core";

const mockReport = {
  date: "2026-05-25",
  generated_at: "2026-05-25T10:00:00Z",
  dashboard_url: "https://clarity.microsoft.com/projects/view/test/dashboard",
  recordings_url: "https://clarity.microsoft.com/projects/view/test/recordings",
  total_sessions: 500,
  kpis: {
    script_errors: { total: 10, pages: 3 },
    rage_clicks: { total: 25, pages: 8 },
    dead_clicks: { total: 40, pages: 12 },
    quickbacks: { total: 15, pages: 5 },
  },
  worst_pages: [
    {
      key: "/home",
      label: "/home",
      score: 8.5,
      rate_per_100: 12.0,
      sessions: 200,
      issues: [],
      metrics: {},
    },
  ],
  script_errors: [],
  dead_clicks: [],
  rage_clicks: [],
  quickbacks: [],
  anomalies: {
    has_baseline: false,
    spikes: [],
    new_errors: [],
  },
};

describe("useSidecarStore", () => {
  beforeEach(() => {
    // Reset store state between tests
    useSidecarStore.setState({
      report: null,
      quota: null,
      snapshots: null,
      selectedPage: null,
      selectedIssue: null,
      loading: false,
      error: null,
      lastFetch: null,
    });
    vi.clearAllMocks();
  });

  it("starts with null report and no loading", () => {
    const state = useSidecarStore.getState();
    expect(state.report).toBeNull();
    expect(state.loading).toBe(false);
    expect(state.error).toBeNull();
  });

  it("refresh() calls invoke with get_report_data and updates report", async () => {
    vi.mocked(invoke).mockResolvedValueOnce(mockReport);

    await useSidecarStore.getState().refresh();

    expect(invoke).toHaveBeenCalledWith("sidecar_call", {
      cmd: { cmd: "get_report_data" },
    });
    const state = useSidecarStore.getState();
    expect(state.report).toEqual(mockReport);
    expect(state.loading).toBe(false);
    expect(state.error).toBeNull();
    expect(state.lastFetch).not.toBeNull();
  });

  it("refresh() sets error on invoke failure", async () => {
    vi.mocked(invoke).mockRejectedValueOnce(new Error("sidecar crashed"));

    await useSidecarStore.getState().refresh();

    const state = useSidecarStore.getState();
    expect(state.report).toBeNull();
    expect(state.error).toContain("sidecar crashed");
    expect(state.loading).toBe(false);
  });

  it("selectPage() updates selectedPage", () => {
    useSidecarStore.getState().selectPage("/home");
    expect(useSidecarStore.getState().selectedPage).toBe("/home");

    useSidecarStore.getState().selectPage(null);
    expect(useSidecarStore.getState().selectedPage).toBeNull();
  });

  it("selectIssue() updates selectedIssue", () => {
    useSidecarStore.getState().selectIssue("script_errors");
    expect(useSidecarStore.getState().selectedIssue).toBe("script_errors");
  });

  it("activeSection starts as 'today'", () => {
    expect(useSidecarStore.getState().activeSection).toBe("today");
  });

  it("setActiveSection() updates activeSection", () => {
    useSidecarStore.getState().setActiveSection("settings");
    expect(useSidecarStore.getState().activeSection).toBe("settings");

    useSidecarStore.getState().setActiveSection("today");
    expect(useSidecarStore.getState().activeSection).toBe("today");
  });
});
