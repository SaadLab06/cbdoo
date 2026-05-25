import { useState, useEffect } from "react";
import { Eye, EyeOff, FolderOpen } from "lucide-react";
import { invoke } from "@tauri-apps/api/core";
import { useSidecarStore } from "../store/sidecar";
import "./Settings.css";

export function Settings() {
  const [token, setToken] = useState("");
  const [dashboardUrl, setDashboardUrl] = useState("");
  const [showToken, setShowToken] = useState(false);
  const [saving, setSaving] = useState(false);
  const [toast, setToast] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [clarityDataDir, setClarityDataDir] = useState<string | null>(null);

  const refresh = useSidecarStore((s) => s.refresh);

  useEffect(() => {
    invoke<string>("data_dir_path")
      .then((p) => setClarityDataDir(p))
      .catch(() => {});
  }, []);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setToast(null);
    try {
      const result = await invoke<Record<string, unknown>>("sidecar_call", {
        cmd: { cmd: "update_config", clarity_token: token, dashboard_url: dashboardUrl },
      });
      if ("error" in result) {
        setError(String(result.error));
      } else {
        setToast("Saved");
        await refresh();
        setTimeout(() => setToast(null), 3000);
      }
    } catch (e) {
      setError(String(e));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="settings">
      <h2 className="settings__title">Settings</h2>
      <form className="settings__form" onSubmit={handleSubmit}>
        <div className="settings__field">
          <label className="settings__label" htmlFor="clarity-token">
            Clarity API Token
          </label>
          <div className="settings__input-wrap">
            <input
              id="clarity-token"
              className="settings__input"
              type={showToken ? "text" : "password"}
              value={token}
              onChange={(e) => setToken(e.target.value)}
              placeholder="Bearer token from Clarity Data Export"
              autoComplete="off"
            />
            <button
              type="button"
              className="settings__show-btn"
              onClick={() => setShowToken((v) => !v)}
              aria-label={showToken ? "Hide token" : "Show token"}
            >
              {showToken ? <EyeOff size={14} /> : <Eye size={14} />}
            </button>
          </div>
        </div>

        <div className="settings__field">
          <label className="settings__label" htmlFor="dashboard-url">
            Dashboard URL
          </label>
          <input
            id="dashboard-url"
            className="settings__input"
            type="url"
            value={dashboardUrl}
            onChange={(e) => setDashboardUrl(e.target.value)}
            placeholder="https://clarity.microsoft.com/projects/view/.../dashboard"
          />
        </div>

        {error && <div className="settings__error">{error}</div>}
        {toast && <div className="settings__toast">{toast}</div>}

        <button
          type="submit"
          className="settings__submit"
          disabled={saving}
        >
          {saving ? "Saving…" : "Save"}
        </button>
      </form>

      {clarityDataDir && (
        <div className="settings__section">
          <h3 className="settings__section-title">Clarity session data</h3>
          <p className="settings__section-desc">
            WebView2 cookies and session data for the embedded Clarity panel are stored at:
          </p>
          <div className="settings__data-dir">
            <code className="settings__data-dir-path mono">{clarityDataDir}</code>
            <FolderOpen size={14} className="settings__data-dir-icon" />
          </div>
          <p className="settings__section-desc settings__section-desc--small">
            First-run sign-in: click any page row, sign in to Clarity once. The session persists
            across restarts (~30 days). If the panel shows a sign-in screen, sign in again.
          </p>
        </div>
      )}
    </div>
  );
}
