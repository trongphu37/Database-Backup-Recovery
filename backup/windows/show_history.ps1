# Show the backup history recorded in backups\backup_history.csv
param([int]$Last = 30)
. (Join-Path $PSScriptRoot 'common.ps1')
$config = Read-BackupConfig
$rows = Read-BackupHistory $config
if (-not $rows) { Write-Host "No backup history yet ($($config.BackupDir)\backup_history.csv)."; exit 0 }
Write-Host "BACKUP HISTORY - $($config.BackupDir)\backup_history.csv" -ForegroundColor Cyan
$rows | Select-Object -Last $Last | ForEach-Object {
    [pscustomobject]@{
        ID = $_.backup_id; 'Started at' = $_.started_at; Mode = $_.mode
        File = Split-Path $_.file_path -Leaf; Size = Format-Size ([double]$_.file_size_bytes)
        Seconds = $_.elapsed_seconds; Status = $_.status
        'File exists' = $(if ($_.status -eq 'success') { if (Test-Path $_.file_path) { 'yes' } else { 'deleted' } } else { '-' })
    }
} | Format-Table -AutoSize | Out-String -Width 250 | Write-Host
$ok = @($rows | Where-Object status -eq 'success')
$avg = if ($ok) { ($ok | ForEach-Object { [double]$_.elapsed_seconds } | Measure-Object -Average).Average } else { 0 }
$total = ($ok | ForEach-Object { [double]$_.file_size_bytes } | Measure-Object -Sum).Sum
Write-Host ("Total: {0} | success: {1} | failed: {2} | average time: {3:N3} s | total size: {4}" -f $rows.Count, $ok.Count, ($rows.Count - $ok.Count), $avg, (Format-Size $total))
