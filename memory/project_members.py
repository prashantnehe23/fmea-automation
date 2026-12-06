"""
memory/project_members.py — B-064 (ADR-027 amendment): who belongs to which project, and the lookups access checks need.

Roles: viewer < member < owner. Administrators are implicit members of every project and have no rows here.
"""

from __future__ import annotations

from datetime import datetime

import memory.db as db

ROLES = ("viewer", "member", "owner")
RANK = {role: i for i, role in enumerate(ROLES)}


def _one(sql: str, args: tuple = ()):
    with db._lock:
        conn = db.get_db()
        try:
            return conn.execute(sql, args).fetchone()
        finally:
            conn.close()


def _all(sql: str, args: tuple = ()) -> list:
    with db._lock:
        conn = db.get_db()
        try:
            return conn.execute(sql, args).fetchall()
        finally:
            conn.close()


def _write(sql: str, args: tuple = ()) -> int:
    with db._lock:
        conn = db.get_db()
        try:
            cur = conn.execute(sql, args)
            conn.commit()
            return cur.rowcount
        finally:
            conn.close()


def role_of(project_id: int, user_id: int | None) -> str | None:
    if user_id is None:
        return None
    row = _one("SELECT role FROM project_members WHERE project_id=? AND user_id=?", (project_id, user_id))
    return row["role"] if row else None


def set_member(project_id: int, user_id: int, role: str) -> None:
    assert role in ROLES
    _write("INSERT INTO project_members (project_id, user_id, role, created_at) VALUES (?, ?, ?, ?)"
           " ON CONFLICT(project_id, user_id) DO UPDATE SET role=excluded.role", (project_id, user_id, role, datetime.now().isoformat()))


def remove_member(project_id: int, user_id: int) -> bool:
    return _write("DELETE FROM project_members WHERE project_id=? AND user_id=?", (project_id, user_id)) == 1


def forget_project(project_id: int) -> None:
    _write("DELETE FROM project_members WHERE project_id=?", (project_id,))


def list_members(project_id: int) -> list[dict]:
    return [dict(r) for r in _all(
        "SELECT m.user_id, u.username, u.display_name, u.role AS org_role, u.disabled, m.role FROM project_members m"
        " JOIN users u ON u.id = m.user_id WHERE m.project_id=? ORDER BY u.username", (project_id,))]


def owner_count(project_id: int) -> int:
    return _one("SELECT COUNT(*) AS n FROM project_members WHERE project_id=? AND role='owner'", (project_id,))["n"]


def project_ids_of(user_id: int) -> set[int]:
    return {r["project_id"] for r in _all("SELECT project_id FROM project_members WHERE user_id=?", (user_id,))}


def project_of_workspace(workspace_id: int) -> tuple[bool, int | None, int | None]:
    """(workspace exists, its project id or None, who created it or None)."""
    row = _one("SELECT project_id, created_by FROM workspaces WHERE id=?", (workspace_id,))
    return (True, row["project_id"], row["created_by"]) if row else (False, None, None)


def workspace_by_names(customer: str, project: str) -> tuple[bool, int | None, int | None]:
    """The workspace with these names: (exists, project id, creator); the project itself when the workspace row is not there yet."""
    row = _one("SELECT project_id, created_by FROM workspaces WHERE customer=? AND project=?", (customer, project))
    if row:
        return True, row["project_id"], row["created_by"]
    pr = _one("SELECT pr.id FROM projects pr JOIN portfolios po ON po.id = pr.portfolio_id WHERE po.name=? AND pr.name=? ORDER BY pr.id LIMIT 1",
              (customer, project))
    return False, (pr["id"] if pr else None), None


def project_of_proposal(proposal_id: int) -> int | None:
    """The workspace of a chat proposal (proposal -> thread -> workspace)."""
    row = _one("SELECT t.workspace_id FROM chat_proposals p JOIN chat_threads t ON t.id = p.thread_id WHERE p.id=?", (proposal_id,))
    return row["workspace_id"] if row else None


def workspaces_of_project(project_id: int) -> list[int]:
    return [r["id"] for r in _all("SELECT id FROM workspaces WHERE project_id=?", (project_id,))]


def projects_of_portfolio(portfolio_id: int) -> list[int]:
    return [r["id"] for r in _all("SELECT id FROM projects WHERE portfolio_id=?", (portfolio_id,))]


def portfolio_exists(portfolio_id: int) -> bool:
    return _one("SELECT 1 FROM portfolios WHERE id=?", (portfolio_id,)) is not None
