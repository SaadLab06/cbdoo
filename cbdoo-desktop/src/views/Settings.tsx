import { useState, useEffect } from "react";
import { Eye, EyeOff, FolderOpen } from "lucide-react";
import { invoke } from "@tauri-apps/api/core";
import { open as openDialog } from "@tauri-apps/plugin-dialog";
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

  // Data-dir section state
  const [dataDir, setDataDir] = useState<string>("");
  const [dataDirError, setDataDirError] = useState<string | null>(null);

  const refresh = useSidecarStore((s) => s.refresh);

  useEffect(() => {
    invoke<string>("data_dir_path")
      .then((p) => setClarityDataDir(p))
      .catch(() => {});

    invoke<string>("get_data_dir")
      .then((p) => setDataDir(p))
      .catch(() => {});
  }, []);

  async function handleChangeDataDir() {
    setDataDirError(null);
    try {
      const selected = await openDialog({ directory: true, multiple: false });
      if (!selected) return; // user cancelled
      const chosenPath = typeof selected === "string" ? selected : selected;
      await invoke("set_data_dir", { path: chosenPath });
      setDataDir(chosenPath);
      setToast("Data directory updated. Click Refresh to reload.");
      await refresh();
      setTimeout(() => setToast(null), 4000);
    } catch (e) {
      setDataDirError(String(e));
    }
  }

  async function handleUseDefaults() {
    setDataDirError(null);
    try {
      await invoke("clear_data_dir_override");
      const resolved = await invoke<string>("get_data_dir");
      setDataDir(resolved);
      setToast("Restored default data directory.");
      await refresh();
      setTimeout(() => setToast(null), 4000);
    } catch (e) {
      setDataDirError(String(e));
    }
  }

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

      {/* ── Data directory ─────────────────────────────────────────── */}
      <div className="settings__section settings__section--top">
        <h3 className="settings__section-title">Data directory</h3>
        <p className="settings__section-desc">
          Point this at your cbdoo project root (the folder containing{" "}
          <code>data/snapshots/</code> and <code>config.toml</code>).
        </p>
        <div className="settings__data-dir-row">
          <input
            className="settings__input settings__input--readonly"
            type="text"
            readOnly
            value={dataDir}
            aria-label="Current data directory"
          />
          <button
            type="button"
            className="settings__btn"
            onClick={handleChangeDataDir}
          >
            Change…
          </button>
          <button
            type="button"
            className="settings__btn settings__btn--ghost"
            onClick={handleUseDefaults}
          >
            Use defaults
          </button>
        </div>
        {dataDirError && (
          <div className="settings__error">{dataDirError}</div>
        )}
      </div>

      {/* ── Clarity API token / Dashboard URL ──────────────────────── */}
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
