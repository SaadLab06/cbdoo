/**
 * clarityUrl.ts — Build Clarity recordings URLs for the embedded webview.
 *
 * Known issue-type → query-string filter mapping.
 * For visitedUrl filtering: Clarity's query param name is not yet confirmed.
 * Once we capture a sample like:
 *   https://clarity.microsoft.com/projects/view/{id}/impressions?visitedUrl=...
 * replace the `pendingFilter` emission below with the actual param.
 * (One-line change: add `visitedUrl` to the URL params in buildRecordingsUrl.)
 */

export type IssueType =
  | "script_errors"
  | "rage_clicks"
  | "dead_clicks"
  | "quickbacks";

const KNOWN_FILTERS: Record<IssueType, string> = {
  script_errors: "scriptErrorCount=1",
  rage_clicks: "rageClickCount=1",
  dead_clicks: "deadClickCount=1",
  quickbacks: "quickbackClickCount=1",
};

/**
 * Base path for the Clarity recordings (impressions) page.
 * If Clarity changes the path, update this constant — it is the only place.
 */
export const BASE_RECORDINGS_PATH = "impressions";

const DEFAULT_DATE_RANGE = "Last 3 days";

export interface BuildRecordingsUrlOpts {
  projectId: string;
  issueType?: IssueType;    // applies known query-string filter when set
  visitedUrl?: string;       // TODO: not yet plumbed into URL — emitted as pending filter hint
  dateRange?: string;        // defaults to 'Last 3 days'
}

export interface RecordingsUrlResult {
  url: string;                                                           // navigation target
  pendingFilter: { kind: "visited_url"; value: string } | null;         // hint shown in UI
  appliedFilters: string[];                                              // human-readable summary
}

export function buildRecordingsUrl(
  opts: BuildRecordingsUrlOpts
): RecordingsUrlResult {
  const { projectId, issueType, visitedUrl, dateRange } = opts;

  const base = `https://clarity.microsoft.com/projects/view/${projectId}/${BASE_RECORDINGS_PATH}`;

  const params = new URLSearchParams();

  // Date range
  const dr = dateRange ?? DEFAULT_DATE_RANGE;
  params.set("date", dr);

  // Issue-type filter
  const appliedFilters: string[] = [`date=${dr}`];
  if (issueType) {
    const filterParam = KNOWN_FILTERS[issueType as IssueType];
    if (filterParam) {
      // filterParam is like "scriptErrorCount=1" — parse into key=value
      const [key, val] = filterParam.split("=");
      params.set(key, val);
      appliedFilters.push(filterParam);
    }
    // Unknown issueType: silently ignore (no error, just base URL)
  }

  const url = `${base}?${params.toString()}`;

  // visitedUrl: emit as pending filter hint — NOT added to URL yet.
  // TODO: once we capture a sample like
  //   https://clarity.microsoft.com/projects/view/{id}/impressions?visitedUrl=...
  // replace the `pendingFilter` emission with the actual param:
  //   params.set("visitedUrl", visitedUrl);
  const pendingFilter: RecordingsUrlResult["pendingFilter"] = visitedUrl
    ? { kind: "visited_url", value: visitedUrl }
    : null;

  return { url, pendingFilter, appliedFilters };
}
