# Backup Module (Member 2)

Full logical backup of `bookstore_db` with timestamped files, backup history,
elapsed time and file size, plus optional scheduled backups on Windows.

## Features

| Requirement | Implementation |
| --- | --- |
| Full backup | `mysqldump --single-transaction --no-tablespaces --routines --triggers` (consistent InnoDB snapshot, no table locks) |
| Timestamped files | `backups/YYYY-MM-DD/bookstore_db_full_YYYYMMDD_HHMMSS.sql` |
| Backup history | `backups/backup_history.csv` (ID, start time, mode, file, size, elapsed time, status, error) |
| Time and size | Measured for every backup; `6_measure_backup.bat` runs N backups and reports min/avg/max |
| Dump validation | Exit code, non-empty file and `-- Dump completed` marker are checked before reporting success |
| Scheduled backup (optional) | Windows Task Scheduler: daily at 23:00, every 5 or 60 minutes |
| Retention | Scheduled backups older than `RETENTION_DAYS` are deleted; manual backups are kept |
| Recovery compatibility | The dump has no `CREATE DATABASE` / `USE`, so Member 3 can restore it into a separate schema such as `bookstore_recovery` |
| Credentials | Read from the ignored `backup/config.env`; passed to MySQL through a temporary option file, never on the command line; masked in error messages |

## Files

```text
backup/
├── README.md
├── config.example.env      # copy to config.env (ignored by Git)
├── .gitignore
├── __init__.py
├── backup_service.py       # Python module + CLI (for the Flask backend)
├── test_backup_service.py  # pytest tests
└── windows/                # double-click scripts, no Python required
    ├── 1_full_backup.bat
    ├── 2_show_history.bat
    ├── 3_enable_auto_backup.bat
    ├── 4_disable_auto_backup.bat
    ├── 5_auto_backup_status.bat
    ├── 6_measure_backup.bat
    ├── common.ps1
    ├── full_backup.ps1
    ├── show_history.ps1
    ├── schedule_backup.ps1
    └── measure_backup.ps1
```

## Setup

1. Create and verify the baseline database as described in the root README (`database.sql`, `seed_data.sql`, `verify_data.sql`, `integrity_check.sql`).
2. Copy `backup/config.example.env` to `backup/config.env` and set `DB_PASSWORD` and, if `mysqldump` is not on PATH, `MYSQL_BIN_DIR` (for example `C:\Program Files\MySQL\MySQL Server 8.0\bin`).

## Usage

### Windows (no Python required)

Double-click the files in `backup/windows/`:

| File | Action |
| --- | --- |
| `1_full_backup.bat` | Manual full backup |
| `2_show_history.bat` | Show backup history and totals |
| `3_enable_auto_backup.bat` | Enable scheduled backup (1 = daily 23:00, 2 = every 5 min, 3 = every 60 min) |
| `4_disable_auto_backup.bat` | Disable scheduled backup |
| `5_auto_backup_status.bat` | Last and next scheduled run |
| `6_measure_backup.bat` | Run 5 backups and record min/avg/max time and file size in `backups/backup_measurements.csv` |

### Python (command line / backend integration)

```bash
python backup/backup_service.py                    # manual backup
python backup/backup_service.py --mode scheduled   # scheduled backup (applies retention)
python backup/backup_service.py --history          # show history
```

```python
from backup.backup_service import load_config, run_full_backup

result = run_full_backup(load_config())
# {'backup_id': 1, 'success': True, 'database': 'bookstore_db', 'mode': 'manual',
#  'file_path': '.../backups/2026-12-18/bookstore_db_full_20261218_162238.sql',
#  'file_size_bytes': 2892427, 'elapsed_seconds': 0.103, 'started_at': '2026-12-18 16:22:38',
#  'binlog_file': '', 'binlog_position': '', 'error': ''}
```

The Python module uses only the standard library. Endpoint names for the Flask
backend are still to be agreed with Member 4.

## Test results

Environment: Ubuntu 24.04, MySQL 8.0.46, PowerShell 7.7, baseline `bookstore_db` (75,005 rows, `mismatched_orders = 0`, `orphan_details = 0`).

| Test | Result |
| --- | --- |
| `pytest backup/test_backup_service.py` | 5 passed |
| Full backup (Python and PowerShell) | Success, 2.76 MB, 0.078–0.125 s over 8 runs |
| Restore the dump into a new schema `bookstore_recovery` | `CHECKSUM TABLE` of `orders` and `order_details` identical to `bookstore_db` |
| Missing database / wrong password | Reported as `failed` in history, no file left, password not shown |
| Retention | Only scheduled backups older than `RETENTION_DAYS` deleted |
| `RECORD_BINLOG_POSITION=1` | Binary log file and position recorded in history |

Task Scheduler scripts (`3_`, `4_`, `5_`) require Windows and were verified on Member 2's Windows machine with the previous version of these scripts; re-run them after merging and add screenshots to `docs/`.

## Limitations

- Logical backup (mysqldump) is slower than physical backup for very large databases.
- Backup files are not encrypted or copied off the machine.
- Scheduled tasks run only while the user is logged in and MySQL is running.
