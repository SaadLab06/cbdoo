# setup_task.ps1 -- registers a daily Windows Scheduled Task (run only when logged on)
$taskName = "ClarityTriage-cbdoo"
$script   = Join-Path $PSScriptRoot "run_daily.ps1"
$action   = New-ScheduledTaskAction -Execute "powershell.exe" `
            -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$script`""
$trigger  = New-ScheduledTaskTrigger -Daily -At 9:00AM
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -DontStopOnIdleEnd

Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger `
  -Settings $settings -Description "Daily Microsoft Clarity triage report for cbdoo" -Force

Write-Host "Registered scheduled task '$taskName' (daily 9:00 AM)."
