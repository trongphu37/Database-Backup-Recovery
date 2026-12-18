"""Windows background launcher. Stop only the private instance in this checkout."""
import argparse
import os
import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STORE = ROOT / "backups" / "demo"
LOG = STORE / "server.log"
ACTIVE = STORE / "active.pid"
STOP = STORE / "stop.request"
ADDRESS = ("127.0.0.1", 8765)
URL = "http://127.0.0.1:8765/"


def listening():
    try:
        with socket.create_connection(ADDRESS, timeout=1):
            return True
    except OSError:
        return False


def worker():
    from werkzeug.serving import make_server
    from backend import dashboard
    from recovery.demo import demo_config, private_server

    cfg = demo_config()
    # Reserve the port before seeding so a second launch cannot spawn another DB.
    with make_server(*ADDRESS, dashboard.app) as server:
        ACTIVE.unlink(missing_ok=True)
        STOP.unlink(missing_ok=True)
        try:
            with private_server(cfg) as data:
                dashboard.configure(cfg, data)
                server.timeout = 0.5
                ACTIVE.write_text(str(os.getpid()), encoding="ascii")
                while not STOP.exists():
                    server.handle_request()
        finally:
            ACTIVE.unlink(missing_ok=True)
            STOP.unlink(missing_ok=True)


def stop():
    if not ACTIVE.exists() or not listening():
        print("No active background demo in this folder.")
        return
    STOP.touch()
    print("Waiting for the active operation and MySQL shutdown...")
    for _ in range(180):
        if not ACTIVE.exists():
            print("Demo stopped.")
            return
        time.sleep(0.5)
    sys.exit(f"Shutdown still pending. Check {LOG}")


def start(open_browser):
    if not listening():
        ACTIVE.unlink(missing_ok=True)
        with LOG.open("ab") as output:
            proc = subprocess.Popen(
                [sys.executable, "-u", "-m", "recovery.launcher", "--worker"],
                cwd=ROOT, stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
                start_new_session=os.name != "nt")
        for _ in range(480):
            if proc.poll() is not None:
                sys.exit(f"Unable to start the lab. Check {LOG}")
            if ACTIVE.exists():
                break
            time.sleep(0.5)
        else:
            sys.exit(f"Startup still pending. Check {LOG}")
    if not ACTIVE.exists() or STOP.exists():
        sys.exit("Port 8765 is busy. Wait for startup or shutdown, or close the other server.")
    print(f"Demo ready at {URL}  Use Stop_Demo.bat to stop.")
    if open_browser:
        webbrowser.open(URL)


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--no-browser", action="store_true")
    args.add_argument("--stop", action="store_true")
    args.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    options = args.parse_args()
    STORE.mkdir(parents=True, exist_ok=True)
    if options.worker:
        worker()
    elif options.stop:
        stop()
    else:
        start(not options.no_browser)
