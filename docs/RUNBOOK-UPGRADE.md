# Upgrade, backup, restore and rollback runbook (B-062)

For a self-hosted install (ADR-026): one container, one data volume (`FMEA_DATA_DIR`, `/data` in the image) holding `fmea.db`, `settings.json` and the caches.

## How upgrades work
The database records its schema version in SQLite's `user_version`. When the new release starts and finds an older version, it
1. takes an **online backup** of the database beside it: `fmea.db.pre-v<N>-<timestamp>.bak` (only when the database holds data),
2. applies each missing numbered migration in order, each in its own transaction,
3. sets `user_version` after each one.

A migration that fails is rolled back, the version stays where it was, and the start-up error names the backup. A database
written by a **newer** release is refused (the application will not open it); upgrade the application or restore a backup made by this release.
Several processes starting together migrate one at a time (a file lock beside the database).

## Before you upgrade
1. Note the running version: `GET /api/health` (shows `version`).
2. Take a full backup of the volume (database, settings, caches); the application may keep running:
   ```
   python scripts/fmea_backup.py backup /backups/fmea-$(date +%F).tar.gz --data-dir /data
   ```
   In the container: `docker compose exec app python scripts/fmea_backup.py backup /data/backups/fmea.tar.gz` (then copy it off the volume).
3. Keep the backup somewhere other than the volume.

## Upgrade
1. Pull or build the new image and start it on the same volume (`docker compose up -d`).
2. Check `GET /api/health` answers with the new version, and look at the log: a successful upgrade logs nothing unusual; a failed one stops start-up with `Upgrading the database to version N (…) failed … The database was left at version M. A backup … is at …`.
3. Check the schema version: `sqlite3 /data/fmea.db 'PRAGMA user_version;'` (the number of the newest migration, see `memory/db.py::MIGRATIONS`).
4. Open a project and check its scans and findings load.

## Rollback
Use the backup from "Before you upgrade" (it also covers settings and caches). Stop the application, then:
```
python scripts/fmea_backup.py restore /backups/fmea-2026-12-05.tar.gz --data-dir /data --force
```
`--force` keeps the current database aside as `fmea.db.before-restore-<timestamp>` and restores over it. Without `--force` a restore only
works onto a clean volume. Then start the **previous** release's image. A restore refuses an archive made by a newer release than the one running the script.
If only the database migration failed and nothing else changed, the automatic pre-upgrade copy is enough: stop the application, copy
`fmea.db.pre-v<N>-<timestamp>.bak` over `fmea.db` (and delete `fmea.db-wal` and `fmea.db-shm`), and start the previous release.

## Restore onto a new machine
Create an empty volume, run `restore` with `--data-dir` pointing at it (no `--force`), start the application on it. Provider keys are encrypted with `FMEA_SECRET_KEY`: set the **same** key, or re-enter the keys in Settings.

## Housekeeping
`fmea.db.pre-v*.bak` files are not removed automatically; delete old ones once an upgrade is verified.
