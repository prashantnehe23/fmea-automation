"""B-064 test helper: a new user sees no project until someone adds them."""


def grant(admin, project_id, username, role="member"):
    uid = next(u["id"] for u in admin.get("/api/users").json() if u["username"] == username)
    response = admin.put(f"/api/projects/{project_id}/members/{uid}", json={"role": role})
    assert response.status_code == 200, response.text
