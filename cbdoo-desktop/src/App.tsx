import { useState } from "react";
import { invoke } from "@tauri-apps/api/core";
import "./App.css";

function App() {
  const [result, setResult] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function getQuota() {
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const response = await invoke<object>("sidecar_call", {
        cmd: { cmd: "get_quota" },
      });
      setResult(JSON.stringify(response, null, 2));
    } catch (e) {
      setError(String(e));
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="container">
      <h1>cbdoo Clarity Triage</h1>
      <p>Phase 1 — end-to-end IPC smoke test</p>

      <div className="row">
        <button onClick={getQuota} disabled={loading}>
          {loading ? "Loading…" : "Get Quota"}
        </button>
      </div>

      {error && (
        <p style={{ color: "red" }}>
          <strong>Error:</strong> {error}
        </p>
      )}

      {result && (
        <pre
          style={{
            textAlign: "left",
            background: "#1a1a1a",
            color: "#e0e0e0",
            padding: "1rem",
            borderRadius: "6px",
            marginTop: "1rem",
          }}
        >
          {result}
        </pre>
      )}
    </main>
  );
}

export default App;
