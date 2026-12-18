"""Run in a new Python process against the synthetic bookstore lab only."""
import csv
import sys
import getpass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import dashboard as lab


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


def benchmark(output):
    initial = lab.run("status", None)["base"]
    with output.open("x", newline="") as out:
        writer = csv.writer(out)
        writer.writerow("failure,rows,backup_ms,dump_bytes,restore_ms,damaged_tables,matched_after,wrong_totals,orphans".split(","))
        for failure in lab.FAILURES:
            backup = lab.run("backup", None)["history"][-1]
            check(lab.run("restore", lab.TARGET)["match"], "Copy preparation failed")
            damaged = lab.run(failure, lab.TARGET)
            changes = [k for k, v in initial["tables"].items() if damaged["copy"]["tables"].get(k) != v]
            check(changes and not damaged["match"], "Failure not detected")
            after = lab.run("restore", lab.TARGET)
            check(after["match"] and after["base"] == initial, "Recovery mismatch")
            writer.writerow([failure, 75005, backup["ms"], backup["bytes"],
                             after["history"][-1]["ms"], len(changes), 5, *after["copy"]["checks"]])
            out.flush()
            print(failure, "PASS", changes)


if __name__ == "__main__":
    print("This will replace and damage only the new test schema", lab.TARGET)
    if input("Type that schema name to continue: ") != lab.TARGET:
        sys.exit("Cancelled")
    if lab.password is None:
        lab.password = getpass.getpass("Local MySQL password: ")
    benchmark(lab.STORE / (lab.TARGET + ".csv"))
