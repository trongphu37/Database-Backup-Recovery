# Bookstore acceptance tests

Use the synthetic seed and setup in README section 13. Run
`python testing/test_guards.py` for checks that require no database.
For a new four-case benchmark run `python testing/performance_test.py` with
MySQL tools on PATH. Confirm the printed random test schema by typing its name.
Find the new CSV in backups/ui. Preserve previous runs. Compare the output
with test_results.csv, allowing for machine-dependent times and dump sizes.

| ID | Action | Expected result | Observed |
|---|---|---|---|
|01|Check baseline|5 tables and 75,005 rows|Pass|
|02|Check seed integrity|Both counters zero|Pass|
|03|Full backup|Successful nonempty SQL file|Pass|
|04|Restore a clean copy|All hashes and definitions match|Pass|
|05|Delete detail 1|Only order_details changes|Pass|
|06|Restore after deletion|40,000 details return|Pass|
|07|Increase order 1 total|Same count, different digest, one wrong total|Pass|
|08|Restore after update|Zero wrong totals|Pass|
|09|Drop order_details|One missing table|Pass|
|10|Restore table|Definition and records match|Pass|
|11|Drop test database|All five tables missing|Pass|
|12|Restore database|All five match, source unchanged|Pass|
|13|Export browser history|CSV endpoint returns HTTP 200|Pass|
|14|Submit unknown operation|Rejected before connection|Pass|
|15|Confirm source as target|All destructive operations refused|Pass|
|16|Restore without backup|Rejected|Pass|
|17|Submit foreign origin|HTTP 403|Pass|
|18|Modify dump bytes|Rejected before any drop|Pass|

Evidence for 01–12 comes from MySQL verification scripts, the four-run CSV
and the separate browser update trial. See docs/screenshots for that trial.
Checks 14–18 are automated in test_guards.py. The CLI benchmark deliberately
excludes the preparation restore from its reported recovery time.
