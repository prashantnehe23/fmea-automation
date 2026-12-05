# B-062 design
`PRAGMA user_version` + numbered migrations in `memory/db.py::MIGRATIONS`, applied by `memory/migrations.py::ensure_schema` once per process per database path under a threading lock and a file lock (`<db>.migrate.lock`). get_db() no longer runs DDL, an ALTER loop or the scenarios rebuild per connection.
Before applying a migration to a database that holds data: SQLite online-backup API to `<db>.pre-v<N>-<ts>.bak`. Each migration in one transaction except migration 1 (idempotent steps; manages the rebuild's own transaction).
`scripts/fmea_backup.py`: backup/restore of the data volume (DB via online backup + all other files, manifest with schema version); restore refuses live data without --force and archives from a newer release.
Impact: every caller of get_db; memory/scan_jobs.py and memory/spend_log.py call ensure_schema() and no longer create their tables; tests that point `db._DB_PATH` at a new file get it migrated on first open.
