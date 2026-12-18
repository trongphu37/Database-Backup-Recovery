"""Single-operator MySQL lab. Only a server-generated copy can be changed."""
import csv
import getpass
import hashlib
import json
import os
import re
import secrets
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock

import pymysql
from flask import Flask, abort, jsonify, request, send_file

ROOT = Path(__file__).resolve().parents[1]
STORE = ROOT / "backups" / "ui"
STORE.mkdir(parents=True, exist_ok=True)
LOG = STORE / "history.csv"
BASE = "bookstore_db"
TARGET = "bookstore_test_" + secrets.token_hex(5)
EXPECTED = dict(categories=5, books=5000, customers=10000, orders=20000, order_details=40000)
FAILURES = {
    "delete": "DELETE FROM order_details WHERE detail_id=1",
    "update": "UPDATE orders SET total_amount=total_amount+1 WHERE order_id=1",
    "table": "DROP TABLE order_details",
    "database": "DROP DATABASE " + TARGET,
}
app = Flask(__name__, static_folder=str(ROOT / "frontend"), static_url_path="/assets")
app.config["TRUSTED_HOSTS"] = ["127.0.0.1"]
lock = Lock()
snapshot = None
owned = False
password = os.environ.get("DB_PASSWORD")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def connect():
    return pymysql.connect(host="127.0.0.1", port=int(os.getenv("DB_PORT", "3306")),
                           user=os.getenv("DB_USER", "root"), password=password or "",
                           autocommit=True, connect_timeout=5)


def inspect_db(cur, schema):
    cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema=%s", (schema,))
    tables = {row[0] for row in cur}
    require(tables <= EXPECTED.keys(), "Unexpected table in lab schema.")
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
    if tables == EXPECTED.keys():
        cur.execute(f"USE {schema}")
        checks = []
        for statement in (ROOT / "integrity_check.sql").read_text().split(";"):
            if statement.strip().upper().startswith("SELECT"):
                cur.execute(statement)
                checks.append(cur.fetchone()[0])
    return dict(tables=result, checks=checks)


def client(conn, program, flags, **streams):
    args = [program, "--no-defaults", "--protocol=TCP", "--host=127.0.0.1",
            f"--port={conn.port}", "--user=" + os.getenv("DB_USER", "root"), *flags]
    env = dict(os.environ, MYSQL_PWD=password or "")
    subprocess.run(args, check=True, timeout=180, env=env,
                   stderr=subprocess.PIPE, **streams)


def backup(conn, path):
    with path.open("xb") as out:
        client(conn, "mysqldump", ["--single-transaction", "--no-tablespaces",
               "--set-gtid-purged=OFF", "--skip-triggers", "--skip-add-drop-table",
               "--skip-add-locks", BASE], stdout=out)
    data = path.read_bytes()
    require(b"INSERT INTO" in data and not re.search(
        rb"(?im)^\s*(?:/\*!\d*\s*)?(?:USE\s|(?:CREATE|DROP|ALTER)\s+DATABASE\b)", data),
        "Invalid or schema-selecting dump.")
    return hashlib.sha256(data).hexdigest()


def restore(conn, cur, path, digest):
    global owned
    data = path.read_bytes()
    require(hashlib.sha256(data).hexdigest() == digest, "Dump checksum changed.")
    if owned:
        cur.execute("DROP DATABASE IF EXISTS " + TARGET)
    cur.execute("CREATE DATABASE " + TARGET)
    owned = True
    client(conn, "mysql", ["--binary-mode", TARGET], input=data, stdout=subprocess.DEVNULL)


def history():
    if not LOG.exists():
        return []
    with LOG.open(newline="") as stream:
        return list(csv.DictReader(stream))


def record(action, start, path, status):
    fields = ["utc", "action", "ms", "bytes", "file", "status"]
    with LOG.open("a", newline="") as stream:
        writer = csv.writer(stream)
        if stream.tell() == 0:
            writer.writerow(fields)
        writer.writerow([datetime.now(timezone.utc).isoformat(timespec="seconds"), action,
                         round((time.perf_counter()-start)*1000, 2),
                         path.stat().st_size if path.exists() else 0, path.name, status])


def run(action, confirmation):
    global snapshot
    require(action in {"status", "backup", "restore", *FAILURES}, "Unknown operation.")
    if action not in ("status", "backup"):
        require(confirmation == TARGET and snapshot, "Confirm the current test schema first.")
    with connect() as conn, conn.cursor() as cur:
        base = inspect_db(cur, BASE)
        require({k: v["rows"] for k, v in base["tables"].items()} == EXPECTED
                and base["checks"] == [0, 0], "Verify the baseline counts and integrity first.")
        if snapshot:
            require(base == snapshot[2], "Baseline changed. Restart and take a new backup.")
        copy = inspect_db(cur, TARGET)
        if action != "status":
            path = STORE / datetime.now(timezone.utc).strftime("bookstore_%Y%m%d_%H%M%S_%f.sql")
            if action != "backup":
                path = snapshot[0]
            start = time.perf_counter()
            try:
                if action == "backup":
                    snapshot = (path, backup(conn, path), base)
                elif action == "restore":
                    restore(conn, cur, path, snapshot[1])
                else:
                    require(owned and copy == base, "Restore a matching copy first.")
                    cur.execute("USE " + TARGET)
                    cur.execute(FAILURES[action])
            except Exception:
                record(action, start, path, "failed")
                raise
            record(action, start, path, "completed")
            copy = inspect_db(cur, TARGET)
        return dict(base=base, copy=copy, target=TARGET, ready=bool(snapshot),
                    match=owned and base == copy, history=history(), version=conn.get_server_info())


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
        with lock:
            return jsonify(run(action, request.get_json().get("confirm")))
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    except pymysql.MySQLError as exc:
        return jsonify(error=f"MySQL error {exc.args[0]}. Check login, privileges and seed."), 503
    except (OSError, subprocess.SubprocessError):
        return jsonify(error="Check mysql and mysqldump on PATH, permissions and disk space."), 500


if __name__ == "__main__":
    if password is None:
        password = getpass.getpass("Local MySQL password: ")
    app.run(host="127.0.0.1", port=8765, threaded=False)
