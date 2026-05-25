use serde_json::Value;
use std::sync::Mutex;
use tauri::{
    AppHandle, Manager, WebviewUrl,
    LogicalPosition, LogicalSize, Position, Rect, Size,
    webview::WebviewBuilder,
    Url,
};
use tauri_plugin_shell::ShellExt;
use tauri_plugin_shell::process::CommandEvent;

// ---------------------------------------------------------------------------
// App-config dir helper
// ---------------------------------------------------------------------------

/// Returns <config_dir>/cbdoo-clarity  (e.g. %APPDATA%\cbdoo-clarity on Windows).
fn app_config_dir() -> std::path::PathBuf {
    dirs::config_dir()
        .unwrap_or_else(|| std::path::PathBuf::from("."))
        .join("cbdoo-clarity")
}

/// Path to the persistent data-dir override file.
fn override_file_path() -> std::path::PathBuf {
    app_config_dir().join("data_dir.txt")
}

// ---------------------------------------------------------------------------
// Data directory helpers
// ---------------------------------------------------------------------------

/// Resolve the data directory to inject as CBDOO_DATA_DIR for the sidecar.
///
/// Priority order:
/// 1. `CBDOO_DATA_DIR` env var on the parent process — wins if set.
/// 2. Persistent override file at `<config_dir>/cbdoo-clarity/data_dir.txt`.
///    If the file exists, read it; trim whitespace; ignore if path absent on disk.
/// 3. `cfg!(debug_assertions)` → project root (two levels above CARGO_MANIFEST_DIR).
/// 4. `dirs::data_dir().join("cbdoo-clarity")` — release default.
fn resolve_data_dir() -> std::path::PathBuf {
    // 1. Env var
    if let Ok(val) = std::env::var("CBDOO_DATA_DIR") {
        let p = std::path::PathBuf::from(val.trim());
        if p.is_dir() {
            return p;
        }
    }

    // 2. Persistent override file
    let override_path = override_file_path();
    if override_path.exists() {
        if let Ok(contents) = std::fs::read_to_string(&override_path) {
            let trimmed = contents.trim().to_string();
            if !trimmed.is_empty() {
                let p = std::path::PathBuf::from(&trimmed);
                if p.is_dir() {
                    return p;
                }
            }
        }
    }

    // 3. Debug build → project root
    #[cfg(debug_assertions)]
    {
        return std::path::PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .parent()
            .unwrap()
            .parent()
            .unwrap()
            .to_path_buf();
    }

    // 4. Release default
    #[cfg(not(debug_assertions))]
    {
        let dir = dirs::data_dir()
            .unwrap_or_else(|| std::path::PathBuf::from("."))
            .join("cbdoo-clarity");
        let _ = std::fs::create_dir_all(&dir);
        dir
    }
}

/// Resolve the WebView2 user-data directory for the embedded Clarity webview.
/// Windows: %APPDATA%\cbdoo-clarity\WebView2\Clarity
/// Other platforms: data_dir/cbdoo-clarity/WebView2/Clarity
pub fn clarity_webview_data_dir() -> std::path::PathBuf {
    let base = dirs::data_dir()
        .unwrap_or_else(|| std::path::PathBuf::from("."));
    let dir = base
        .join("cbdoo-clarity")
        .join("WebView2")
        .join("Clarity");
    let _ = std::fs::create_dir_all(&dir);
    dir
}

// ---------------------------------------------------------------------------
// Data-dir Tauri commands
// ---------------------------------------------------------------------------

/// Return the currently resolved data directory path.
#[tauri::command]
fn get_data_dir() -> Result<String, String> {
    Ok(resolve_data_dir().to_string_lossy().into_owned())
}

/// Persist a user-chosen data directory.
///
/// Validation: the path must exist, be a directory, and contain either
/// `data/snapshots/` or `config.toml`.
#[tauri::command]
fn set_data_dir(path: String) -> Result<(), String> {
    let p = std::path::PathBuf::from(path.trim());

    if !p.exists() {
        return Err(format!("Path does not exist: {}", p.display()));
    }
    if !p.is_dir() {
        return Err(format!("Path is not a directory: {}", p.display()));
    }

    let has_snapshots = p.join("data").join("snapshots").is_dir();
    let has_config = p.join("config.toml").is_file();

    if !has_snapshots && !has_config {
        return Err(
            "Directory must contain data/snapshots/ or config.toml — \
             point this at your cbdoo project root.".to_string(),
        );
    }

    let config_dir = app_config_dir();
    std::fs::create_dir_all(&config_dir)
        .map_err(|e| format!("Failed to create config dir: {e}"))?;

    std::fs::write(override_file_path(), format!("{}\n", p.to_string_lossy()))
        .map_err(|e| format!("Failed to write override file: {e}"))?;

    Ok(())
}

/// Remove the persistent data-dir override so the app falls back to defaults.
#[tauri::command]
fn clear_data_dir_override() -> Result<(), String> {
    let override_path = override_file_path();
    if override_path.exists() {
        std::fs::remove_file(&override_path)
            .map_err(|e| format!("Failed to remove override file: {e}"))?;
    }
    Ok(())
}

// ---------------------------------------------------------------------------
// Clarity child-webview state
// ---------------------------------------------------------------------------

/// Label for the embedded Clarity child webview.
const CLARITY_WEBVIEW_LABEL: &str = "clarity-embedded";

/// App-state wrapper: holds the label once the child webview has been created.
/// `None` means not yet created; `Some(label)` means it exists.
struct ClarityWebviewState {
    created: bool,
}

impl ClarityWebviewState {
    fn new() -> Self {
        ClarityWebviewState { created: false }
    }
}

// ---------------------------------------------------------------------------
// Sidecar command
// ---------------------------------------------------------------------------

/// Spawn the Python sidecar, write one JSON command line to its stdin,
/// read the first stdout line, and return it as parsed JSON.
#[tauri::command]
async fn sidecar_call(app: AppHandle, cmd: Value) -> Result<Value, String> {
    let data_dir = resolve_data_dir();

    let (mut rx, mut child) = app
        .shell()
        .sidecar("clarity-sidecar")
        .map_err(|e| format!("Failed to create sidecar command: {e}"))?
        .env("CBDOO_DATA_DIR", data_dir.to_string_lossy().as_ref())
        .spawn()
        .map_err(|e| format!("Failed to spawn sidecar: {e}"))?;

    let json_line = serde_json::to_string(&cmd)
        .map_err(|e| format!("Serialize error: {e}"))? + "\n";

    child
        .write(json_line.as_bytes())
        .map_err(|e| format!("Failed to write to sidecar stdin: {e}"))?;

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
                let _ = child.kill();
                return Ok(result);
            }
            CommandEvent::Stderr(_) => {}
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

// ---------------------------------------------------------------------------
// Clarity webview commands
// ---------------------------------------------------------------------------

#[derive(serde::Deserialize, Debug)]
struct WebviewBounds {
    x: f64,
    y: f64,
    width: f64,
    height: f64,
}

/// Validate a URL for Clarity navigation.
/// Allowed: https://*.clarity.microsoft.com/** and about:blank.
/// Rejected: javascript:, data:, file:, http:, and any non-clarity https host.
fn validate_clarity_url(url: &str) -> Result<(), String> {
    if url == "about:blank" {
        return Ok(());
    }
    let parsed = Url::parse(url)
        .map_err(|e| format!("Invalid URL: {e}"))?;
    if parsed.scheme() != "https" {
        return Err(format!(
            "Rejected URL scheme '{}': only https and about:blank are allowed",
            parsed.scheme()
        ));
    }
    let host = parsed.host_str().unwrap_or("");
    if !host.ends_with("clarity.microsoft.com") {
        return Err(format!(
            "Rejected host '{}': must end with clarity.microsoft.com",
            host
        ));
    }
    Ok(())
}

fn make_bounds(b: &WebviewBounds) -> Rect {
    Rect {
        position: Position::Logical(LogicalPosition { x: b.x, y: b.y }),
        size: Size::Logical(LogicalSize { width: b.width, height: b.height }),
    }
}

/// Create or show the embedded Clarity child webview at the given bounds.
/// First call creates it with cookie-isolated data directory; subsequent calls
/// reposition it and make it visible.
#[tauri::command]
async fn clarity_show(
    app: AppHandle,
    bounds: WebviewBounds,
    state: tauri::State<'_, Mutex<ClarityWebviewState>>,
) -> Result<(), String> {
    let already_created = {
        let s = state.lock().map_err(|e| format!("Lock error: {e}"))?;
        s.created
    };

    if !already_created {
        // First invocation: create the child webview with isolated data directory
        let data_dir = clarity_webview_data_dir();

        let builder = WebviewBuilder::new(
            CLARITY_WEBVIEW_LABEL,
            WebviewUrl::App("about:blank".into()),
        )
        .data_directory(data_dir)
        .auto_resize();

        let main_window = app
            .get_window("main")
            .ok_or_else(|| "Main window not found".to_string())?;

        let rect = make_bounds(&bounds);
        main_window
            .add_child(
                builder,
                rect.position,
                rect.size,
            )
            .map_err(|e| format!("Failed to create clarity webview: {e}"))?;

        let mut s = state.lock().map_err(|e| format!("Lock error: {e}"))?;
        s.created = true;
    } else {
        // Subsequent invocations: reposition and show
        let webview = app
            .get_webview(CLARITY_WEBVIEW_LABEL)
            .ok_or_else(|| "Clarity webview not found".to_string())?;

        webview
            .set_bounds(make_bounds(&bounds))
            .map_err(|e| format!("Failed to set bounds: {e}"))?;

        webview
            .show()
            .map_err(|e| format!("Failed to show clarity webview: {e}"))?;
    }

    Ok(())
}

/// Hide the embedded Clarity child webview (move offscreen + hide).
#[tauri::command]
async fn clarity_hide(app: AppHandle) -> Result<(), String> {
    if let Some(webview) = app.get_webview(CLARITY_WEBVIEW_LABEL) {
        webview
            .hide()
            .map_err(|e| format!("Failed to hide clarity webview: {e}"))?;
    }
    Ok(())
}

/// Navigate the embedded Clarity webview to a validated URL.
/// URL must be https://*.clarity.microsoft.com/** or about:blank.
#[tauri::command]
async fn clarity_navigate(app: AppHandle, url: String) -> Result<(), String> {
    validate_clarity_url(&url)?;

    let webview = app
        .get_webview(CLARITY_WEBVIEW_LABEL)
        .ok_or_else(|| "Clarity webview not found — call clarity_show first".to_string())?;

    let parsed = Url::parse(&url)
        .map_err(|e| format!("URL parse error: {e}"))?;

    webview
        .navigate(parsed)
        .map_err(|e| format!("Navigation failed: {e}"))?;

    Ok(())
}

/// Reposition the embedded Clarity webview bounds (e.g., on split-pane resize).
#[tauri::command]
async fn clarity_set_bounds(app: AppHandle, bounds: WebviewBounds) -> Result<(), String> {
    let webview = app
        .get_webview(CLARITY_WEBVIEW_LABEL)
        .ok_or_else(|| "Clarity webview not found".to_string())?;

    webview
        .set_bounds(make_bounds(&bounds))
        .map_err(|e| format!("Failed to set bounds: {e}"))?;

    Ok(())
}

/// Return the path to the Clarity WebView2 user-data directory (for Settings display).
#[tauri::command]
fn data_dir_path() -> String {
    clarity_webview_data_dir()
        .to_string_lossy()
        .into_owned()
}

// ---------------------------------------------------------------------------
// Entry point
// ---------------------------------------------------------------------------

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .manage(Mutex::new(ClarityWebviewState::new()))
        .plugin(tauri_plugin_opener::init())
        .plugin(tauri_plugin_shell::init())
        .plugin(tauri_plugin_dialog::init())
        .invoke_handler(tauri::generate_handler![
            sidecar_call,
            clarity_show,
            clarity_hide,
            clarity_navigate,
            clarity_set_bounds,
            data_dir_path,
            get_data_dir,
            set_data_dir,
            clear_data_dir_override,
        ])
        .run(tauri::generate_context!())
        .expect("error while running tauri application");
}
