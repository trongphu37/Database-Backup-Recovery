"""Start an isolated MySQL 8.4 lab without installing a Windows service."""
import argparse
import os
import secrets
import socket
import subprocess
import tempfile
import time
import webbrowser
from contextlib import contextmanager
from pathlib import Path
from threading import Timer

import pymysql

from backup.backup_service import BackupConfig
from recovery.service import ROOT, connect, inspect_db, verify_base


def demo_config():
    folder = os.getenv("MYSQL_BIN_DIR", "")
    return BackupConfig(mysql_bin_dir=folder, db_password=secrets.token_urlsafe(32),
                        backup_dir=ROOT / "backups" / "demo")


@contextmanager
def private_server(cfg):
    # Only this temporary server is eligible for the binary-log exercise.
    binary = Path(cfg.tool_path("mysqld")).resolve()
    cfg.mysql_bin_dir = str(binary.parent)
    with tempfile.TemporaryDirectory(prefix="bookstore_") as tmp:
        root = Path(tmp)
        data = root / "data"
        common = [str(binary), "--no-defaults", f"--basedir={binary.parent.parent}",
                  f"--datadir={data}", "--console"]
        print("Initializing a fresh MySQL instance...", flush=True)
        subprocess.run([*common, "--initialize-insecure"], check=True, timeout=150,
                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        init = root / "setup.sql"
        init.write_text(f"ALTER USER 'root'@'localhost' IDENTIFIED BY '{cfg.db_password}';\n",
                        encoding="ascii")
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            cfg.db_port = sock.getsockname()[1]
        process = subprocess.Popen([*common, "--bind-address=127.0.0.1", f"--port={cfg.db_port}",
                                    "--mysqlx=OFF", "--log-bin=booklog", "--server-id=33",
                                    "--secure-file-priv=NULL", f"--init-file={init}"],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            for _ in range(120):
                if process.poll() is not None:
                    raise RuntimeError("Demo MySQL exited. Use the full MySQL 8.4 distribution.")
                try:
                    conn = connect(cfg)
                    break
                except pymysql.MySQLError:
                    time.sleep(0.5)
            else:
                raise RuntimeError("Demo MySQL startup timed out.")
            init.unlink(missing_ok=True)
            with conn, conn.cursor() as cur:
                cur.execute("SELECT @@datadir")
                if not data.samefile(cur.fetchone()[0]):
                    raise RuntimeError("Unexpected server directory.")
                for filename in ("database.sql.sql", "seed_data.sql"):
                    for sql in (ROOT / filename).read_text(encoding="utf-8").split(";"):
                        if sql.strip():
                            cur.execute(sql)
                verify_base(inspect_db(cur, cfg.db_name))
            print("Bookstore ready: 75,005 rows on a temporary MySQL server.", flush=True)
            yield data
        finally:
            if process.poll() is None:
                try:
                    with connect(cfg) as conn, conn.cursor() as cur:
                        cur.execute("SHUTDOWN")
                    process.wait(timeout=20)
                except (pymysql.MySQLError, subprocess.TimeoutExpired):
                    process.terminate()
                    process.wait(timeout=10)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--check", action="store_true",
                        help="Run all destructive tests on disposable copies, then exit.")
    args = parser.parse_args()
    cfg = demo_config()
    with private_server(cfg) as data:
        if args.check:
            from recovery.experiment import run_checks
            run_checks(cfg, data)
            return
        from backend import dashboard
        dashboard.configure(cfg, data)
        if not args.no_browser:
            Timer(1, webbrowser.open, args=["http://127.0.0.1:8765/"]).start()
        dashboard.serve()


if __name__ == "__main__":
    main()
