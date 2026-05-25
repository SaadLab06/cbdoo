$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

# Ensure binaries output directory exists
$binDir = "cbdoo-desktop\src-tauri\binaries"
if (-not (Test-Path $binDir)) {
    New-Item -ItemType Directory -Force $binDir | Out-Null
}

& ".venv\Scripts\python.exe" -m PyInstaller `
  --onefile `
  --name "clarity-sidecar-x86_64-pc-windows-msvc" `
  --add-data "config.toml;." `
  --hidden-import "clarity_triage" `
  --hidden-import "clarity_triage.config" `
  --hidden-import "clarity_triage.storage" `
  --hidden-import "clarity_triage.normalize" `
  --hidden-import "clarity_triage.analyze" `
  --hidden-import "clarity_triage.clarity_api" `
  --hidden-import "clarity_triage.report" `
  -p . `
  sidecar_main.py

$src = "dist\clarity-sidecar-x86_64-pc-windows-msvc.exe"
$dst = "$binDir\clarity-sidecar-x86_64-pc-windows-msvc.exe"

if (Test-Path $src) {
    Move-Item -Force $src $dst
    Write-Host "Sidecar built and placed at: $dst"
} else {
    Write-Error "Build failed: $src not found"
}
