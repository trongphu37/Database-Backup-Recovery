"""Restore a trusted, previously saved Member 2 dump to a brand-new lab schema."""
import argparse
import getpass
import os
import sys
from pathlib import Path
import subprocess

import pymysql

from backup.backup_service import load_config
from recovery.service import RecoveryLab, Snapshot, connect, inspect_db, verify_base


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dump", type=Path, help="Trusted bookstore .sql file from the backup module")
    parser.add_argument("--sha256", required=True, help="Previously recorded SHA-256 of the trusted dump")
    parser.add_argument("--config", help="Member 2 config.env path")
    args = parser.parse_args()
    cfg = load_config(args.config)
    lab = RecoveryLab(cfg)
    print(f"Import {args.dump.name} on {cfg.db_host}:{cfg.db_port} into NEW schema {lab.target}.")
    if input("Only use trusted SQL. Type the new schema name to confirm: ") != lab.target:
        sys.exit("Cancelled.")
    if not cfg.db_password and "DB_PASSWORD" not in os.environ:
        cfg.db_password = getpass.getpass("MySQL password: ")
    try:
        with connect(cfg) as conn, conn.cursor() as cur:
            base = inspect_db(cur, cfg.db_name)
            verify_base(base)
            snapshot = Snapshot(args.dump, args.sha256.lower(), base)
            _, ms = lab.restore(cur, snapshot, lab.target)
            if inspect_db(cur, cfg.db_name) != base:
                sys.exit("Verification failed: source changed during restore.")
            print(f"Verified {lab.target} in {ms} ms of restore time. Five tables, 75,005 rows.")
    except ValueError as exc:
        sys.exit(str(exc))
    except (OSError, subprocess.SubprocessError, pymysql.MySQLError):
        sys.exit("Recovery failed. Check the file, MySQL login, privileges and mysql client.")


if __name__ == "__main__":
    main()
