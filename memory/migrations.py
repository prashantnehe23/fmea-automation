"""
memory/migrations.py — B-062: versioned schema migrations for the SQLite database.

The schema version lives in `PRAGMA user_version`. `ensure_schema(path, migrations)` brings a database up to the newest
version once per process (and once at a time across processes, by a file lock), instead of every connection re-running
DDL and an ALTER loop (which raced when several connections opened an old database together). Before any migration touches
a database that already holds data, an online backup is written beside it. Each numbered migration runs in one transaction
(unless it declares itself `atomic=False` because it manages its own); a failing one leaves the version, and the data,
at the earlier state and names the backup to restore.
"""

from __future__ import annotations

import sqlite3
import threading
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable

try:
    import fcntl
except ImportError:                      # not on Windows; there is then no cross-process lock, only the in-process one
    fcntl = None  # type: ignore[assignment]


@dataclass(frozen=True)
class Migration:
    version: int
    name: str
    apply: Callable[[sqlite3.Connection], None]
    atomic: bool = True


class MigrationError(RuntimeError):
    """A migration failed or the database is not one this version can open; the message says what to do."""


_process_lock = threading.Lock()
_ready: set[str] = set()


def forget(path: Path | str | None = None) -> None:
    """Make the next ensure_schema() check again (tests; a database file replaced under a running process)."""
    with _process_lock:
        _ready.discard(str(path)) if path else _ready.clear()


def user_version(path: Path | str) -> int:
    conn = sqlite3.connect(str(path))
    try:
        return conn.execute("PRAGMA user_version").fetchone()[0]
    finally:
        conn.close()


def _has_data(conn: sqlite3.Connection) -> bool:
    return conn.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchone()[0] > 0


def backup_path(path: Path, from_version: int) -> Path:
    return path.with_name(f"{path.name}.pre-v{from_version + 1}-{datetime.now().strftime('%Y%m%dT%H%M%S%f')}.bak")


def online_backup(path: Path, dest: Path) -> None:
    """A consistent copy of a database that may be in use (SQLite's backup API, not a file copy)."""
    src = sqlite3.connect(str(path))
    try:
        out = sqlite3.connect(str(dest))
        try:
            src.backup(out)
        finally:
            out.close()
    finally:
        src.close()


def _enable_wal(conn: sqlite3.Connection) -> None:
    """Switching to WAL needs exclusive access and SQLite will not wait out the busy timeout for it: ask for a few seconds."""
    deadline = time.time() + 10
    while True:
        try:
            conn.execute("PRAGMA journal_mode=WAL")
            return
        except sqlite3.OperationalError:
            if time.time() > deadline:
                raise
            time.sleep(0.05)


def ensure_schema(path: Path, migrations: list[Migration]) -> None:
    key = str(path)
    if key in _ready and path.exists():
        return
    latest = max(m.version for m in migrations)
    with _process_lock:
        if key in _ready and path.exists():
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        lock = open(str(path) + ".migrate.lock", "w")
        try:
            if fcntl is not None:
                fcntl.flock(lock, fcntl.LOCK_EX)
            _migrate(path, migrations, latest)
        finally:
            if fcntl is not None:
                fcntl.flock(lock, fcntl.LOCK_UN)
            lock.close()
        _ready.add(key)


def _migrate(path: Path, migrations: list[Migration], latest: int) -> None:
    conn = sqlite3.connect(str(path), timeout=30, isolation_level=None)
    conn.row_factory = sqlite3.Row
    try:
        _enable_wal(conn)
        current = conn.execute("PRAGMA user_version").fetchone()[0]
        if current > latest:
            raise MigrationError(f"This database is at schema version {current}, newer than this release understands ({latest}). "
                                 "It was written by a newer release: upgrade the application, or restore a backup made by this release.")
        pending = [m for m in sorted(migrations, key=lambda m: m.version) if m.version > current]
        if not pending:
            return
        backup = None
        if _has_data(conn):
            backup = backup_path(path, current)
            online_backup(path, backup)
        for m in pending:
            try:
                if m.atomic:
                    conn.execute("BEGIN EXCLUSIVE")
                m.apply(conn)
                conn.execute(f"PRAGMA user_version={m.version}")
                if m.atomic:
                    conn.execute("COMMIT")
            except Exception as exc:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                where = f" A backup taken before the upgrade is at {backup}; restore it with scripts/fmea_backup.py." if backup else ""
                raise MigrationError(f"Upgrading the database to version {m.version} ({m.name}) failed: {exc}. "
                                     f"The database was left at version {current}.{where}") from exc
            current = m.version
    finally:
        conn.close()
