# B-096 report
| Criterion | Evidence |
|---|---|
| An owner or admin sees the members with their roles and can add, change and remove one | `MembersPanel.test.jsx`: 'shows every member with their project role', 'lets an owner change a role', 'lets an owner remove a member', 'lets an owner find a user by username and add them...', 'shows an administrator who is not a member the controls too' |
| A member or viewer sees no controls | 'shows a member or a viewer the list and no controls' |
| A refused change shows the API's plain message | 'shows the API's plain message when a change is refused...', 'shows the message when removing is refused', and the API-layer test that throws the exact refusal text |
| Member-candidates route: owner allowed, a non-owner member refused, non-member 404, exactly three fields, capped, minimum length | `tests/test_b096_member_candidates.py` (policy tables, owner and exactly `id`/`username`/`display_name`, admin, cap of 10 ordered by username, case-insensitive prefix with literal `%` and `_`, disabled left out, query under 2 characters 422, member and viewer 403, non-member and an owner of another project 404, no sign-in 401, CI token 403) |
Negative controls (each made at least one test fail): wildcard escaping removed, cap raised to 100, "manage" relaxed to "read", panel controls shown to everyone.
Suites: see the PR. Unverified: no real browser run.
