# run_daily.ps1 -- activates venv and runs the triage automation
$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot
& "$PSScriptRoot\.venv\Scripts\python.exe" -m clarity_triage.main
