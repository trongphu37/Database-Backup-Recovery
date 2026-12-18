# Bookstore backup and recovery

This MySQL lab uses 75,005 synthetic bookstore records across five tables.

## Member 3 · Database recovery and failure simulation

**Contributor** [@fatshitduck](https://github.com/fatshitduck) · **Assigned share** 25% · **Branch** `feature/recovery`

[Review Member 3’s changes only](https://github.com/trongphu37/Database-Backup-Recovery/compare/f1c554837ea1eee95d8607c256b1fbacc7c9dfa9...feature/recovery) against the original dashboard, or follow the individual commits below.

| Member 3 contribution | Implementation and evidence | Commit |
|---|---|---|
| Full recovery and four failure scenarios | [Recovery service](recovery/service.py) and [saved dump import](recovery/restore.py). Verify file integrity, protect the source and check restored rows, tables and constraints after a deletion, incorrect update, table loss or database loss. | [68e3221](https://github.com/trongphu37/Database-Backup-Recovery/commit/68e3221) |
| Point-in-time recovery and testing | [Binary log replay](recovery/experiment.py) recovers a delivery of five books while excluding the next incorrect update. [Regression tests](testing/test_recovery.py) cover restore safeguards. | [68e3221](https://github.com/trongphu37/Database-Backup-Recovery/commit/68e3221) |
| Dashboard integration and extensions | [Flask integration](backend/dashboard.py), [recovery controls](frontend/script.js), SQL confirmation, replay results, themes, before/after comparisons, activity filters and [browser checks](testing/browser_demo.py). | [6356959](https://github.com/trongphu37/Database-Backup-Recovery/commit/6356959), [77c6e07](https://github.com/trongphu37/Database-Backup-Recovery/commit/77c6e07) |
| Isolated Windows demo | [Private MySQL server](recovery/demo.py) and [background launcher](recovery/launcher.py) with start, stop and reconnect support. | [68e3221](https://github.com/trongphu37/Database-Backup-Recovery/commit/68e3221), [28197fc](https://github.com/trongphu37/Database-Backup-Recovery/commit/28197fc) |
| English report and measured results | [Chapters 5 and 6](docs/Recovery_Failure_Simulation.docx), [four recovery trials](docs/recovery/recovery.csv) and [verification records](docs/recovery/verification.json). | [df29c65](https://github.com/trongphu37/Database-Backup-Recovery/commit/df29c65) |

**Team credits.** Member 1 designed the [schema](database.sql.sql) and [seed data](seed_data.sql).
Member 2 implemented the [backup service](backup/backup_service.py). Member 4 built
the [original Flask dashboard, prototype recovery actions, benchmarks and slides](https://github.com/trongphu37/Database-Backup-Recovery/commit/f1c5548).
Member 3 extended that dashboard and connected the recovery module to Member 2’s backups.

## Run the integrated lab

**Windows quick start:** run **Demo.bat** with Python 3.10+ and the MySQL 8.4
server and client tools available. Use **Full backup → Restore copy → Simulate a
failure → Restore copy**. The Point-in-time page runs a separate log replay.
**Demo.bat --check** repeats the experiments without the browser. The Windows
demo runs in the background. Double-click **Stop_Demo.bat** to stop it.

![Verified bookstore recovery in dark mode](docs/recovery/verified-dark.png)

Switch between light, dark and system appearance in the header. After a restore,
select **Compare restore** to see how the row counts, order total and integrity
checks changed. **Activity** filters operations and reopens comparisons saved
by this browser.

- [Full project notes, schema and team responsibilities](README%20%281%29.md)
- [Backup service](backup/README.md)
- [Recovery setup, integration and limits](recovery/README.md)
- [English report, chapters 5 and 6](docs/Recovery_Failure_Simulation.docx)
- [Measurements](docs/recovery/recovery.csv) and [verification records](docs/recovery/verification.json)
- [Original dashboard acceptance tests](testing/test_cases.md)

Use a single operator and synthetic data. The private demo does not require an
existing MySQL service. It creates a temporary server and shuts it down when
the application exits normally.
