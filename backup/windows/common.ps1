# Shared helpers for the Windows backup scripts. Settings are read from
# backup/config.env (copy config.example.env first). No credentials in code.
$ErrorActionPreference = 'Stop'
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch {}

$BackupModuleDir = Split-Path $PSScriptRoot -Parent
$RepoRoot = Split-Path $BackupModuleDir -Parent
$IsWin = ($env:OS -eq 'Windows_NT')
# Windows PowerShell 5.1 needs -NoTypeInformation; PowerShell 7 does not
$CsvOptions = @{}
if ($PSVersionTable.PSVersion.Major -lt 6) { $CsvOptions.NoTypeInformation = $true }
$HistoryFields = 'backup_id', 'started_at', 'database', 'mode', 'file_path', 'file_size_bytes',
    'elapsed_seconds', 'binlog_file', 'binlog_position', 'status', 'error'

function Read-BackupConfig {
    $path = Join-Path $BackupModuleDir 'config.env'
    if (-not (Test-Path $path)) { $path = Join-Path $BackupModuleDir 'config.example.env' }
    $values = @{}
    foreach ($line in Get-Content $path -Encoding UTF8) {
        $line = $line.Trim()
        if (-not $line -or $line.StartsWith('#') -or -not $line.Contains('=')) { continue }
        $key, $value = $line.Split('=', 2)
        $values[$key.Trim()] = $value.Trim().Trim('"').Trim("'")
    }
    foreach ($key in 'DB_HOST', 'DB_PORT', 'DB_USER', 'DB_PASSWORD', 'DB_NAME', 'BACKUP_DIR',
                     'MYSQL_BIN_DIR', 'RETENTION_DAYS', 'RECORD_BINLOG_POSITION') {
        $envValue = [Environment]::GetEnvironmentVariable($key)
        if ($null -ne $envValue) { $values[$key] = $envValue }
    }
    $backupDir = if ($values['BACKUP_DIR']) { $values['BACKUP_DIR'] } else { 'backups' }
    if (-not [IO.Path]::IsPathRooted($backupDir)) { $backupDir = Join-Path $RepoRoot $backupDir }
    return [pscustomobject]@{
        DbHost       = if ($values['DB_HOST']) { $values['DB_HOST'] } else { '127.0.0.1' }
        DbPort       = if ($values['DB_PORT']) { [int]$values['DB_PORT'] } else { 3306 }
        DbUser       = if ($values['DB_USER']) { $values['DB_USER'] } else { 'root' }
        DbPassword   = [string]$values['DB_PASSWORD']
        DbName       = if ($values['DB_NAME']) { $values['DB_NAME'] } else { 'bookstore_db' }
        BackupDir    = $backupDir
        MysqlBinDir  = [string]$values['MYSQL_BIN_DIR']
        RetentionDays = if ($values['RETENTION_DAYS']) { [int]$values['RETENTION_DAYS'] } else { 7 }
        RecordBinlog = ($values['RECORD_BINLOG_POSITION'] -in '1', 'true', 'yes')
    }
}

function Get-MysqlTool($config, [string]$name) {
    $exe = if ($IsWin) { "$name.exe" } else { $name }
    if ($config.MysqlBinDir) {
        $candidate = Join-Path $config.MysqlBinDir $exe
        if (Test-Path $candidate) { return $candidate }
    }
    $command = Get-Command $name -ErrorAction SilentlyContinue
    if ($command) { return $command.Source }
    throw "'$exe' was not found. Set MYSQL_BIN_DIR in backup\config.env (for example C:\Program Files\MySQL\MySQL Server 8.0\bin)."
}

# Credentials go into a temporary option file, never onto the command line.
function New-OptionFile($config) {
    $path = [IO.Path]::GetTempFileName()
    $escaped = $config.DbPassword.Replace('\', '\\').Replace('"', '\"')
    $text = "[client]`nhost=$($config.DbHost)`nport=$($config.DbPort)`nuser=$($config.DbUser)`npassword=`"$escaped`"`n"
    [IO.File]::WriteAllText($path, $text, (New-Object Text.UTF8Encoding $false))
    return $path
}

# Run a native command and return exit code, stdout lines and stderr text.
function Invoke-Native([string]$exe, [string[]]$arguments) {
    $previous = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
    $out = @(); $err = @()
    & $exe @arguments 2>&1 | ForEach-Object {
        if ($_ -is [System.Management.Automation.ErrorRecord]) { $err += $_.ToString() } else { $out += $_ }
    }
    $code = $LASTEXITCODE
    $ErrorActionPreference = $previous
    return @{ Code = $code; Out = $out; Err = (($err | Where-Object { $_ }) -join "`n") }
}

function Invoke-MysqlQuery($config, [string]$optionFile, [string]$sql) {
    $r = Invoke-Native (Get-MysqlTool $config 'mysql') @("--defaults-extra-file=$optionFile", '-N', '-B', '-e', $sql)
    if ($r.Code -ne 0) { throw "MySQL error: $($r.Err)" }
    return , @($r.Out)
}

function Read-BackupHistory($config) {
    $path = Join-Path $config.BackupDir 'backup_history.csv'
    if (-not (Test-Path $path)) { return @() }
    return @(Import-Csv $path -Encoding UTF8)
}

function Add-BackupHistory($config, $row) {
    $path = Join-Path $config.BackupDir 'backup_history.csv'
    $ordered = [ordered]@{}
    foreach ($field in $HistoryFields) { $ordered[$field] = $row.$field }
    $line = [pscustomobject]$ordered
    if (-not (Test-Path $path)) {
        $line | ConvertTo-Csv @CsvOptions | Set-Content -Path $path -Encoding UTF8
    } else {
        $line | ConvertTo-Csv @CsvOptions | Select-Object -Skip 1 | Add-Content -Path $path -Encoding UTF8
    }
}

function Format-Size([double]$bytes) {
    if ($bytes -ge 1MB) { '{0:N2} MB' -f ($bytes / 1MB) } elseif ($bytes -ge 1KB) { '{0:N1} KB' -f ($bytes / 1KB) } else { "$bytes B" }
}
