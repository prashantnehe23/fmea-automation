# ADR-027: Authentication, Roles, Server-Side Results and Repository Credentials

**Status:** Accepted (engineer, 2026-11-21) with the proposed options: Authlib for OIDC, standard-library scrypt for local passwords, fine-grained token first for repository access (GitHub App when B-012 starts)  **Date:** 2026-11-21  **Backlog:** B-015 (also covers the credential part of B-043)

## Context
Every API route is open, including those that set provider keys and delete scenarios. The "personas" are a dropdown (Developer, Risk Manager, SRE, Security Engineer, Executive). Scan results live in browser `localStorage` (the server keeps `scan_snapshots`, but the UI reads the browser copy), so a teammate sees "No scan data" for a project that has scans. Adjustments record `source` (manual or chat) but not the person. Only public GitHub repositories can be scanned (`core/github_fetcher.py`). ADR-026 proposes one organisation per install, which shapes the choices below.

## Proposed decision
1. **Sign-in.** OpenID Connect single sign-on (authorisation code flow with PKCE) against the customer's identity provider, plus one **local administrator account** created on first start so an install works before SSO is configured and can recover from a broken SSO setup. **DECIDE:** library for the OIDC client: `Authlib` (maintained, handles discovery, JWKS and token validation; a new dependency, recommended) or a small hand-written client on `httpx` (no dependency, but we would own token and signature validation, which is easy to get wrong).
2. **Local password storage.** `hashlib.scrypt` from the standard library, with a per-user salt and constant-time comparison; no new dependency. Alternative: `argon2-cffi` (a stronger default, one more dependency). **DECIDE** if you prefer argon2.
3. **Sessions.** Server-side session records in SQLite referenced by a random identifier in an `HttpOnly`, `Secure`, `SameSite=Lax` cookie. Benefits over bearer tokens held by the browser: revocable, nothing readable by page scripts, works with the SSE streams. Trade-off: state in the database. State-changing requests also need a custom header (CSRF defence for a same-origin single-page app).
4. **Roles.** `admin`, `security_engineer`, `risk_manager`, `developer`, `viewer`. Mapping from today's personas: Executive to `viewer`, SRE to `developer`. Rules enforced on the server by a route dependency: settings and keys: admin; score changes and chat proposals applied: security_engineer; scans and fixes: developer and above; reading: every role. Roles come from an identity-provider group claim mapped in configuration, or are set by an admin. The persona switcher is removed outside demo mode (an environment flag).
5. **Every route needs a session** except health and the sign-in endpoints. A test enumerates `app.routes` and fails when a new route lacks the dependency, so the rule cannot silently erode.
6. **Server-side results.** The UI reads scan results and history from the API (`scan_snapshots`); `localStorage` becomes a cache only. A workspace has members; one organisation per install (ADR-026) means workspace membership is a table of user to workspace.
7. **Audit.** Adjustments, chat proposals and key changes record the signed-in user id. Existing rows keep their `source` and get no user.
8. **Migration.** Existing projects, scans and adjustments are attributed to a default workspace owned by the first administrator. Tested on a copy of a real database (B-015 criterion 6).
9. **Repository credential (B-043).** **DECIDE:** (a) a fine-grained personal access token per workspace, read-only on selected repositories, stored encrypted (ADR-026): works for a self-hosted install behind a firewall because nothing needs to reach it from outside; or (b) a GitHub App installation: short-lived tokens and finer permissions, but the pull-request check (B-012) wants webhooks, which a firewalled install cannot receive. Proposed: start with (a), add (b) when B-012 starts. The token is never sent to a model, never logged and never returned by the API after saving.

## Consequences
- Every page and route changes at once, which is why B-048 phase 1 (findings-first interface) is built together with this work.
- The first-run flow gains a step: create the administrator, then optionally configure SSO.
- Without a configured identity provider the install is protected by the local account only; that is stated in the security statement.

## Acceptance mapping (B-015)
All routes return 401 without a session (enumerating test); a developer cannot apply a score change or set a key (tests); a scan from one browser appears in a second browser for another user of the workspace (browser check); adjustments and chat proposals record the user (test); existing data loads after migration (test on a database copy).

## Alternatives not chosen
A hosted identity service as the only option (adds a third party for self-hosted installs); JWTs in `localStorage` (readable by page scripts and not revocable); per-route role checks written by hand without the enumerating test (drifts).

## Amendments made during implementation (2026-11-21)
- **Workspace membership (item 6) is organisation-wide for now.** Every signed-in user of an install can read every project; roles limit actions, not visibility. A user-to-project table is a follow-up when a customer needs it.
- **Default workspace owned by the first administrator (item 8) was not built.** Existing data carries no owner, and nothing reads one yet.
- **Audit (item 7) stores the username, not the user id,** on adjustments (`adjusted_by`) and proposals (`decided_by`); key, model, reasoning and user changes and sign-ins go to `audit_events` (user id and username, no secrets). There is no screen or API to read the audit trail yet.
- **Single sign-on users:** the identity provider is the authority for their role and password; an administrator cannot change either (409) and can still disable the account locally.
- **Additions from the independent review:** setup is allowed only while no active administrator exists (single-sign-on users do not close it) and can require `FMEA_SETUP_TOKEN`; sign-in failures are counted per client address and normalised username, with a bounded table; the session cookie is `Secure` unless `FMEA_COOKIE_SECURE=0`; the OIDC callback is bound to the starting browser by a state cookie; `/docs` and `/openapi.json` are off unless `FMEA_API_DOCS=1`; the pricing refresh is a POST.

## Amendment for B-043 (2026-11-21)
- **Repository credentials are stored per GitHub owner, not per workspace.** A fine-grained token belongs to one user or organisation, and one install serves one organisation (ADR-026), so the owner is the natural key. The owner `*` is a deliberate catch-all for classic tokens and must be typed explicitly.
- **Scan access equals read access to everything the token reaches.** Anyone with the scan role can scan any repository URL the stored token can read; its code goes to the model provider and the findings are visible to the install. Mitigations built: the catch-all must be explicit and the UI warns that it is wider, every scan that uses a stored token is audited (`scan_with_stored_token`, user and repository), and only administrators manage tokens. Not built: an allowed-repository list per credential (follow-up if a customer needs it).
- The token is attached only to requests to `api.github.com`, is stripped on redirects to another scheme or host, is validated as printable ASCII on save, and never appears in errors (non-HTTP failures are replaced by a generic message).

## Amendment for B-064: project membership and project-scoped access (**Accepted**, engineer, 2026-12-05, as drafted; answers under Decided)

### Context
The first amendment above left workspace membership organisation-wide: every signed-in user can read every project, and roles limit actions, not visibility. Several teams in one install would see each other's code and findings, and could ask for fixes on any scan id. A stored repository token (B-043) reaches every repository of its owner for anyone who may scan; a CI token (`api_tokens.scope_repo`) is limited to a single repository or none. Project-scoped routes identify the project in different ways: `project_id` (`/api/projects/{id}/…`), `workspace_id` (path or request body: chat, scoring, findings, telemetry, eval, sources), a scan job id (B-060), a chat proposal id, a remediation id. A workspace is linked to a project only by the names (portfolio name, project name).

### Proposed decision
1. **Membership.** New table `project_members(project_id, user_id, role)`, role `owner | member | viewer`, one row per user per project (migration 4 in `memory/db.py::MIGRATIONS`, B-062). **Administrators are implicitly members of every project** (no rows) and manage everything.
2. **Effective permission = the organisation role AND the project role.** The organisation role still decides what kind of action a person may take (ADR-027 item 4); the project role can only narrow it for that project: `viewer` = `read` only; `member` = whatever the organisation role allows; `owner` = member, plus manages the project's members. An organisation `viewer` who owns a project still cannot scan. The creator of a project becomes its `owner`.
3. **A non-member gets 404, never 403,** on every project-scoped route (scans, findings, sources, fixes, chat, telemetry, eval, adjustments, SARIF, PR-check and crypto/CBOM routes, scan jobs), so the existence of another team's project is not revealed. A member whose project role is too low gets 403 (they already know it exists).
4. **Lists are filtered, not refused:** `GET /api/portfolios`, `/api/workspace`, and any aggregate across projects (dashboards, telemetry summaries) include only projects the person may see. A portfolio is shown to a person when they can see at least one project in it, or when it has no project yet.
5. **Project resolution.** One explicit link, `workspaces.project_id` (migration 4, backfilled from the current portfolio-name and project-name join; set when a scan creates or finds its workspace). One function `core/access.py::project_role(user, project_id)` answers membership; `project_of_workspace`, `project_of_job` and `project_of_proposal` resolve the rest. A workspace with no project (an ad-hoc pasted scan) and a job without one is visible to its creator and to administrators only.
6. **Enforcement is central and enumerated.** A second table next to `api/policy.py::POLICY` (`PROJECT_SCOPE`) names, for every route, how its project is found (`project_id`, `workspace_id`, `scan_id`, `proposal_id`, `body.workspace_id`, … or `org-wide`). The app-wide `enforce` dependency checks path-parameter routes before the handler runs; routes whose project id is in the request body call `access.require(request, workspace_id, need)` as the first line of the handler. **A test enumerates `app.routes` and fails when a route is in neither table**, and a policy-matrix test drives every scoped route as member, viewer, non-member and administrator and expects 2xx/403/404/2xx. The scan-job visibility function `can_view_job` (B-060) becomes a call to the same resolver.
7. **Tokens.** CI tokens: `api_tokens.scope_repo` becomes `scope_repos` (a list of `owner/repo`, `owner/*` allowed; migration 4 copies the old single value into a one-item list; empty list = any repository, as today, and the UI says so). A PR check or scan of a repository outside the list is refused with the existing plain message. **Stored repository credentials (B-043):** each owner entry may carry an allow-list of repositories; a scan, preview or PR check of a repository outside it does not use the token (it falls back to public access and fails with a plain message if the repository is private). A token without a list keeps today's behaviour and the UI keeps warning that it reaches everything of its owner.
8. **Migration.** Every existing user becomes a `member` of every existing project (nothing disappears on upgrade; criterion 3 of B-064); existing workspaces are linked to their project by name; unlinked ones stay administrator-only. **New users get no membership** until an owner or administrator adds them (no access by default; administrators see all). Single-sign-on users arrive the same way.
9. **Membership API (no UI in B-064):** `GET/PUT/DELETE /api/projects/{id}/members[/{user_id}]` for the project's owners and administrators; every change is written to `audit_events` (`project_member_added`, `…_changed`, `…_removed`). A project must keep at least one owner or administrator-only ownership; the last owner cannot be removed by another owner.
10. **Remediation results** (`remediation_store`, in memory) are stored with their workspace and creator so `GET /api/remediate/{id}` can apply the same check.

### Alternatives considered
- **Organisation-wide visibility (today).** Simplest; unacceptable once more than one team shares an install.
- **Membership at portfolio level.** Fewer rows, but a portfolio mixes teams in practice (ADR-002) and the unit of code and findings is the project.
- **Roles per project replacing the organisation roles.** One concept instead of two, but loses the install-wide `admin` and `settings`/`users` split and duplicates every role matrix per project.
- **Check each route by hand in its handler.** The pattern ADR-027 already rejects: it drifts; hence the enumerating test.
- **403 for non-members.** Easier to debug, but reveals which projects exist.
- **Postgres row-level security.** Not available on SQLite (ADR-001).

### Consequences
- Every project-scoped route gains a check; the policy-matrix test is the safety net. Cost per request: one indexed lookup.
- The UI shows fewer projects to non-admins; an install upgraded from an earlier release shows the same as before until memberships are narrowed (migration 8).
- **Members screen, "who can see this project" and token allow-list editing are not in this item** (API only); proposed as a UI follow-up.
- Existing in-flight sessions keep working; nothing is signed out.
- `risk_manager` and `viewer` organisation roles lose install-wide reading unless added to projects (see question 3).

### Questions for the engineer
1. Roles as in item 2 (`viewer` read-only, `member` = organisation role, `owner` also manages members)? 
2. New users get **no access until added** (item 8)? Alternative: a setting "new users join every project".
3. Should the organisation roles `risk_manager` and `viewer` (executives) keep **install-wide read access** to every project, with membership only restricting people who act on projects? Or do they, too, see only their projects (proposed)?
4. Stored repository token: is a per-token **allow-list** enough (item 7), or must a stored token only be used for the repository linked to the project the scan runs in?
5. Non-members get **404** everywhere (item 3)?
6. A workspace with no project link visible to its creator and administrators only (item 5): acceptable?

### Decided (engineer, 2026-12-05)
1. **Roles** `owner | member | viewer`; the effective permission is the **lower** of the organisation role and the project role.
2. **New users get no access** until an administrator or owner adds them; there is no "join every project" setting.
3. **`risk_manager` and `viewer` see only their own projects**; no install-wide read.
4. **A stored repository token is used only for its owner's repository allow-list**; a repository outside the list is refused with a plain message (a token saved without a list keeps reaching everything of its owner, and the settings screen keeps saying so).
5. **Non-members get 404 everywhere.**
6. **A workspace with no project is visible to its creator and administrators only.**
Every route is in `api/policy.py::PROJECT_SCOPE`; a test fails when one is missing. The membership screen is out of scope (not a backlog item yet). Migration number: 5 (4 was taken by B-088's inventory tables).

### Implementation notes (B-064)
- `core/access.py` holds the checks; `memory/project_members.py` the table functions; `api/routers/members.py` the membership API.
- The path- and query-carried ids (`project_id`, `workspace_id`, `portfolio_id`, `scan_id`, `proposal_id`, `remediation_id`) are checked centrally in `enforce`; routes that carry the project in the body (or by name) call `core.access` first thing in the handler.
- A portfolio's write checks need member-or-owner on at least one visible project (or an empty portfolio); deleting a portfolio needs write on every project in it.
- A project creator becomes its `owner` (the creating administrator is a row too, so an owner can leave while an administrator remains an owner).
- Remediation results (in memory) carry their workspace and creator (`api/store.py::remediation_owner`).
