"""B-096 (engineer decision 2026-12-06): GET /api/projects/{id}/member-candidates?q= — an owner (or administrator) looks users up by
username prefix to add them to the project. Returns id, username and display_name only, at most 10, for a query of at least 2 characters."""
import pytest
from fastapi.testclient import TestClient

from api.policy import POLICY, PROJECT_SCOPE
from test_auth import CSRF, _user, admin, app  # noqa: F401  (fixtures)
from test_b064_project_access import member, uid, world  # noqa: F401  (fixtures)


def url(project, q="zed"):
    return f"/api/projects/{project['id']}/member-candidates" + (f"?q={q}" if q is not None else "")


@pytest.fixture
def people(world):                                                            # noqa: F811
    for n in range(1, 16):
        _user(world.admin, f"zed{n:02d}", "developer")
    _user(world.admin, "Zoe", "developer")
    _user(world.admin, "gone1", "developer")
    world.admin.patch(f"/api/users/{uid(world.admin, 'gone1')}", json={"disabled": True})
    owner = _user(world.admin, "olga", "developer")                           # an organisation developer who owns project Alpha
    member(world.admin, world.a["id"], "olga", "owner")
    return SimpleOwner(owner)


class SimpleOwner:
    def __init__(self, client):
        self.client = client


def test_the_route_is_in_both_policy_tables_as_read_and_project_scoped():
    key = ("GET", "/api/projects/{project_id}/member-candidates")
    assert POLICY[key] == "read" and PROJECT_SCOPE[key] == "project_id"


def test_an_owner_finds_users_by_username_prefix_and_gets_exactly_three_fields(world, people):     # noqa: F811
    rows = people.client.get(url(world.a, "zed0")).json()
    assert [r["username"] for r in rows] == [f"zed0{n}" for n in range(1, 10)]
    assert all(set(r) == {"id", "username", "display_name"} for r in rows)


def test_an_administrator_may_search_too(world, people):                      # noqa: F811
    assert world.admin.get(url(world.a)).status_code == 200


def test_the_result_is_capped_at_ten_and_ordered_by_username(world, people):    # noqa: F811
    rows = people.client.get(url(world.a, "zed")).json()
    assert [r["username"] for r in rows] == [f"zed{n:02d}" for n in range(1, 11)]


def test_the_match_is_a_case_insensitive_prefix_and_wildcards_are_literal(world, people):     # noqa: F811
    assert [r["username"] for r in people.client.get(url(world.a, "zo")).json()] == ["Zoe"]
    assert [r["username"] for r in people.client.get(url(world.a, "ZOE")).json()] == ["Zoe"]
    assert people.client.get(url(world.a, "oe")).json() == []                        # a prefix, not "contains"
    for q in ("%25%25", "z_", "z%25"):
        assert people.client.get(url(world.a, q)).json() == []                       # % and _ are not wildcards


def test_a_disabled_account_is_not_offered(world, people):                     # noqa: F811
    assert people.client.get(url(world.a, "gone")).json() == []


def test_a_query_shorter_than_two_characters_is_refused_in_plain_words(world, people):    # noqa: F811
    for q in ("z", "%20", None):
        r = people.client.get(url(world.a, q))
        assert r.status_code == 422, q
    assert "at least 2 characters" in people.client.get(url(world.a, "z")).json()["detail"]


def test_a_member_who_is_not_an_owner_is_refused_a_viewer_too(world, people):     # noqa: F811
    for client in (world.alice, world.vic):
        r = client.get(url(world.a))
        assert r.status_code == 403 and r.json()["detail"] == "Only an owner of this project can do this."


def test_a_non_member_gets_404_even_an_owner_of_another_project(world, people):      # noqa: F811
    member(world.admin, world.b["id"], "bob", "owner")
    assert world.eve.get(url(world.a)).status_code == 404
    assert world.bob.get(url(world.a)).status_code == 404


def test_signing_in_is_required_and_a_ci_token_is_refused(world, people):               # noqa: F811
    from api.main import app as application
    assert TestClient(application, headers=CSRF).get(url(world.a)).status_code == 401
    created = world.admin.post("/api/tokens", json={"name": "ci", "repos": ["alpha/api"]}).json()
    ci = TestClient(application, headers={"Authorization": f"Bearer {created['token']}", **CSRF})
    assert ci.get(url(world.a)).status_code == 403
