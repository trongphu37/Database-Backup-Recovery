"""Single-operator MySQL lab. Only a server-generated copy can be changed."""
import csv
import getpass
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock

import pymysql
from flask import Flask, abort, jsonify, request, send_file

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backup.backup_service import BackupConfig, load_config
from recovery.experiment import point_in_time
from recovery.service import (FAILURES, RecoveryLab, backup, connect,
                              inspect_db, require, verify_base)

app = Flask(__name__, static_folder=str(ROOT / "frontend"), static_url_path="/assets")
app.config["TRUSTED_HOSTS"] = ["127.0.0.1"]
app.json.sort_keys = False
lock = Lock()


def configure(config, data_dir=None):
    global cfg, lab, password, BASE, TARGET, STORE, LOG, snapshot, private_dir, incident, replay
    require(config.db_host in {"127.0.0.1", "localhost"}, "The dashboard requires local MySQL.")
    cfg = config
    cfg.db_host = "127.0.0.1"
    lab = RecoveryLab(cfg)
    password = cfg.db_password or os.getenv("DB_PASSWORD")
    BASE, TARGET = cfg.db_name, lab.target
    STORE = cfg.backup_dir / "ui"
    STORE.mkdir(parents=True, exist_ok=True)
    LOG = STORE / "history.csv"
    private_dir = data_dir
    snapshot = incident = replay = None


# Direct launch and the existing CLI benchmark use the team's local configuration.
# The demo imports the package and injects its private settings before serving.
configure(load_config() if __name__ in ("__main__", "dashboard") else BackupConfig())


def restore(conn, cur, path, digest):
    """Keep the original dashboard interface for existing guard tests and callers."""
    require(snapshot and (snapshot.path, snapshot.sha) == (path, digest),
            "Select the active session backup.")
    return lab.restore(cur, snapshot, TARGET)


def history():
    if not LOG.exists():
        return []
    with LOG.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def record(action, ms, path, status):
    fields = ["utc", "action", "ms", "bytes", "file", "status"]
    with LOG.open("a", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        if stream.tell() == 0:
            writer.writerow(fields)
        writer.writerow([datetime.now(timezone.utc).isoformat(timespec="seconds"), action,
                         ms, path.stat().st_size if path and path.exists() else 0,
                         path.name if path else "", status])


def run(action, confirmation):
    global snapshot, incident, replay
    require(action in {"status", "backup", "restore", "pitr", *FAILURES}, "Unknown operation.")
    if action not in ("status", "backup"):
        require(confirmation == TARGET and snapshot, "Confirm the current test schema first.")
    if action == "pitr":
        require(private_dir is not None, "Start the isolated demo for binary log replay.")
    cfg.db_password = password or ""
    with connect(cfg) as conn, conn.cursor() as cur:
        base = inspect_db(cur, BASE)
        verify_base(base)
        if snapshot:
            require(base == snapshot.base, "Baseline changed. Restart and take a new backup.")
        copy = inspect_db(cur, TARGET)
        if action != "status":
            start = time.perf_counter()
            path = snapshot.path if snapshot and action != "backup" else None
            try:
                if action == "backup":
                    snapshot, result = backup(cfg, base)
                    path = snapshot.path
                    ms = round(result["elapsed_seconds"] * 1000, 2)
                    replay = None
                elif action == "restore":
                    copy, ms = restore(conn, cur, path, snapshot.sha)
                    incident = None
                elif action == "pitr":
                    replay = point_in_time(cfg, private_dir, snapshot)
                    ms = round((time.perf_counter() - start) * 1000, 2)
                else:
                    copy, ms = lab.simulate(cur, action, confirmation, snapshot, copy)
                    incident = action
                require(inspect_db(cur, BASE) == base, "Source changed during operation. Restart the lab.")
            except Exception:
                record(action, round((time.perf_counter()-start)*1000, 2), path, "failed")
                raise
            record(action, ms, path, "completed")
        return dict(base=base, copy=copy, source=BASE, target=TARGET, ready=bool(snapshot),
                    match=lab.owned and base == copy, history=history(), version=conn.get_server_info(),
                    incident=incident, private=private_dir is not None, pitr=replay,
                    snapshot=snapshot.path.name if snapshot else None)


@app.after_request
def headers(response):
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/")
def home():
    return app.send_static_file("index.html")


@app.get("/history.csv")
def export():
    if not LOG.exists():
        abort(404)
    return send_file(LOG, as_attachment=True)


@app.post("/api/<action>")
def api(action):
    if request.headers.get("Origin") != "http://127.0.0.1:8765" or not request.is_json:
        abort(403)
    try:
        body = request.get_json()
        require(isinstance(body, dict), "Send a JSON object.")
        with lock:
            return jsonify(run(action, body.get("confirm")))
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    except pymysql.MySQLError as exc:
        return jsonify(error=f"MySQL error {exc.args[0]}. Check login, privileges and seed."), 503
    except (OSError, subprocess.SubprocessError):
        return jsonify(error="Check the backup file, MySQL tools, permissions and disk space."), 500


def serve():
    app.run(host="127.0.0.1", port=8765, threaded=False, use_reloader=False)


if __name__ == "__main__":
    if password is None:
        password = getpass.getpass("Local MySQL password: ")
    serve()
