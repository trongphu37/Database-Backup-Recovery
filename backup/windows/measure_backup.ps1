<#
 Measure backup performance: run N full backups of the current database and
 report min / average / max elapsed time and file size. Does not modify data.
 Output: backups\backup_measurements.csv
#>
param([int]$Runs = 5)
. (Join-Path $PSScriptRoot 'common.ps1')
$config = Read-BackupConfig
$optionFile = New-OptionFile $config
try {
    $db = $config.DbName.Replace('`', '')
    $countSql = (@('categories', 'books', 'customers', 'orders', 'order_details') |
        ForEach-Object { "(SELECT COUNT(*) FROM ``$db``.``$_``)" }) -join ' + '
    $rowCount = (Invoke-MysqlQuery $config $optionFile "SELECT $countSql")[0]
} finally { Remove-Item $optionFile -Force -ErrorAction SilentlyContinue }
Write-Host "Database $($config.DbName): $rowCount rows. Running $Runs backups..." -ForegroundColor Cyan
$measurements = @()
for ($i = 1; $i -le $Runs; $i++) {
    & (Join-Path $PSScriptRoot 'full_backup.ps1') -Mode manual -Quiet
    $last = Read-BackupHistory $config | Select-Object -Last 1
    $measurements += [pscustomobject]@{
        run = $i; measured_at = $last.started_at; database = $config.DbName; total_rows = $rowCount
        elapsed_seconds = $last.elapsed_seconds; file_size_bytes = $last.file_size_bytes; status = $last.status
    }
    Write-Host ("  run {0}: {1} s, {2}, {3}" -f $i, $last.elapsed_seconds, (Format-Size ([double]$last.file_size_bytes)), $last.status)
}
$ok = @($measurements | Where-Object status -eq 'success')
if ($ok) {
    $t = $ok | ForEach-Object { [double]$_.elapsed_seconds } | Measure-Object -Minimum -Average -Maximum
    Write-Host ("Elapsed time: min {0:N3} s | average {1:N3} s | max {2:N3} s" -f $t.Minimum, $t.Average, $t.Maximum) -ForegroundColor Green
    Write-Host ("File size: {0}" -f (Format-Size ([double]$ok[-1].file_size_bytes))) -ForegroundColor Green
}
$output = Join-Path $config.BackupDir 'backup_measurements.csv'
$exists = Test-Path $output
$csv = $measurements | ConvertTo-Csv @CsvOptions
if ($exists) { $csv | Select-Object -Skip 1 | Add-Content $output -Encoding UTF8 } else { $csv | Set-Content $output -Encoding UTF8 }
Write-Host "Saved: $output"
