"""Full logical backup module for bookstore_db (Member 2).

Implements the integration contract from the project README: configurable
host, port, user, database and backup path; returns success/failure, elapsed
time, file size and a useful error message without exposing credentials.

Usage (CLI):
    python backup/backup_service.py                # manual full backup
    python backup/backup_service.py --mode scheduled
    python backup/backup_service.py --history

Usage (Python / Flask backend):
    from backup.backup_service import load_config, run_full_backup
    result = run_full_backup(load_config())
"""
from __future__ import annotations

import argparse
import csv
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
from pathlib import Path

BACKUP_MODULE_DIR = Path(__file__).resolve().parent
REPO_ROOT = BACKUP_MODULE_DIR.parent
HISTORY_FILE_NAME = "backup_history.csv"
HISTORY_FIELDS = [
    "backup_id", "started_at", "database", "mode", "file_path", "file_size_bytes",
    "elapsed_seconds", "binlog_file", "binlog_position", "status", "error",
]
DUMP_COMPLETED_MARKER = b"-- Dump completed"


@dataclass
class BackupConfig:
    db_host: str = "127.0.0.1"
    db_port: int = 3306
    db_user: str = "root"
    db_password: str = ""
    db_name: str = "bookstore_db"
    backup_dir: Path = REPO_ROOT / "backups"
    mysql_bin_dir: str = ""
    retention_days: int = 7
    record_binlog_position: bool = False

    def tool_path(self, name: str) -> str:
        """Return the full path of mysql / mysqldump."""
        exe = name + (".exe" if os.name == "nt" else "")
        if self.mysql_bin_dir:
            candidate = Path(self.mysql_bin_dir) / exe
            if candidate.exists():
                return str(candidate)
        found = shutil.which(name)
        if not found:
            raise FileNotFoundError(
                f"'{exe}' was not found. Add the MySQL bin folder to PATH or set MYSQL_BIN_DIR.")
        return found


def _read_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def load_config(env_file: str | os.PathLike | None = None) -> BackupConfig:
    """Load settings from backup/config.env, overridden by environment variables."""
    values = _read_env_file(Path(env_file) if env_file else BACKUP_MODULE_DIR / "config.env")
    for key in ("DB_HOST", "DB_PORT", "DB_USER", "DB_PASSWORD", "DB_NAME", "BACKUP_DIR",
                "MYSQL_BIN_DIR", "RETENTION_DAYS", "RECORD_BINLOG_POSITION"):
        if key in os.environ:
            values[key] = os.environ[key]
    cfg = BackupConfig()
    cfg.db_host = values.get("DB_HOST", cfg.db_host)
    cfg.db_port = int(values.get("DB_PORT", cfg.db_port))
    cfg.db_user = values.get("DB_USER", cfg.db_user)
    cfg.db_password = values.get("DB_PASSWORD", cfg.db_password)
    cfg.db_name = values.get("DB_NAME", cfg.db_name)
    backup_dir = Path(values.get("BACKUP_DIR", "backups"))
    cfg.backup_dir = backup_dir if backup_dir.is_absolute() else REPO_ROOT / backup_dir
    cfg.mysql_bin_dir = values.get("MYSQL_BIN_DIR", "")
    cfg.retention_days = int(values.get("RETENTION_DAYS", cfg.retention_days))
    cfg.record_binlog_position = values.get("RECORD_BINLOG_POSITION", "0").strip() in ("1", "true", "yes")
    return cfg


def _write_option_file(cfg: BackupConfig) -> str:
    """Write credentials to a temporary MySQL option file so that the password
    never appears on the command line or in the process list."""
    escaped = cfg.db_password.replace("\\", "\\\\").replace('"', '\\"')
    fd, path = tempfile.mkstemp(prefix="mysql_", suffix=".cnf")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(f'[client]\nhost={cfg.db_host}\nport={cfg.db_port}\nuser={cfg.db_user}\npassword="{escaped}"\n')
    return path


def _run_mysql_query(cfg: BackupConfig, option_file: str, sql: str) -> str:
    cmd = [cfg.tool_path("mysql"), f"--defaults-extra-file={option_file}", "-N", "-B", "-e", sql]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip())
    return result.stdout.strip()


def _build_dump_command(cfg: BackupConfig, option_file: str, output_file: Path) -> list[str]:
    mysqldump = cfg.tool_path("mysqldump")
    version = subprocess.run([mysqldump, "--version"], capture_output=True, text=True).stdout
    help_text = subprocess.run([mysqldump, "--help"], capture_output=True, text=True).stdout
    cmd = [
        mysqldump, f"--defaults-extra-file={option_file}",
        "--single-transaction",       # consistent InnoDB snapshot without locking tables
        "--no-tablespaces",           # does not require the PROCESS privilege
        "--routines", "--triggers",
        "--hex-blob", "--default-character-set=utf8mb4",
        f"--result-file={output_file}",
    ]
    if "MariaDB" not in version and "set-gtid-purged" in help_text:
        cmd.append("--set-gtid-purged=OFF")
    if cfg.record_binlog_position:
        cmd += ["--source-data=2" if "--source-data" in help_text else "--master-data=2", "--flush-logs"]
    # The database name is passed without --databases, so the dump contains no
    # CREATE DATABASE / USE statement and can be restored into a separate schema
    # such as bookstore_recovery (README section 7, step 5).
    cmd.append(cfg.db_name)
    return cmd


def _read_binlog_position(dump_file: Path) -> tuple[str, str]:
    pattern = re.compile(r"(?:SOURCE|MASTER)_LOG_FILE='([^']+)',\s*(?:SOURCE|MASTER)_LOG_POS=(\d+)")
    with open(dump_file, encoding="utf-8", errors="replace") as f:
        for index, line in enumerate(f):
            match = pattern.search(line)
            if match:
                return match.group(1), match.group(2)
            if index > 100:
                break
    return "", ""


def _dump_is_complete(dump_file: Path) -> bool:
    """A valid mysqldump file ends with '-- Dump completed on ...'."""
    if not dump_file.exists() or dump_file.stat().st_size == 0:
        return False
    with open(dump_file, "rb") as f:
        f.seek(max(0, dump_file.stat().st_size - 512))
        return DUMP_COMPLETED_MARKER in f.read()


def _history_path(cfg: BackupConfig) -> Path:
    return cfg.backup_dir / HISTORY_FILE_NAME


def read_backup_history(cfg: BackupConfig) -> list[dict]:
    path = _history_path(cfg)
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def _append_history(cfg: BackupConfig, row: dict) -> None:
    path = _history_path(cfg)
    is_new = not path.exists()
    with open(path, "a", newline="", encoding="utf-8-sig" if is_new else "utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=HISTORY_FIELDS)
        if is_new:
            writer.writeheader()
        writer.writerow({k: row.get(k, "") for k in HISTORY_FIELDS})


def run_full_backup(cfg: BackupConfig, mode: str = "manual") -> dict:
    """Create a full logical backup and return the result as a dictionary:
    success, file_path, file_size_bytes, elapsed_seconds, started_at, error."""
    if mode not in ("manual", "scheduled"):
        raise ValueError("mode must be 'manual' or 'scheduled'")
    started = datetime.now()
    day_dir = cfg.backup_dir / started.strftime("%Y-%m-%d")
    day_dir.mkdir(parents=True, exist_ok=True)
    base_name = f"{cfg.db_name}_full_{started.strftime('%Y%m%d_%H%M%S')}"
    output_file = day_dir / f"{base_name}.sql"
    suffix = 1
    while output_file.exists():
        output_file = day_dir / f"{base_name}_{suffix}.sql"
        suffix += 1

    history = read_backup_history(cfg)
    backup_id = max((int(r["backup_id"]) for r in history if r.get("backup_id", "").isdigit()), default=0) + 1
    result = {"backup_id": backup_id, "success": False, "database": cfg.db_name, "mode": mode,
              "file_path": str(output_file), "file_size_bytes": 0, "elapsed_seconds": 0.0,
              "started_at": started.strftime("%Y-%m-%d %H:%M:%S"), "binlog_file": "",
              "binlog_position": "", "error": ""}

    option_file = _write_option_file(cfg)
    try:
        exists = _run_mysql_query(
            cfg, option_file,
            f"SELECT COUNT(*) FROM information_schema.SCHEMATA WHERE SCHEMA_NAME = '{cfg.db_name.replace(chr(39), '')}'")
        if exists != "1":
            raise RuntimeError(f"Database '{cfg.db_name}' does not exist.")
        cmd = _build_dump_command(cfg, option_file, output_file)
        timer = time.perf_counter()
        process = subprocess.run(cmd, capture_output=True, text=True)
        result["elapsed_seconds"] = round(time.perf_counter() - timer, 3)
        if process.returncode != 0:
            raise RuntimeError(process.stderr.strip() or f"mysqldump exited with code {process.returncode}")
        if not _dump_is_complete(output_file):
            raise RuntimeError("The dump file is empty or incomplete ('-- Dump completed' marker not found).")
        result["file_size_bytes"] = output_file.stat().st_size
        result["binlog_file"], result["binlog_position"] = _read_binlog_position(output_file)
        result["success"] = True
    except Exception as exc:  # noqa: BLE001 - every failure is reported to the caller
        result["error"] = str(exc).replace(cfg.db_password, "***") if cfg.db_password else str(exc)
        if output_file.exists():
            output_file.unlink()
    finally:
        os.remove(option_file)

    _append_history(cfg, {**result, "status": "success" if result["success"] else "failed"})
    if result["success"] and mode == "scheduled":
        result["deleted_old_backups"] = apply_retention_policy(cfg)
    return result


def apply_retention_policy(cfg: BackupConfig) -> list[str]:
    """Delete scheduled backup files older than retention_days. Manual backups are kept."""
    if cfg.retention_days <= 0:
        return []
    limit = datetime.now() - timedelta(days=cfg.retention_days)
    deleted = []
    for row in read_backup_history(cfg):
        if row.get("mode") != "scheduled" or row.get("status") != "success":
            continue
        try:
            started = datetime.strptime(row["started_at"], "%Y-%m-%d %H:%M:%S")
        except (KeyError, ValueError):
            continue
        path = Path(row.get("file_path", ""))
        if started < limit and path.exists():
            path.unlink()
            deleted.append(str(path))
    return deleted


def _format_size(size: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024
    return f"{size:.1f} GB"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Full logical backup of bookstore_db")
    parser.add_argument("--mode", choices=["manual", "scheduled"], default="manual")
    parser.add_argument("--history", action="store_true", help="show backup history and exit")
    parser.add_argument("--config", help="path to a config.env file")
    args = parser.parse_args(argv)
    cfg = load_config(args.config)
    if args.history:
        rows = read_backup_history(cfg)
        for r in rows:
            print(f"{r['backup_id']:>4}  {r['started_at']}  {r['mode']:<9}  {r['status']:<7}  "
                  f"{_format_size(float(r['file_size_bytes'] or 0)):>10}  {r['elapsed_seconds']:>7} s  "
                  f"{Path(r['file_path']).name}")
        ok = [r for r in rows if r["status"] == "success"]
        if ok:
            avg = sum(float(r["elapsed_seconds"]) for r in ok) / len(ok)
            print(f"Total: {len(rows)} | success: {len(ok)} | average: {avg:.3f} s")
        return 0
    result = run_full_backup(cfg, args.mode)
    if result["success"]:
        print(f"SUCCESS #{result['backup_id']}  {result['file_path']}  "
              f"{_format_size(result['file_size_bytes'])}  {result['elapsed_seconds']} s")
        return 0
    print(f"FAILED: {result['error']}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
