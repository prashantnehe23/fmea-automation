"""B-062: versioned migrations, online backup before an upgrade, backup and restore of the data volume."""
import importlib.util
import sqlite3
import sys
import threading
from pathlib import Path

import pytest

import core.settings as settings
import memory.db as db
from memory import migrations
from test_b061_stable_finding_id import old_database

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("fmea_backup", ROOT / "scripts" / "fmea_backup.py")
fmea_backup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fmea_backup)
LATEST = max(m.version for m in db.MIGRATIONS)


@pytest.fixture(autouse=True)
def fresh(monkeypatch, tmp_path):
    migrations.forget()
    yield
    migrations.forget()


def backups(path):
    return sorted(path.parent.glob(path.name + ".pre-v*.bak"))


def test_a_database_from_the_previous_release_upgrades_and_its_data_loads(monkeypatch, tmp_path):
    path = tmp_path / "old.db"
    old_database(path)                                           # a release before versioning: user_version 0, old scenarios table
    assert migrations.user_version(path) == 0
    monkeypatch.setattr(db, "_DB_PATH", path)
    rows = {r["failure_mode"]: r for r in db.get_locked_scenarios(1)}
    assert set(rows) == {"SQL injection", "Card leak"} and rows["SQL injection"]["rpn"] == 504
    assert migrations.user_version(path) == LATEST
    conn = sqlite3.connect(path)
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"scan_jobs", "spend_log"} <= tables
    assert conn.execute("SELECT COUNT(*) FROM adjustments").fetchone()[0] == 1       # data besides the scenarios survived
    conn.close()
    assert len(backups(path)) == 1                                # an online backup was written before the upgrade
    assert migrations.user_version(backups(path)[0]) == 0         # and it holds the database as it was


def test_a_new_database_is_created_at_the_latest_version_without_a_backup(monkeypatch, tmp_path):
    path = tmp_path / "new.db"
    monkeypatch.setattr(db, "_DB_PATH", path)
    db.get_locked_scenarios(1)
    assert migrations.user_version(path) == LATEST and backups(path) == []
    migrations.forget()
    db.get_locked_scenarios(1)                                    # opened again: nothing to do, still no backup
    assert backups(path) == []


def test_a_failing_migration_leaves_the_database_at_its_earlier_version_and_the_backup_restorable(monkeypatch, tmp_path):
    path = tmp_path / "old.db"
    old_database(path)
    monkeypatch.setattr(db, "_DB_PATH", path)
    db.get_locked_scenarios(1)                                    # now at LATEST; add one more release's worth below

    def breaks(conn):
        conn.execute("CREATE TABLE half_done (x INTEGER)")        # then fails: this must not survive
        conn.execute("INSERT INTO no_such_table VALUES (1)")
    failing = db.MIGRATIONS + [migrations.Migration(LATEST + 1, "a bad one", breaks)]
    migrations.forget()
    with pytest.raises(migrations.MigrationError) as e:
        migrations.ensure_schema(path, failing)
    assert f"version {LATEST + 1}" in str(e.value) and f"left at version {LATEST}" in str(e.value) and ".bak" in str(e.value)
    assert migrations.user_version(path) == LATEST
    conn = sqlite3.connect(path)
    assert conn.execute("SELECT COUNT(*) FROM sqlite_master WHERE name='half_done'").fetchone()[0] == 0     # rolled back
    assert conn.execute("SELECT COUNT(*) FROM scenarios").fetchone()[0] == 2                                # data untouched
    conn.close()
    newest = backups(path)[-1]                                    # the backup taken before the failed step restores
    fresh_dir = tmp_path / "restored"
    fresh_dir.mkdir()
    (fresh_dir / "fmea.db").write_bytes(newest.read_bytes())
    monkeypatch.setattr(db, "_DB_PATH", fresh_dir / "fmea.db")
    migrations.forget()
    assert len(db.get_locked_scenarios(1)) == 2 and migrations.user_version(fresh_dir / "fmea.db") == LATEST


def test_a_database_from_a_newer_release_is_refused_with_a_plain_message(monkeypatch, tmp_path):
    path = tmp_path / "future.db"
    conn = sqlite3.connect(path)
    conn.execute(f"PRAGMA user_version={LATEST + 5}")
    conn.execute("CREATE TABLE t (x)")
    conn.commit()
    conn.close()
    monkeypatch.setattr(db, "_DB_PATH", path)
    with pytest.raises(migrations.MigrationError, match="newer than this release"):
        db.get_locked_scenarios(1)
    assert migrations.user_version(path) == LATEST + 5            # untouched


def test_backup_then_restore_on_a_clean_volume_gives_the_same_projects_scans_findings_users_and_settings(monkeypatch, tmp_path):
    from core import auth
    src = tmp_path / "src"
    src.mkdir()
    monkeypatch.setattr(db, "_DB_PATH", src / "fmea.db")
    monkeypatch.setattr(settings, "_SETTINGS_PATH", src / "settings.json")
    portfolio = db.create_portfolio("Shop")
    project = db.create_project(portfolio["id"], "api", "https://github.com/acme/shop")
    ws = db.upsert_workspace(type("W", (), {"customer": "Shop", "project": "api"})())
    scan_id = db.save_scan(ws, "fp1", "{}", 3, 0.5)
    db.upsert_scenario(ws, "fp1", "SQL injection", ["a"], 9, 8, 7, 504, b"", finding_id="f_" + "a" * 16)
    auth.create_user("dana", "correct-horse-battery", "developer")
    settings.set_setting("active_model", "gpt-5.1")
    (src / "workspaces").mkdir()
    (src / "workspaces" / "cache.json").write_text('{"k": 1}')

    def snapshot(base):
        conn = sqlite3.connect(base / "fmea.db")
        out = {t: conn.execute(f"SELECT * FROM {t} ORDER BY 1").fetchall() for t in ("portfolios", "projects", "scans", "scenarios", "users", "workspaces")}
        conn.close()
        return out
    before = snapshot(src)
    assert before["users"] and before["scans"] and before["scenarios"] and before["projects"]
    archive = tmp_path / "out" / "backup.tar.gz"
    manifest = fmea_backup.backup(src, archive)
    assert manifest["schema_version"] == LATEST and "settings.json" in manifest["files"] and "workspaces/cache.json" in manifest["files"]

    clean = tmp_path / "clean"
    fmea_backup.restore(archive, clean)
    assert snapshot(clean) == before
    assert (clean / "settings.json").read_text() == (src / "settings.json").read_text()
    assert (clean / "workspaces" / "cache.json").read_text() == '{"k": 1}'
    with pytest.raises(fmea_backup.BackupError, match="already holds data"):                  # never over live data by accident
        fmea_backup.restore(archive, clean)
    fmea_backup.restore(archive, clean, force=True)
    assert list(clean.glob("fmea.db.before-restore-*")) and snapshot(clean) == before


def test_restore_refuses_a_backup_from_a_newer_release(tmp_path, monkeypatch):
    src = tmp_path / "src"
    src.mkdir()
    conn = sqlite3.connect(src / "fmea.db")
    conn.execute(f"PRAGMA user_version={LATEST + 3}")
    conn.execute("CREATE TABLE t (x)")
    conn.commit()
    conn.close()
    archive = tmp_path / "b.tar.gz"
    fmea_backup.backup(src, archive)
    with pytest.raises(fmea_backup.BackupError, match="newer release"):
        fmea_backup.restore(archive, tmp_path / "clean")


def test_concurrent_first_opens_of_an_old_database_never_raise_database_is_locked(monkeypatch, tmp_path):
    """The flaky test_ac6 failure, reproduced: every connection used to run the DDL script (with the switch to WAL) itself."""
    old_switch = sys.getswitchinterval()
    sys.setswitchinterval(1e-6)                                   # make unlucky interleavings likely
    try:
        for round_ in range(60):
            path = tmp_path / f"old{round_}.db"
            old_database(path)
            monkeypatch.setattr(db, "_DB_PATH", path)
            migrations.forget()
            errors, seen = [], []

            def open_it():
                try:
                    seen.append(sorted(r["failure_mode"] for r in db.get_locked_scenarios(1)))
                except Exception as exc:
                    errors.append(repr(exc))
            threads = [threading.Thread(target=open_it) for _ in range(12)]
            [t.start() for t in threads]
            [t.join() for t in threads]
            assert errors == [] and len(seen) == 12 and all(s == ["Card leak", "SQL injection"] for s in seen), (round_, errors[:2])
            assert len(backups(path)) == 1                        # migrated exactly once
    finally:
        sys.setswitchinterval(old_switch)


def test_the_runbook_names_the_commands_and_the_rollback():
    text = (ROOT / "docs" / "RUNBOOK-UPGRADE.md").read_text()
    for needle in ("scripts/fmea_backup.py backup", "scripts/fmea_backup.py restore", "user_version", "Rollback", ".pre-v"):
        assert needle in text
