# Runs the backup every 30 minutes on this computer, also on battery, and once right now.
$s = Join-Path $PSScriptRoot "backup.ps1"
$a = New-ScheduledTaskAction -Execute "conhost.exe" -Argument "--headless powershell.exe -NoProfile -ExecutionPolicy Bypass -File `"$s`""
$t = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 30)
$o = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Seconds 0)
Register-ScheduledTask -TaskName "Wedding photos backup" -Action $a -Trigger $t -Settings $o -Force | Out-Null
Get-ScheduledTask -TaskName "Wedding photos backup" | Select-Object TaskName, State | Out-String | Write-Output
