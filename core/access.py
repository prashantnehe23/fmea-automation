"""
core/access.py — B-064 (ADR-027 amendment): project-scoped access.

Effective permission is the organisation role (api/policy.py) AND the project role. A non-member gets 404, so the existence
of another team's project is not revealed; a member whose project role is too low gets 403. Administrators are members of
everything. A workspace with no project (an ad-hoc scan) belongs to its creator and administrators.

Needs: "read" (any member), "write" (member or owner), "manage" (owner: changes who belongs to the project).
"""

from __future__ import annotations

from fastapi import HTTPException

from memory import project_members as pm

NEEDS = {"read": 0, "write": 1, "manage": 2}          # the lowest role rank that satisfies each need (viewer, member, owner)
NOT_FOUND = "Not found."


def is_admin(user: dict | None) -> bool:
    return bool(user) and user.get("role") == "admin"


def _uid(user: dict | None) -> int | None:
    return (user or {}).get("id")


def role_on(user: dict | None, project_id: int) -> str | None:
    if is_admin(user):
        return "owner"
    return pm.role_of(project_id, _uid(user))


def check_project(user: dict | None, project_id: int, need: str = "read") -> str:
    role = role_on(user, project_id)
    if role is None:
        raise HTTPException(404, NOT_FOUND)
    if pm.RANK[role] < NEEDS[need]:
        raise HTTPException(403, "Your role on this project does not allow this." if need == "write"
                            else "Only an owner of this project can do this.")
    return role


def _own_or_admin(user: dict | None, created_by: int | None) -> None:
    if is_admin(user) or (created_by is not None and created_by == _uid(user)):
        return
    raise HTTPException(404, NOT_FOUND)


def check_workspace(user: dict | None, workspace_id: int, need: str = "read") -> None:
    exists, project_id, created_by = pm.project_of_workspace(workspace_id)
    if project_id is not None:
        check_project(user, project_id, need)
    elif exists:
        _own_or_admin(user, created_by)
    elif not is_admin(user):
        raise HTTPException(404, NOT_FOUND)


def check_workspace_names(user: dict | None, customer: str, project: str, need: str = "write") -> None:
    """A request that names its project (customer and project) rather than carrying an id."""
    exists, project_id, created_by = pm.workspace_by_names(customer, project)
    if project_id is not None:
        check_project(user, project_id, need)
    elif exists:
        _own_or_admin(user, created_by)           # someone else's project-less workspace is not ours to scan into


def check_portfolio(user: dict | None, portfolio_id: int, need: str = "read") -> None:
    """A portfolio is visible to a person who can see at least one of its projects, or when it has none yet."""
    if is_admin(user):
        return
    if not pm.portfolio_exists(portfolio_id):
        raise HTTPException(404, NOT_FOUND)
    roles = [role_on(user, pid) for pid in pm.projects_of_portfolio(portfolio_id)]
    seen = [r for r in roles if r is not None]
    if roles and not seen:
        raise HTTPException(404, NOT_FOUND)
    if need == "read":
        return
    if need == "delete":                              # every project in it must be one the person may change
        if any(pm.RANK[r] < NEEDS["write"] for r in roles if r is not None) or len(seen) != len(roles):
            raise HTTPException(403, "You can only delete a portfolio whose projects you can all change.")
    elif roles and not any(pm.RANK[r] >= NEEDS["write"] for r in seen):
        raise HTTPException(403, "Your role on this portfolio's projects is read-only.")


def check_job(user: dict | None, job: dict | None, need: str = "read") -> None:
    """A scan job: through its project, else its creator and administrators."""
    if job is None:
        raise HTTPException(404, NOT_FOUND)
    if job.get("workspace_id"):
        check_workspace(user, job["workspace_id"], need)
    else:
        _own_or_admin(user, job.get("owner_user_id"))


def check_param(user: dict | None, kind: str, value: int, need: str) -> None:
    """The central check for routes that carry their project (or what leads to it) in the path or query."""
    if kind == "project_id":
        check_project(user, value, need)
    elif kind == "workspace_id":
        check_workspace(user, value, need)
    elif kind == "portfolio_id":
        check_portfolio(user, value, need)
    elif kind == "scan_id":
        from memory import scan_jobs
        check_job(user, scan_jobs.get(value, with_result=False), need)
    elif kind == "proposal_id":
        workspace_id = pm.project_of_proposal(value)
        if workspace_id is None:
            if not is_admin(user):
                raise HTTPException(404, NOT_FOUND)
        else:
            check_workspace(user, workspace_id, need)
    elif kind == "remediation_id":
        from api.store import remediation_owner
        owner = remediation_owner.get(value)
        if owner is None:
            if not is_admin(user):
                raise HTTPException(404, NOT_FOUND)
        elif owner["workspace_id"]:
            check_workspace(user, owner["workspace_id"], need)
        else:
            _own_or_admin(user, owner["user_id"])


def visible_project_ids(user: dict | None) -> set[int] | None:
    """None means every project (administrators)."""
    return None if is_admin(user) else pm.project_ids_of(_uid(user) or -1)
