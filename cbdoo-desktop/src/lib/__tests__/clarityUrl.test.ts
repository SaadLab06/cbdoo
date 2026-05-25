import { describe, it, expect } from "vitest";
import { buildRecordingsUrl, BASE_RECORDINGS_PATH } from "../clarityUrl";

const PROJECT_ID = "wt0qqg5zud";
const BASE = `https://clarity.microsoft.com/projects/view/${PROJECT_ID}/${BASE_RECORDINGS_PATH}`;

describe("buildRecordingsUrl", () => {
  it("builds base recordings URL with no filters (only default date range)", () => {
    const result = buildRecordingsUrl({ projectId: PROJECT_ID });
    expect(result.url).toContain(BASE);
    expect(result.url).toContain("date=Last+3+days");
    expect(result.pendingFilter).toBeNull();
    expect(result.appliedFilters).toContain("date=Last 3 days");
  });

  it("adds scriptErrorCount=1 for script_errors issue type", () => {
    const result = buildRecordingsUrl({
      projectId: PROJECT_ID,
      issueType: "script_errors",
    });
    expect(result.url).toContain("scriptErrorCount=1");
    expect(result.appliedFilters).toContain("scriptErrorCount=1");
    expect(result.pendingFilter).toBeNull();
  });

  it("adds rageClickCount=1 for rage_clicks issue type", () => {
    const result = buildRecordingsUrl({
      projectId: PROJECT_ID,
      issueType: "rage_clicks",
    });
    expect(result.url).toContain("rageClickCount=1");
  });

  it("adds deadClickCount=1 for dead_clicks issue type", () => {
    const result = buildRecordingsUrl({
      projectId: PROJECT_ID,
      issueType: "dead_clicks",
    });
    expect(result.url).toContain("deadClickCount=1");
  });

  it("adds quickbackClickCount=1 for quickbacks issue type", () => {
    const result = buildRecordingsUrl({
      projectId: PROJECT_ID,
      issueType: "quickbacks",
    });
    expect(result.url).toContain("quickbackClickCount=1");
  });

  it("uses provided dateRange instead of default", () => {
    const result = buildRecordingsUrl({
      projectId: PROJECT_ID,
      dateRange: "Last 7 days",
    });
    expect(result.url).toContain("date=Last+7+days");
    expect(result.appliedFilters).toContain("date=Last 7 days");
  });

  it("defaults to 'Last 3 days' when dateRange is omitted", () => {
    const result = buildRecordingsUrl({ projectId: PROJECT_ID });
    expect(result.url).toContain("Last+3+days");
  });

  it("marks visitedUrl as a pending filter (not in url)", () => {
    const result = buildRecordingsUrl({
      projectId: PROJECT_ID,
      visitedUrl: "https://cbdoo.fr/en/checkout/",
    });
    // visitedUrl must NOT be embedded in the navigation URL
    expect(result.url).not.toContain("cbdoo.fr");
    expect(result.url).not.toContain("visitedUrl");
    // pendingFilter must carry the value
    expect(result.pendingFilter).toEqual({
      kind: "visited_url",
      value: "https://cbdoo.fr/en/checkout/",
    });
  });

  it("treats unknown visited-URL behavior as pending filter (intentional)", () => {
    // This test documents the current intentional behavior so the future
    // change (when we add the actual visitedUrl param) has a target to break.
    const result = buildRecordingsUrl({
      projectId: PROJECT_ID,
      issueType: "script_errors",
      visitedUrl: "https://cbdoo.fr/en/checkout/",
    });
    expect(result.pendingFilter).not.toBeNull();
    expect(result.pendingFilter?.kind).toBe("visited_url");
    expect(result.url).not.toContain("visitedUrl");
  });

  it("handles unknown issue types gracefully (returns base URL, no error)", () => {
    const result = buildRecordingsUrl({
      projectId: PROJECT_ID,
      issueType: "unknown_type" as any,
    });
    // Should return a valid URL with just the date filter
    expect(result.url).toContain(BASE);
    expect(result.url).toContain("date=");
    // No unknown filter added
    expect(result.url).not.toContain("unknown_type");
    expect(result.pendingFilter).toBeNull();
  });

  it("URL starts with https://clarity.microsoft.com", () => {
    const result = buildRecordingsUrl({ projectId: PROJECT_ID });
    expect(result.url.startsWith("https://clarity.microsoft.com")).toBe(true);
  });

  it("includes project ID in URL path", () => {
    const result = buildRecordingsUrl({ projectId: PROJECT_ID });
    expect(result.url).toContain(`/projects/view/${PROJECT_ID}/`);
  });
});
