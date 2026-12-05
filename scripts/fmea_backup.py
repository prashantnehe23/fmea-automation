"""B-062: back up and restore the whole data volume (database, settings, caches) as one archive.

    python scripts/fmea_backup.py backup  ARCHIVE.tar.gz   [--data-dir DIR]
    python scripts/fmea_backup.py restore ARCHIVE.tar.gz   [--data-dir DIR] [--force]

DIR defaults to $FMEA_DATA_DIR (the volume the container mounts, ADR-026). The database is copied with SQLite's online
backup, so the application may keep running. A restore refuses to overwrite a database that holds data unless --force
is given (the old one is then kept beside it as fmea.db.before-restore-*), and refuses an archive from a newer release.
"""
import argparse
import io
import json
import os
import sqlite3
import sys
import tarfile
import tempfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

DB_NAME = "fmea.db"
SKIP_SUFFIXES = (".migrate.lock", ".bak", "-wal", "-shm")


class BackupError(RuntimeError):
    pass


def _latest_version() -> int:
    from memory import db
    return max(m.version for m in db.MIGRATIONS)


def _volume_files(data_dir: Path):
    for path in sorted(data_dir.rglob("*")):
        if path.is_file() and not path.name.startswith(DB_NAME) and not path.name.endswith(SKIP_SUFFIXES):
            yield path


def backup(data_dir: Path, archive: Path) -> dict:
    from memory import migrations
    db_path = data_dir / DB_NAME
    if not db_path.exists():
        raise BackupError(f"No database at {db_path}. Is the data directory right? (--data-dir or FMEA_DATA_DIR)")
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / DB_NAME
        migrations.online_backup(db_path, copy)
        version = migrations.user_version(copy)
        manifest = {"created": datetime.now().isoformat(), "schema_version": version,
                    "files": [str(p.relative_to(data_dir)) for p in _volume_files(data_dir)]}
        archive.parent.mkdir(parents=True, exist_ok=True)
        with tarfile.open(archive, "w:gz") as tar:
            tar.add(copy, arcname=DB_NAME)
            for rel in manifest["files"]:
                tar.add(data_dir / rel, arcname=rel)
            raw = json.dumps(manifest, indent=2).encode()
            info = tarfile.TarInfo("MANIFEST.json")
            info.size = len(raw)
            tar.addfile(info, io.BytesIO(raw))
    return manifest


def restore(archive: Path, data_dir: Path, force: bool = False) -> dict:
    with tarfile.open(archive, "r:gz") as tar:
        names = tar.getnames()
        if "MANIFEST.json" not in names or DB_NAME not in names:
            raise BackupError(f"{archive} is not an archive made by this script.")
        manifest = json.load(tar.extractfile("MANIFEST.json"))
        if manifest["schema_version"] > _latest_version():
            raise BackupError(f"This backup is from a newer release (schema version {manifest['schema_version']}, this release "
                              f"understands {_latest_version()}). Upgrade the application first.")
        data_dir.mkdir(parents=True, exist_ok=True)
        target = data_dir / DB_NAME
        if target.exists() and _holds_data(target):
            if not force:
                raise BackupError(f"{target} already holds data. Restore onto a clean volume, or pass --force to keep the current "
                                  "database aside and restore over it.")
            aside = target.with_name(f"{DB_NAME}.before-restore-{datetime.now().strftime('%Y%m%dT%H%M%S')}")
            target.rename(aside)
            for suffix in ("-wal", "-shm"):
                leftover = Path(str(target) + suffix)
                if leftover.exists():
                    leftover.unlink()
        for member in tar.getmembers():
            if member.name == "MANIFEST.json":
                continue
            if member.name.startswith("/") or ".." in Path(member.name).parts:
                raise BackupError(f"Unsafe path in the archive: {member.name}")
            tar.extract(member, data_dir, filter="data")
    conn = sqlite3.connect(str(target))
    try:
        if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise BackupError("The restored database failed its integrity check.")
    finally:
        conn.close()
    return manifest


def _holds_data(db_path: Path) -> bool:
    conn = sqlite3.connect(str(db_path))
    try:
        return conn.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchone()[0] > 0
    finally:
        conn.close()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["backup", "restore"])
    parser.add_argument("archive", type=Path)
    parser.add_argument("--data-dir", type=Path, default=None)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)
    data_dir = args.data_dir or (Path(os.environ["FMEA_DATA_DIR"]) if os.environ.get("FMEA_DATA_DIR") else None)
    if data_dir is None:
        print("Set FMEA_DATA_DIR or pass --data-dir: the directory that holds fmea.db.", file=sys.stderr)
        return 2
    try:
        manifest = backup(data_dir, args.archive) if args.command == "backup" else restore(args.archive, data_dir, args.force)
    except BackupError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"{args.command} ok: schema version {manifest['schema_version']}, {len(manifest['files'])} file(s) besides the database")
    return 0


if __name__ == "__main__":
    sys.exit(main())
