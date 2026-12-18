"""Reproducible recovery measurements and a position-based binary log exercise."""
from __future__ import annotations

import csv
import json
import re
import subprocess
import time
from dataclasses import replace
from datetime import datetime

from recovery.service import (FAILURES, RecoveryLab, backup, connect, import_sql,
                              inspect_db, require, verify_base)


def coordinates(cur):
    cur.execute("SHOW BINARY LOG STATUS")
    name, pos, *_ = cur.fetchone()
    return name, int(pos)


def stock(cur, schema):
    cur.execute(f"SELECT stock FROM {schema}.books WHERE book_id=1")
    return cur.fetchone()[0]


def point_in_time(cfg, data_dir, source):
    """Use a separate, disposable copy on the private server only. No uploaded logs."""
    require(data_dir is not None, "Use the isolated MySQL 8.4 demo for log replay.")
    lab = RecoveryLab(cfg)
    target = lab.target
    with connect(cfg) as conn, conn.cursor() as cur:
        cur.execute("SELECT @@datadir, @@log_bin, @@binlog_format")
        folder, enabled, mode = cur.fetchone()
        require(data_dir.samefile(folder) and enabled and mode == "ROW",
                "The isolated demo requires row-based binary logging.")
        lab.restore(cur, source, target)
        # The log events must name this same disposable schema, never bookstore_db.
        log_cfg = replace(cfg, db_name=target, record_binlog_position=True,
                          backup_dir=cfg.backup_dir / "pitr")
        snapshot, meta = backup(log_cfg, source.base)
        name = meta["binlog_file"]
        require(re.fullmatch(r"booklog\.\d+", name) and meta["binlog_position"].isdigit(),
                "Backup coordinates unavailable. Restart the private server.")
        start = int(meta["binlog_position"])
        original = stock(cur, target)
        cur.execute(f"USE {target}")
        cur.execute("UPDATE books SET stock=stock+5 WHERE book_id=1")
        log, stop = coordinates(cur)
        valid = stock(cur, target)
        wanted = inspect_db(cur, target)
        cur.execute("UPDATE books SET stock=0 WHERE book_id=1")
        damaged = stock(cur, target)
        end_log, end = coordinates(cur)
        require(name == log == end_log and start < stop < end,
                "Binary log rotated or no events recorded. Retry this exercise.")
        cur.execute("FLUSH BINARY LOGS")  # read a closed file
        command = [cfg.tool_path("mysqlbinlog"), "--no-defaults", "--skip-gtids",
                   f"--database={target}", f"--start-position={start}", f"--stop-position={stop}",
                   str(data_dir / name)]
        events = subprocess.run(command, capture_output=True, timeout=60, check=True).stdout
        require(b"BINLOG " in events and target.encode() in events, "No stock event in the log range.")
        _, restore_ms = lab.restore(cur, snapshot, target)
        full = stock(cur, target)
        timer = time.perf_counter()
        import_sql(cfg, target, events)
        replay_ms = round(1000 * (time.perf_counter() - timer), 2)
        recovered = stock(cur, target)
        require(full == original and valid == original + 5 and damaged == 0 and recovered == valid
                and inspect_db(cur, target) == wanted and inspect_db(cur, cfg.db_name) == source.base,
                "Point-in-time verification failed. Restart the private demo.")
        return dict(log=name, start=start, stop=stop, end=end, original=original,
                    valid=valid, damaged=damaged, full=full, recovered=recovered,
                    restore_ms=restore_ms, replay_ms=replay_ms, verified=True)


def run_checks(cfg, data_dir):
    folder = cfg.backup_dir / datetime.now().strftime("trial_%Y%m%d_%H%M%S_%f")
    folder.mkdir(parents=True)
    lab = RecoveryLab(cfg)
    with connect(cfg) as conn, conn.cursor() as cur:
        base = inspect_db(cur, cfg.db_name)
        verify_base(base)
        snap, meta = backup(cfg, base)
        print(f"Full backup: {meta['file_size_bytes']} bytes. Testing {lab.target}", flush=True)
        before, _ = lab.restore(cur, snap, lab.target)
        details = dict(version=conn.get_server_info(), source=cfg.db_name, target=lab.target,
                       sha256=snap.sha, dump_bytes=meta["file_size_bytes"],
                       backup_seconds=meta["elapsed_seconds"], baseline=base, incidents={})
        with (folder / "recovery.csv").open("x", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(["case", "tables_left", "rows_left", "wrong_totals", "orphans",
                             "restore_ms", "verified_tables", "recovered_rows", "source_unchanged"])
            for case in FAILURES:
                broken, _ = lab.simulate(cur, case, lab.target, snap, before)
                rows = sum(t["rows"] for t in broken["tables"].values())
                expected = {"delete": (75004, [1, 0]), "update": (75005, [1, 0]),
                            "table": (35005, None), "database": (0, None)}
                require((rows, broken["checks"]) == expected[case], f"{case} failed to reproduce.")
                if case == "database":
                    cur.execute("SELECT SCHEMA_NAME FROM information_schema.schemata WHERE SCHEMA_NAME=%s",
                                (lab.target,))
                    require(not cur.fetchone(), "Schema still present.")
                before, ms = lab.restore(cur, snap, lab.target)
                require(inspect_db(cur, cfg.db_name) == base, "The source changed.")
                writer.writerow([case, len(broken["tables"]), rows, *(broken["checks"] or ["NA", "NA"]),
                                 ms, len(before["tables"]), sum(t["rows"] for t in before["tables"].values()), True])
                details["incidents"][case] = dict(damaged=broken, recovered=before, restore_ms=ms)
                print(case, "PASS", ms, "ms", flush=True)
        details["pitr"] = point_in_time(cfg, data_dir, snap)
        print("PITR PASS", details["pitr"], flush=True)
        (folder / "verification.json").write_text(json.dumps(details, indent=2), encoding="utf-8")
        print("Evidence:", folder)
