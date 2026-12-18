<#
 Enable / disable / inspect automatic backups with Windows Task Scheduler.
   -Action enable -Schedule daily -At 23:00
   -Action enable -Schedule minutes -IntervalMinutes 5     (for demonstrations)
   -Action disable
   -Action status
#>
param([ValidateSet('enable', 'disable', 'status')][string]$Action = 'status',
      [ValidateSet('daily', 'minutes')][string]$Schedule = 'daily',
      [string]$At = '23:00', [int]$IntervalMinutes = 60)
. (Join-Path $PSScriptRoot 'common.ps1')
$config = Read-BackupConfig
$taskName = "MySQL_AutoBackup_$($config.DbName)"
$script = Join-Path $PSScriptRoot 'full_backup.ps1'

switch ($Action) {
    'enable' {
        $taskAction = New-ScheduledTaskAction -Execute 'powershell.exe' `
            -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$script`" -Mode scheduled -Quiet" `
            -WorkingDirectory $PSScriptRoot
        if ($Schedule -eq 'daily') {
            $trigger = New-ScheduledTaskTrigger -Daily -At $At
            $description = "every day at $At"
        } else {
            $trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) `
                -RepetitionInterval (New-TimeSpan -Minutes $IntervalMinutes) -RepetitionDuration (New-TimeSpan -Days 3650)
            $description = "every $IntervalMinutes minutes"
        }
        $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
        Register-ScheduledTask -TaskName $taskName -Action $taskAction -Trigger $trigger -Settings $settings `
            -Description "Automatic full backup of $($config.DbName)" -Force | Out-Null
        Write-Host "Automatic backup ENABLED ($taskName), $description." -ForegroundColor Green
        Write-Host 'Check it in Task Scheduler (taskschd.msc) > Task Scheduler Library.'
    }
    'disable' {
        if (Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue) {
            Unregister-ScheduledTask -TaskName $taskName -Confirm:$false
            Write-Host "Automatic backup DISABLED ($taskName)." -ForegroundColor Yellow
        } else { Write-Host 'Automatic backup is not enabled.' }
    }
    'status' {
        $task = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
        if (-not $task) { Write-Host 'Automatic backup is DISABLED.'; break }
        $info = $task | Get-ScheduledTaskInfo
        Write-Host "Automatic backup is ENABLED ($taskName)"
        Write-Host "  Last run : $($info.LastRunTime)  (result $($info.LastTaskResult), 0 = success)"
        Write-Host "  Next run : $($info.NextRunTime)"
    }
}
