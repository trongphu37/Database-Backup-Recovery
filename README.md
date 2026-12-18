# Bookstore backup and recovery

This branch integrates the MySQL recovery exercises with the backup service and
administration dashboard. The lab uses 75,005 synthetic records across five tables.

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
- [Vietnamese demonstration guide and English speaking notes](docs/Huong_dan_demo_TV3.md)
- [English report, chapters 5 and 6](docs/Recovery_Failure_Simulation.docx)
- [Measurements](docs/recovery/recovery.csv) and [verification records](docs/recovery/verification.json)
- [Original dashboard acceptance tests](testing/test_cases.md)

Use a single operator and synthetic data. The private demo does not require an
existing MySQL service. It creates a temporary server and shuts it down when
the application exits normally.
