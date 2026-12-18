# Database Backup and Recovery System

**Course:** Database Management Systems (DBMS)  
**Topic 3:** Simulate the Backup and Recovery of Database  
**Database:** MySQL — `bookstore_db`  
**Repository:** [Database-Backup-Recovery](https://github.com/trongphu37/Database-Backup-Recovery)

## 1. Project Overview

This project simulates database backup and recovery using a synthetic bookstore database. The goal is to demonstrate reliable backup, controlled failure simulation, recovery, and post-recovery data verification. It is not intended to be a complete commercial bookstore.

The instructor requires an English report (Word or PDF) containing all members' names, student IDs, email addresses, and project content. The team currently has four members; confirm approval with the instructor because the original assignment specifies five to seven.

## 2. Team Responsibilities

| Member | Responsibility | Suggested branch | Deliverables |
| --- | --- | --- | --- |
| 1 — Database and coordination | Analyze requirements, design ERD, create tables and constraints, generate synthetic data, maintain database baseline, coordinate integration | `feature/database` | SQL scripts, ERD, report chapters 1–3 |
| 2 — Backup | Implement full logical backup, timestamped filenames, backup history, duration and file size; optional scheduled backup | `feature/backup` | Backup scripts, backup logs, backup chapter |
| 3 — Recovery | Implement safe restore, simulate failures, recover from backup, measure recovery duration and validate outcomes | `feature/recovery` | Recovery scripts, failure scenarios, recovery chapter |
| 4 — UI and testing | Build a simple administration interface, integrate backup/recovery, verify results, measure performance, prepare charts and slides | `feature/ui-testing` | Interface, test cases, real measurements, testing chapter and slides |

Each member must understand, test, and document their own implementation. All members contribute to integration, conclusion, and presentation. Member 1 coordinates merges. Add actual member names to the final report; do not publish personal student information in this public repository without consent.

## 3. Technology Stack

- MySQL (InnoDB), with MySQL 8.0.16 or later recommended for enforced CHECK constraints; the project baseline was created using MySQL Community Server 26.10.0.
- MySQL Workbench or MySQL command-line client.
- MySQL utilities: `mysqldump` and `mysql`.
- Proposed application stack: Python 3, Flask, HTML, CSS, JavaScript. Confirm dependencies and interface contracts as a team before integration.
- Git and GitHub for version control.
- Draw.io for the editable ERD.

## 4. Database Design

Database name: `bookstore_db`. All data is synthetic and intended for experimentation only.

| Table | Primary key | Foreign key(s) | Baseline rows |
| --- | --- | --- | ---: |
| categories | category_id | — | 5 |
| books | book_id | category_id | 5,000 |
| customers | customer_id | — | 10,000 |
| orders | order_id | customer_id | 20,000 |
| order_details | detail_id | order_id, book_id | 40,000 |
| **Total** | | | **75,005** |

Relationships: categories → books, customers → orders, orders → order_details, and books → order_details (all one-to-many). Each child row references a valid parent. The combination of `order_id` and `book_id` is unique in `order_details`. The order total must equal the sum of quantity multiplied by unit price for its details.

The total of 75,005 rows has been observed in the initial MySQL execution. Run the verification scripts on each team member's own installation and record the actual results.

## 5. Repository Structure

The target file names below should be standardized for everyone. Currently the repository has `database.sql.sql` and `Bookstore_ERD (1).drawio`; rename them to `database.sql` and `Bookstore_ERD.drawio` respectively. If the rename has not happened yet, open the existing files using their current names.

```text
Database-Backup-Recovery/
├── README.md
├── database.sql
├── seed_data.sql
├── verify_data.sql
├── integrity_check.sql
├── Bookstore_ERD.drawio
├── backup/                  # Planned: member 2
├── recovery/                # Planned: member 3
├── backend/                 # Planned: integration
├── frontend/                # Planned: member 4
├── testing/                 # Planned: member 4
├── backups/                 # Local generated files; do not commit
└── docs/                    # Report materials and test evidence
```

The planned directories are not claims that those features are implemented.

## 6. Getting Started

### 6.1. Clone the project

```bash
git clone https://github.com/trongphu37/Database-Backup-Recovery.git
cd Database-Backup-Recovery
```

### 6.2. Create the test database

1. Install MySQL Server and the MySQL client or Workbench.
2. Start the local MySQL service.
3. Connect to your own MySQL instance (normally host 127.0.0.1 and port 3306).
4. Open and execute the following SQL files in order. Use a fresh dedicated test database, not a database containing existing work.

| Order | Script | Purpose |
| --- | --- | --- |
| 1 | `database.sql` | Create schema, tables, and constraints |
| 2 | `seed_data.sql` | Insert the synthetic baseline dataset |
| 3 | `verify_data.sql` | Verify record counts |
| 4 | `integrity_check.sql` | Check order totals and orphaned order details |

Use the corrected seed script with a CTE for digits; do not revert to the older temporary-table self-join that causes MySQL error 1137. Run schema and seed scripts once on empty tables. Do not run the seed script repeatedly on populated tables.

Alternatively, from the repository directory, after normalizing the schema filename:

```bash
mysql -u root -p < database.sql
mysql -u root -p < seed_data.sql
mysql -u root -p < verify_data.sql
mysql -u root -p < integrity_check.sql
```

On a Mac with the official MySQL package, use `/usr/local/mysql/bin/mysql` if `mysql` is not on PATH. Enter your own password when prompted. Do not include a password in the commands or source code.

Expected baseline: 75,005 rows across five tables; `mismatched_orders = 0` and `orphan_details = 0`. Record actual results; do not assume these checks alone prove full recovery.

## 7. Backup and Recovery Workflow

1. Create and verify the baseline test database.
2. Take a full logical backup with `mysqldump`; record the success/failure, elapsed time, and file size.
3. Preserve the original backup file and database; perform controlled damage only on an isolated test copy.
4. Simulate failures such as accidental deletion, incorrect updates, missing tables, and loss of the test schema.
5. Restore to a separate test schema (for example, `bookstore_recovery`). Verify that the dump does not select or recreate the original database before importing. Never overwrite the baseline without explicit approval.
6. Compare row counts, constraints, data values or deterministic checksums, and order totals against the recorded baseline. Record elapsed recovery time and any data loss.

Example full logical backup (shell command, not SQL):

```bash
mysqldump -u root -p --single-transaction --no-tablespaces bookstore_db > bookstore_backup.sql
```

Check the exit status and dump contents before marking the backup successful. Keep generated backup files outside Git. Test restore behavior before the demonstration. A full backup restores the state at backup time. The private demo also demonstrates point-in-time recovery using MySQL binary log positions.

**Integration contract:** Backup and recovery modules should accept configurable host, port, user, database, and backup path; report success/failure, elapsed time, and a useful error without exposing credentials. The backup module also returns file size. Agree on the exact return format and endpoint names before writing integration code.

## 8. GitHub Collaboration Rules

1. Do not commit directly to `main` during parallel development. Use an assigned feature branch.
2. Pull the latest main branch before starting work. Coordinate shared schema changes with member 1.
3. Keep commits small, relevant, and descriptive. Do not overwrite or delete another member's files without discussing it first.
4. Test your changes locally and open a Pull Request (PR). Include the implemented changes, run instructions, and actual test results.
5. Ask the relevant teammate/leader to review before merging into `main`. Resolve merge conflicts carefully; never force-push main.
6. Keep working branches up to date and notify teammates when updating shared interfaces.

Example for member 2 (first time creating the branch):

```bash
git switch main
git pull --ff-only origin main
git switch -c feature/backup

# Implement and test the backup module, then:
git add backup/
git commit -m "feat(backup): implement full database backup"
git push -u origin feature/backup
```

For an existing branch, use `git switch feature/backup` instead of creating it again. Open a PR to `main` on GitHub.

Suggested commit prefixes: `feat` (new feature), `fix` (bug fix), `docs` (documentation), `test` (testing), and `refactor` (internal improvement).

## 9. Shared Code and AI-Agent Rules

These rules apply to both human contributors and any AI coding assistant used by the group:

- Read this README, inspect the existing source, and check the assigned member's scope before editing.
- Preserve the existing schema, table names, column names, relationships, and baseline dataset unless a reviewed change is approved.
- Use English names and comments for technical artifacts. Use consistent snake_case for Python, SQL and database identifiers.
- Do not silently modify another member's module, change API contracts, add unnecessary dependencies, or replace the shared database with another database engine.
- Keep configuration separate from code. Use environment variables or a local ignored configuration file (e.g. `.env`). Provide a safe example configuration with placeholders if needed.
- Never commit passwords, tokens, private keys, real customer data, generated database dumps, or unredacted personal records. Suggested ignore entries: `.env`, `.venv/`, `__pycache__/`, `backups/`, and `*.log`. Do not ignore all SQL files, because schema and seed SQL are required source code.
- Use parameterized SQL where input is supplied by users. For command-line backup tools, pass arguments safely rather than concatenating untrusted shell commands.
- Require clear confirmation before destructive test operations. Confine failure simulations to dedicated synthetic test databases and explicitly selected targets.
- Run tests; report actual results, remaining limitations, and assumptions. Do not invent successful test results, performance measurements, or implemented functionality.
- Update the README whenever documented setup, features, or shared interfaces change.

## 10. Testing and Evaluation

| Test | Acceptance criterion |
| --- | --- |
| Schema initialization | Five tables are created with the expected PK/FK constraints |
| Baseline seed | Counts match the documented 75,005-row dataset |
| Full backup | Process returns success and a non-empty valid SQL dump |
| Failure simulation | Only the isolated test copy is changed; original backup stays intact |
| Recovery | Restore completes and data matches the baseline snapshot |
| Integrity | No mismatched order totals or orphaned detail rows; constraints remain valid |
| Performance | Record actual backup time, backup file size, recovery time and dataset size |

Preserve screenshots of real results and logs (without secrets). Report measurements as observed, not hypothetical. Interface and advanced automation are enhancements; reliable backup and recovery are the main objective.

## 11. English Report Outline

1. Introduction — Member 1
2. Theoretical Background — Member 1
3. Database Design and Implementation — Member 1
4. Database Backup Implementation — Member 2
5. Database Recovery Implementation — Member 3
6. Failure Simulation — Member 3
7. Testing and Performance Evaluation — Member 4
8. Conclusion and Future Development — All members

Include the ERD, actual execution screenshots, failure and recovery evidence, verified measurements, citations, and the complete group member details required by the instructor.

## 12. Current Status

- Database schema, synthetic data and baseline row-count verification: implemented.
- Integrity-check SQL and editable ERD: available; verify integrity results locally.
- The recovery branch integrates Member 2's backup service and Member 4's dashboard. Member 3's English chapters, trial data and screenshots are under docs. Final report assembly remains a group task.

## 13. Run the integrated recovery lab

For an isolated Windows demonstration use **Demo.bat** with Python and the MySQL 8.4 tools. It initializes the schema and seed automatically. Use **Demo.bat --check** for four failure and recovery trials plus point-in-time recovery. For a pre-seeded local lab, use the existing backend launcher. See the [recovery guide](recovery/README.md) for setup, API compatibility, test commands and limitations.
