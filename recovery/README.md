# Database recovery and failure simulation

Member 3 implements chapters 5 and 6. This branch builds on the team's backup
service and the Flask dashboard from feature/ui-testing. The bookstore schema,
seed and backup module are unchanged.

## Start a private MySQL 8.4 lab

Use Python 3.10+ with the Windows py launcher and the full [MySQL Community
Server 8.4](https://dev.mysql.com/downloads/mysql/8.4.html) distribution. An extracted
ZIP is enough. All four tools (mysqld, mysql, mysqldump and mysqlbinlog) should
come from the same distribution. Set MYSQL_BIN_DIR to its bin folder if it is
outside PATH and the standard installation. From the repository root, double-click
**Demo.bat** or run the following commands in PowerShell.

~~~powershell
$env:MYSQL_BIN_DIR = 'D:\mysql-8.4\bin'  # example only
.\Demo.bat
~~~

The launcher creates a project virtual environment if needed. The first dependency
installation needs an internet connection. Alternatively, in a prepared environment
run python -m pip install -r backend/requirements.txt and python -m recovery.demo.

The demo starts a temporary server on a free local port with a random password.
It seeds the original database.sql.sql and seed_data.sql. Open http://127.0.0.1:8765/
using that exact origin. Demo.bat runs in the background. Relaunching it opens
the existing session. Use **Stop_Demo.bat** to shut down after the exercise.
Check backups/demo/server.log if startup fails. The foreground Python command
still uses Ctrl+C. After a connection loss, only status checks are retried.
The server's data directory is temporary. Dumps and histories remain under
backups/demo and are ignored by Git.

## Demonstrate recovery

1. **Full backup** calls the team's run_full_backup and records a SHA-256 digest.
2. Choose **Restore copy**, read the generated target name and confirm. All checks
   must pass before the simulation buttons become available.
3. Choose one case below and confirm the SQL. Click a table name to inspect both
   digests and definitions. **Restore copy** after each incident.
4. In **Point-in-time**, select **Run PITR demo**. A separate test schema receives
   five books and a bad update. Stock changes from 21 to 26 to 0. A full restore
   returns 21 and log replay recovers 26.
5. **Activity** shows historical durations and exports CSV. It includes the
   preparation restore, which the evaluation CSV excludes.

| API action | Change to the copy | Expected observation |
|---|---|---|
| delete | Delete detail #1 | 39,999 details and one incorrect total |
| update | Add 1.00 to order #1 | 20,000 orders, changed hash and one incorrect total |
| table | Drop order_details | 35,005 rows, integrity queries unavailable |
| database | Drop the generated schema | No test schema, zero tables left |

Every recovery must return the same five definitions, ordered-row hashes,
per-table counts, zero incorrect totals and zero orphan details. The source
contains 75,005 rows. A failed import can leave a partial copy. Correct the
reported problem and retry the restore.

## Existing team server and trusted saved files

For a seeded local server, use backup/config.env or equivalent environment
variables and run python backend/dashboard.py. Log replay is disabled outside
the private server. The dashboard accepts only backups from the current process.
Restarting creates a new target. Previous copies on persistent servers remain
for manual inspection.

### Browser preferences and comparisons

The header switches between light, dark and system mode. The browser stores
the choice and up to 25 verified before/after summaries locally. A comparison
uses the last displayed readings and the restore response. It is skipped if
the session, dump or history no longer lines up. With storage disabled, results
last only for the open tab. Earlier server records remain visible in Activity
without comparison data. The history filter leaves CSV exports and averages
unchanged.

For a previous Member 2 file, use a digest recorded when the dump was trusted.
Dashboard backups have a companion .sql.sha256 file. Protect a copy independently.

~~~powershell
$dump = 'D:\trusted\bookstore_db_full_YYYYMMDD_HHMMSS.sql'
$hash = (Get-Content -LiteralPath "$dump.sha256" -Raw).Trim()
python -m recovery.restore $dump --sha256 $hash
~~~

The CLI accepts --config and asks for the new schema name. It requires an
intact reference dataset for verification. Use only trusted bookstore dumps on
a single-operator synthetic lab. Format checks cannot make arbitrary SQL safe.
The mysql client receives its password through its process environment.
The app has no multi-user authentication.

## Tests and integration

Run **Demo.bat --check** to repeat the complete experiment on fresh disposable
copies. Results go to backups/demo/trial_*/recovery.csv and verification.json.
Run **python -m unittest discover -s testing** for offline guards. The existing
testing/performance_test.py works with a configured local server.

For optional browser tests, install Playwright in the project environment with
**python -m pip install playwright** and have Chrome installed. With MYSQL_BIN_DIR
set to the MySQL 8.4 bin directory, run **python -m testing.browser_demo** from
the repository root. Requests go to a Flask test client using a separate private
database. The test never sends operations to a running dashboard.

- recovery/service.py verifies the dump, restricts the target, injects faults and
  checks restored data. recovery/experiment.py runs measurements and log replay.
- The dashboard retains the existing POST /api/ actions and GET /history.csv.
  The new POST /api/pitr uses the same JSON confirm field as restore and
  fault actions. Browsers cannot send arbitrary SQL, paths or log positions.
- Restore time covers file checking, ownership checks, schema recreation and
  import. Backup time comes from the backup module. Verification runs separately.
  The PITR activity row covers the whole exercise. The PITR view times replay only.
- PITR uses a separate backup with recorded coordinates from the same temporary
  schema. It replays only its row events from one closed log and rejects rotation
  during the exercise. The stop position excludes the bad transaction.
- The Word chapter, CSV, JSON and screenshots are under docs. Screenshots come
  from a separate browser trial. No live dumps or credentials belong in Git.

See the MySQL manual on [reloading SQL dumps](https://dev.mysql.com/doc/refman/8.4/en/reloading-sql-format-dumps.html)
and [using event positions](https://dev.mysql.com/doc/refman/8.4/en/point-in-time-recovery-positions.html).
