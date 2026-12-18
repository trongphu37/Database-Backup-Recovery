"""Tests for the backup module. They need a reachable MySQL server with the
baseline bookstore_db (settings from backup/config.env or environment
variables) and are skipped otherwise.

    python -m pytest backup/test_backup_service.py -v
"""
import csv
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from backup.backup_service import (BackupConfig, apply_retention_policy, load_config,  # noqa: E402
                                   read_backup_history, run_full_backup)


@pytest.fixture
def config(tmp_path):
    cfg = load_config()
    cfg.backup_dir = tmp_path / "backups"
    probe = run_full_backup(cfg)
    if not probe["success"]:
        pytest.skip(f"MySQL / {cfg.db_name} not available: {probe['error']}")
    return cfg


def test_full_backup_creates_valid_timestamped_dump(config):
    result = run_full_backup(config)
    path = Path(result["file_path"])
    assert result["success"] is True
    assert path.exists() and path.stat().st_size == result["file_size_bytes"] > 0
    assert path.parent.name == datetime.now().strftime("%Y-%m-%d")
    assert path.name.startswith(f"{config.db_name}_full_")
    text = path.read_text(encoding="utf-8")
    assert "CREATE TABLE `order_details`" in text
    assert "CREATE DATABASE" not in text      # restorable into bookstore_recovery
    assert text.rstrip().splitlines()[-1].startswith("-- Dump completed")
    assert result["elapsed_seconds"] > 0


def test_history_records_every_backup(config):
    before = len(read_backup_history(config))
    run_full_backup(config, mode="scheduled")
    rows = read_backup_history(config)
    assert len(rows) == before + 1
    assert rows[-1]["mode"] == "scheduled" and rows[-1]["status"] == "success"


def test_missing_database_reports_failure_without_file(config):
    config.db_name = "database_that_does_not_exist"
    result = run_full_backup(config)
    assert result["success"] is False
    assert "does not exist" in result["error"]
    assert not Path(result["file_path"]).exists()
    assert read_backup_history(config)[-1]["status"] == "failed"


def test_wrong_password_is_not_exposed(config):
    config.db_password = "Wrong-Secret-123"
    result = run_full_backup(config)
    assert result["success"] is False
    assert "Wrong-Secret-123" not in result["error"]


def test_retention_deletes_only_old_scheduled_backups(config):
    manual = run_full_backup(config, mode="manual")
    scheduled = run_full_backup(config, mode="scheduled")
    history_file = config.backup_dir / "backup_history.csv"
    rows = read_backup_history(config)
    old = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d %H:%M:%S")
    for row in rows:
        if row["file_path"] in (manual["file_path"], scheduled["file_path"]):
            row["started_at"] = old
    with open(history_file, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    deleted = apply_retention_policy(config)
    assert deleted == [scheduled["file_path"]]
    assert Path(manual["file_path"]).exists()
