"""
api/routers/members.py — B-064 (ADR-027 amendment): who belongs to a project.

GET    /api/projects/{id}/members             — the project's members (any member)
GET    /api/projects/{id}/member-candidates?q= — look users up by username prefix to add them (project owners and administrators)
PUT    /api/projects/{id}/members/{user_id}   — add a user or change their role (project owners and administrators)
DELETE /api/projects/{id}/members/{user_id}   — remove a user (project owners and administrators)
"""

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from core import access, auth
from memory import project_members as pm

router = APIRouter(tags=["members"])


class MemberIn(BaseModel):
    role: str


def _user_exists(user_id: int) -> dict:
    row = next((u for u in auth.list_users() if u["id"] == user_id), None)
    if row is None:
        raise HTTPException(404, "Unknown user")
    return row


def _guard_last_owner(request: Request, project_id: int, user_id: int, becomes_owner: bool) -> None:
    """A project keeps an owner: an owner cannot remove or demote the last one (an administrator can)."""
    if (pm.role_of(project_id, user_id) == "owner" and not becomes_owner and pm.owner_count(project_id) <= 1
            and not access.is_admin(request.state.user)):
        raise HTTPException(409, "A project needs at least one owner. Make someone else an owner first, or ask an administrator.")


@router.get("/api/projects/{project_id}/members")
def list_members(project_id: int):
    return pm.list_members(project_id)


CANDIDATE_MIN_QUERY, CANDIDATE_LIMIT = 2, 10


@router.get("/api/projects/{project_id}/member-candidates")
def member_candidates(project_id: int, request: Request, q: str = ""):
    """B-096: users an owner may add, found by username prefix: id, username and display name only, at most 10."""
    access.check_project(request.state.user, project_id, "manage")
    q = q.strip()
    if len(q) < CANDIDATE_MIN_QUERY:
        raise HTTPException(422, f"Type at least {CANDIDATE_MIN_QUERY} characters to search for a user.")
    return auth.search_users(q, CANDIDATE_LIMIT)


@router.put("/api/projects/{project_id}/members/{user_id}")
def put_member(project_id: int, user_id: int, body: MemberIn, request: Request):
    access.check_project(request.state.user, project_id, "manage")
    if body.role not in pm.ROLES:
        raise HTTPException(422, f"The role must be one of: {', '.join(pm.ROLES)}.")
    target = _user_exists(user_id)
    if target.get("disabled"):
        raise HTTPException(409, "That account is disabled.")
    _guard_last_owner(request, project_id, user_id, body.role == "owner")
    existed = pm.role_of(project_id, user_id) is not None
    pm.set_member(project_id, user_id, body.role)
    auth.record_event(request.state.user, "project_member_changed" if existed else "project_member_added",
                      f"project {project_id}: {target['username']} as {body.role}")
    return {"project_id": project_id, "user_id": user_id, "role": body.role}


@router.delete("/api/projects/{project_id}/members/{user_id}")
def delete_member(project_id: int, user_id: int, request: Request):
    access.check_project(request.state.user, project_id, "manage")
    target = _user_exists(user_id)
    _guard_last_owner(request, project_id, user_id, False)
    removed = pm.remove_member(project_id, user_id)
    if removed:
        auth.record_event(request.state.user, "project_member_removed", f"project {project_id}: {target['username']}")
    return {"removed": removed}
