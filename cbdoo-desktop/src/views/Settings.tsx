import { useState } from "react";
import { Eye, EyeOff } from "lucide-react";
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

  const refresh = useSidecarStore((s) => s.refresh);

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
    </div>
  );
}
