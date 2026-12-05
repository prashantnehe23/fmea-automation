# B-062 report
Tests: tests/test_b062_migrations.py (8) incl. the concurrent-open loop; full suite passes (see PR). Self-review only.
Flaky test: root cause reproduced before the change (7 failures in 1500 rounds x 12 threads at `get_db -> executescript(_DDL)`); after the change 0 in the 60-round loop in the test.

## Runbook followed by hand (2026-12-05, scratch data volume, commands from docs/RUNBOOK-UPGRADE.md)
```
== previous release's volume: user_version
0
== 1. backup before upgrading
backup ok: schema version 0, 1 file(s) besides the database
== 2. start the new release (API startup opens the database)
health: 1.0.0
== 3. schema version after upgrade
2
fmea.db
fmea.db.migrate.lock
fmea.db.pre-v1-20261205T203256893595.bak
settings.json
== 4. rollback: restore the backup over the upgraded volume
restore ok: schema version 0, 1 file(s) besides the database
user_version 0 scenarios 2
fmea.db
fmea.db.before-restore-20261205T203257
fmea.db.migrate.lock
fmea.db.pre-v1-20261205T203256893595.bak
settings.json
```

Unverified: a Docker run of the upgrade (no Docker here); Windows; the previous-release database file in CI (B-058). Rollback of the code: revert the commit; databases already at version 2 stay valid for the previous release only if restored from the pre-upgrade backup (the previous release does not read user_version).
