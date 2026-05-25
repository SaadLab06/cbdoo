use serde_json::Value;
use tauri_plugin_shell::ShellExt;
use tauri_plugin_shell::process::CommandEvent;

/// Resolve the data directory to inject as CBDOO_DATA_DIR.
/// Debug builds: project root (two levels above CARGO_MANIFEST_DIR).
/// Release builds: %APPDATA%/cbdoo-clarity (created if absent).
fn resolve_data_dir() -> std::path::PathBuf {
    #[cfg(debug_assertions)]
    {
        std::path::PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .parent()
            .unwrap()
            .parent()
            .unwrap()
            .to_path_buf()
    }
    #[cfg(not(debug_assertions))]
    {
        let dir = dirs::data_dir()
            .unwrap_or_else(|| std::path::PathBuf::from("."))
            .join("cbdoo-clarity");
        let _ = std::fs::create_dir_all(&dir);
        dir
    }
}

/// Spawn the Python sidecar, write one JSON command line to its stdin,
/// read the first stdout line, and return it as parsed JSON.
/// This is a spawn-per-call design (acceptable for Phase 1 latency).
#[tauri::command]
async fn sidecar_call(app: tauri::AppHandle, cmd: Value) -> Result<Value, String> {
    let data_dir = resolve_data_dir();

    let (mut rx, mut child) = app
        .shell()
        .sidecar("clarity-sidecar")
        .map_err(|e| format!("Failed to create sidecar command: {e}"))?
        .env("CBDOO_DATA_DIR", data_dir.to_string_lossy().as_ref())
        .spawn()
        .map_err(|e| format!("Failed to spawn sidecar: {e}"))?;

    // Write the JSON command followed by newline to sidecar stdin
    let json_line = serde_json::to_string(&cmd)
        .map_err(|e| format!("Serialize error: {e}"))?
        + "\n";

    child
        .write(json_line.as_bytes())
        .map_err(|e| format!("Failed to write to sidecar stdin: {e}"))?;

    // Read events until we get a stdout response line
    while let Some(event) = rx.recv().await {
        match event {
            CommandEvent::Stdout(line_bytes) => {
                let line = String::from_utf8_lossy(&line_bytes);
                let trimmed = line.trim();
                if trimmed.is_empty() {
                    continue;
                }
                let result: Value = serde_json::from_str(trimmed)
                    .map_err(|e| format!("Failed to parse sidecar response '{trimmed}': {e}"))?;
                // Kill sidecar after getting one response (spawn-per-call)
                let _ = child.kill();
                return Ok(result);
            }
            CommandEvent::Stderr(_) => {
                // Ignore stderr (PyInstaller startup noise, Python logging)
            }
            CommandEvent::Error(e) => {
                return Err(format!("Sidecar process error: {e}"));
            }
            CommandEvent::Terminated(status) => {
                return Err(format!(
                    "Sidecar terminated without responding (exit code: {:?})",
                    status.code
                ));
            }
            _ => {}
        }
    }

    Err("Sidecar channel closed without a response".to_string())
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_opener::init())
        .plugin(tauri_plugin_shell::init())
        .invoke_handler(tauri::generate_handler![sidecar_call])
        .run(tauri::generate_context!())
        .expect("error while running tauri application");
}
