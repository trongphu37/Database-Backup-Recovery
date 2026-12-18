<#
 Full logical backup of bookstore_db (Member 2).
 - mysqldump --single-transaction --no-tablespaces (consistent snapshot, no table locks)
 - Timestamped file: backups\YYYY-MM-DD\bookstore_db_full_YYYYMMDD_HHMMSS.sql
 - Records success/failure, elapsed time and file size in backups\backup_history.csv
 - Validates the dump (exit code, non-empty, "-- Dump completed" marker)
 Parameters: -Mode manual|scheduled   -Quiet
#>
param([ValidateSet('manual', 'scheduled')][string]$Mode = 'manual', [switch]$Quiet)
. (Join-Path $PSScriptRoot 'common.ps1')

function Write-Status($message, $color = 'Gray') { if (-not $Quiet) { Write-Host $message -ForegroundColor $color } }

$config = Read-BackupConfig
$mysqldump = Get-MysqlTool $config 'mysqldump'
$started = Get-Date
$dayDir = Join-Path $config.BackupDir $started.ToString('yyyy-MM-dd')
New-Item -ItemType Directory -Force -Path $dayDir | Out-Null
$baseName = '{0}_full_{1}' -f $config.DbName, $started.ToString('yyyyMMdd_HHmmss')
$outputFile = Join-Path $dayDir "$baseName.sql"
$suffix = 1
while (Test-Path $outputFile) { $outputFile = Join-Path $dayDir "${baseName}_$suffix.sql"; $suffix++ }

$history = Read-BackupHistory $config
$backupId = 1 + (@($history | ForEach-Object { [int]$_.backup_id }) + 0 | Measure-Object -Maximum).Maximum
$result = [pscustomobject]@{
    backup_id = $backupId; started_at = $started.ToString('yyyy-MM-dd HH:mm:ss'); database = $config.DbName
    mode = $Mode; file_path = $outputFile; file_size_bytes = 0; elapsed_seconds = 0
    binlog_file = ''; binlog_position = ''; status = 'failed'; error = ''
}

$optionFile = New-OptionFile $config
try {
    $exists = (Invoke-MysqlQuery $config $optionFile "SELECT COUNT(*) FROM information_schema.SCHEMATA WHERE SCHEMA_NAME = '$($config.DbName.Replace("'", ''))'")[0]
    if ($exists -ne '1') { throw "Database '$($config.DbName)' does not exist." }

    $versionText = (Invoke-Native $mysqldump @('--version')).Out -join ' '
    $helpText = (Invoke-Native $mysqldump @('--help')).Out -join "`n"
    $arguments = @("--defaults-extra-file=$optionFile", '--single-transaction', '--no-tablespaces',
        '--routines', '--triggers', '--hex-blob', '--default-character-set=utf8mb4', "--result-file=$outputFile")
    if ($versionText -notmatch 'MariaDB' -and $helpText -match 'set-gtid-purged') { $arguments += '--set-gtid-purged=OFF' }
    if ($config.RecordBinlog) {
        $arguments += $(if ($helpText -match '--source-data') { '--source-data=2' } else { '--master-data=2' })
        $arguments += '--flush-logs'
    }
    # No --databases: the dump has no CREATE DATABASE/USE, so it can be restored
    # into a separate schema such as bookstore_recovery (README section 7).
    $arguments += $config.DbName

    Write-Status "Backing up '$($config.DbName)' -> $outputFile" Cyan
    $stopwatch = [Diagnostics.Stopwatch]::StartNew()
    $dump = Invoke-Native $mysqldump $arguments
    $stopwatch.Stop()
    $result.elapsed_seconds = [math]::Round($stopwatch.Elapsed.TotalSeconds, 3)
    if ($dump.Code -ne 0) { throw $(if ($dump.Err) { $dump.Err } else { "mysqldump exited with code $($dump.Code)" }) }
    if (-not (Test-Path $outputFile) -or (Get-Item $outputFile).Length -eq 0) { throw 'The dump file is empty.' }
    $tail = Get-Content $outputFile -Tail 3 -Encoding UTF8
    if (-not ($tail -match '^-- Dump completed')) { throw "The dump file is incomplete ('-- Dump completed' marker not found)." }

    $result.file_size_bytes = (Get-Item $outputFile).Length
    $match = Get-Content $outputFile -TotalCount 100 -Encoding UTF8 |
        Select-String "(SOURCE|MASTER)_LOG_FILE='([^']+)',\s*(SOURCE|MASTER)_LOG_POS=(\d+)" | Select-Object -First 1
    if ($match) { $result.binlog_file = $match.Matches[0].Groups[2].Value; $result.binlog_position = $match.Matches[0].Groups[4].Value }
    $result.status = 'success'
} catch {
    $message = $_.Exception.Message
    if ($config.DbPassword) { $message = $message.Replace($config.DbPassword, '***') }
    $result.error = ($message -replace "[\r\n]+", ' ')
    if (Test-Path $outputFile) { Remove-Item $outputFile -Force }
} finally {
    Remove-Item $optionFile -Force -ErrorAction SilentlyContinue
}

Add-BackupHistory $config $result

if ($result.status -ne 'success') { Write-Status "BACKUP FAILED: $($result.error)" Red; exit 1 }
Write-Status ("SUCCESS  #{0}  {1}  |  {2}  |  {3} s" -f $result.backup_id, (Split-Path $outputFile -Leaf), (Format-Size $result.file_size_bytes), $result.elapsed_seconds) Green
if ($result.binlog_file) { Write-Status "Binary log position: $($result.binlog_file) : $($result.binlog_position)" }

# Retention policy: delete scheduled backups older than RETENTION_DAYS (manual backups are kept).
if ($Mode -eq 'scheduled' -and $config.RetentionDays -gt 0) {
    $limit = (Get-Date).AddDays(-$config.RetentionDays)
    foreach ($row in Read-BackupHistory $config) {
        if ($row.mode -ne 'scheduled' -or $row.status -ne 'success') { continue }
        if ([datetime]::ParseExact($row.started_at, 'yyyy-MM-dd HH:mm:ss', $null) -lt $limit -and (Test-Path $row.file_path)) {
            Remove-Item $row.file_path -Force
            Write-Status "Deleted old scheduled backup: $($row.file_path)"
        }
    }
}
exit 0
