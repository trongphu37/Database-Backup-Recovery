"""Recovery primitives for a single-operator, synthetic MySQL lab."""
from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

import pymysql

from backup.backup_service import BackupConfig, run_full_backup

ROOT = Path(__file__).resolve().parents[1]
EXPECTED = dict(categories=5, books=5000, customers=10000, orders=20000, order_details=40000)
CHECKS = [q.strip() for q in (ROOT / "integrity_check.sql").read_text(encoding="utf-8").split(";")
          if q.strip().upper().startswith("SELECT")]
FAILURES = {
    "delete": "DELETE FROM order_details WHERE detail_id=1",
    "update": "UPDATE orders SET total_amount=total_amount+1 WHERE order_id=1",
    "table": "DROP TABLE order_details",
    "database": "DROP DATABASE {target}",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def connect(cfg):
    return pymysql.connect(host=cfg.db_host, port=cfg.db_port, user=cfg.db_user,
                           password=cfg.db_password, autocommit=True, connect_timeout=5,
                           read_timeout=120, charset="utf8mb4")


def inspect_db(cur, schema):
    require(re.fullmatch(r"[a-zA-Z0-9_]{1,64}", schema), "Invalid schema name.")
    cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema=%s", (schema,))
    tables = {row[0] for row in cur}
    require(tables <= EXPECTED.keys(), "Unexpected table. Use a fresh bookstore lab.")
    result = {}
    for name in EXPECTED:
        if name not in tables:
            continue
        cur.execute(f"SHOW CREATE TABLE {schema}.{name}")
        ddl = cur.fetchone()[1]
        cur.execute(f"SELECT * FROM {schema}.{name} ORDER BY 1")
        digest = hashlib.sha256()
        for row in cur:
            digest.update(json.dumps(row, default=str).encode() + b"\n")
        result[name] = dict(rows=cur.rowcount, sha=digest.hexdigest(), ddl=ddl)
    checks = None
    example = {}
    if tables == EXPECTED.keys():
        cur.execute(f"USE {schema}")
        checks = []
        for statement in CHECKS:
            cur.execute(statement)
            checks.append(cur.fetchone()[0])
        cur.execute("SELECT total_amount FROM orders WHERE order_id=1")
        row = cur.fetchone()
        example["order_total"] = str(row[0]) if row else None
        cur.execute("SELECT COUNT(*) FROM order_details WHERE detail_id=1")
        example["detail_exists"] = bool(cur.fetchone()[0])
    return dict(tables=result, checks=checks, example=example)


def verify_base(base):
    require({k: v["rows"] for k, v in base["tables"].items()} == EXPECTED
            and base["checks"] == [0, 0], "Verify the bookstore seed and integrity checks first.")


def validate_dump(data, digest):
    """Check trusted Member 2 output before any DDL. Never accept web uploads."""
    require(hashlib.sha256(data).hexdigest() == digest, "Dump checksum changed. Take a fresh backup.")
    require(b"-- Dump completed" in data[-512:] and b"INSERT INTO" in data,
            "Incomplete backup. Take a new full backup.")
    require(not re.search(rb"(?im)^\s*(?:/\*!\d*\s*)?(?:USE\s|(?:CREATE|DROP|ALTER)\s+"
                          rb"(?:DATABASE|SCHEMA)\b|DELIMITER\b)", data),
            "Expected a single-schema bookstore dump without routines or database commands.")


@dataclass(frozen=True)
class Snapshot:
    path: Path
    sha: str
    base: dict

    def read(self):
        data = self.path.read_bytes()
        validate_dump(data, self.sha)
        return data


def backup(cfg, base):
    result = run_full_backup(cfg)
    require(result["success"], "Full backup failed. Check the MySQL tools and backup history.")
    path = Path(result["file_path"])
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    validate_dump(data, digest)
    path.with_suffix(".sql.sha256").write_text(digest + "\n", encoding="ascii")
    return Snapshot(path, digest, base), result


def import_sql(cfg, schema, data):
    """Input must be from the trusted local dump or private binary log."""
    command = [cfg.tool_path("mysql"), "--no-defaults", "--protocol=TCP",
               f"--host={cfg.db_host}", f"--port={cfg.db_port}", f"--user={cfg.db_user}",
               "--binary-mode", "--local-infile=0", "--default-character-set=utf8mb4", schema]
    env = dict(os.environ, MYSQL_PWD=cfg.db_password)
    subprocess.run(command, check=True, input=data, stdout=subprocess.DEVNULL,
                   stderr=subprocess.PIPE, env=env, timeout=180)


class RecoveryLab:
    """The caller never chooses a damage target. Ownership starts at CREATE success."""

    def __init__(self, cfg: BackupConfig):
        require(re.fullmatch(r"[a-zA-Z0-9_]{1,64}", cfg.db_name)
                and not cfg.db_name.lower().startswith("bookstore_test_"), "Invalid source schema.")
        self.cfg = cfg
        self._target = "bookstore_test_" + secrets.token_hex(5)
        self._owner = None

    @property
    def target(self):
        return self._target

    @property
    def owned(self):
        return self._owner is not None

    def _guard(self, cur, confirmation):
        require(confirmation == self.target and re.fullmatch(r"bookstore_test_[0-9a-f]{10}", self.target)
                and self.target != self.cfg.db_name, "Confirm the current test schema first.")
        cur.execute("SELECT @@server_uuid")
        owner = (cur.fetchone()[0], self.target)
        require(not self.owned or self._owner == owner, "MySQL instance changed. Restart the lab.")
        return owner

    def restore(self, cur, snapshot, confirmation):
        start = time.perf_counter()
        data = snapshot.read()
        owner = self._guard(cur, confirmation)
        if self.owned:
            cur.execute(f"DROP DATABASE IF EXISTS {self.target}")
            self._owner = None
        # No IF NOT EXISTS: never adopt a pre-existing schema.
        cur.execute(f"CREATE DATABASE {self.target}")
        self._owner = owner
        import_sql(self.cfg, self.target, data)
        elapsed = round((time.perf_counter() - start) * 1000, 2)
        recovered = inspect_db(cur, self.target)
        require(recovered == snapshot.base, "Restore verification failed. Check the backup and retry.")
        return recovered, elapsed

    def simulate(self, cur, action, confirmation, snapshot, before):
        require(action in FAILURES, "Unknown failure.")
        self._guard(cur, confirmation)
        require(self.owned and before == snapshot.base, "Restore a verified copy before each failure.")
        snapshot.read()  # Do not damage the copy if its recovery file is no longer intact.
        cur.execute(f"USE {self.target}")
        start = time.perf_counter()
        cur.execute(FAILURES[action].format(target=self.target))
        if action == "database":
            self._owner = None
        elapsed = round((time.perf_counter() - start) * 1000, 2)
        damaged = inspect_db(cur, self.target)
        expected = {"delete": {"order_details"}, "update": {"orders"},
                    "table": {"order_details"}, "database": set(EXPECTED)}
        changed = {k for k, v in before["tables"].items() if damaged["tables"].get(k) != v}
        require(changed == expected[action], "Unexpected failure result. Restore a fresh copy.")
        return damaged, elapsed
