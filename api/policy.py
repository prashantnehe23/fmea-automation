"""
api/policy.py — B-015 (ADR-027): who may call what.

One table maps every route to a permission, and one dependency (`enforce`, applied to the whole app)
checks the session, the CSRF header and the role before any handler runs. A route that is missing
from POLICY is refused, and a test fails when one is added without an entry, so the rule cannot
erode silently.
"""

from __future__ import annotations

from fastapi import HTTPException, Request

from core import access, auth

SESSION_COOKIE = "fmea_session"
CSRF_HEADER, CSRF_VALUE = "x-requested-with", "fmea"

ALL = {"read", "scan", "chat", "score", "hierarchy", "hierarchy_delete", "settings", "users", "pr_check", "ci_config", "observe"}
TOKEN_PERMISSIONS = {"pr_check"}          # what an API token (CI) may do, and nothing else
ROLE_PERMISSIONS: dict[str, set[str]] = {
    "admin":             ALL,
    "security_engineer": {"read", "scan", "chat", "score", "hierarchy", "hierarchy_delete", "pr_check", "ci_config", "observe"},
    "risk_manager":      {"read", "chat", "hierarchy", "hierarchy_delete"},
    "developer":         {"read", "scan", "chat", "hierarchy", "pr_check"},
    "viewer":            {"read"},
}

POLICY: dict[tuple[str, str], str] = {
    # public: health, sign-in, and the page shell
    ("GET", "/api/health"): "public",
    ("GET", "/api/auth/status"): "public",
    ("POST", "/api/auth/setup"): "public",
    ("POST", "/api/auth/login"): "public",
    ("POST", "/api/auth/logout"): "public",
    ("GET", "/api/auth/oidc/login"): "public",
    ("GET", "/api/auth/oidc/callback"): "public",
    ("GET", "/{path:path}"): "public",
    # any signed-in user
    ("GET", "/api/auth/me"): "read",
    ("GET", "/api/scan/{scan_id}"): "read",
    ("GET", "/api/scans/{scan_id}"): "read",
    ("GET", "/api/scans/{scan_id}/events"): "read",
    ("GET", "/api/scans/{scan_id}/trace"): "read",
    ("GET", "/api/ops/summary"): "settings",
    ("GET", "/api/ops/bundle"): "settings",
    ("GET", "/api/agents/performance"): "observe",
    ("GET", "/api/outcomes/by-agent"): "observe",
    ("GET", "/api/projects/{project_id}/outcomes"): "read",
    ("GET", "/api/workspace/{workspace_id}/findings/{finding_id}/chain"): "read",
    ("GET", "/api/scans/{scan_id}/chains.ttl"): "read",
    ("GET", "/api/workspace"): "read",
    ("GET", "/api/workspace/{workspace_id}/scans"): "read",
    ("GET", "/api/workspace/{workspace_id}/scenarios"): "read",
    ("GET", "/api/workspace/{workspace_id}/findings"): "read",
    ("GET", "/api/portfolios"): "read",
    ("GET", "/api/projects/{project_id}/latest-scan"): "read",
    ("GET", "/api/remediate/{remediation_id}"): "read",
    ("GET", "/api/eval/history/{workspace_id}"): "read",
    ("GET", "/api/telemetry/{workspace_id}"): "read",
    ("GET", "/api/scoring/adjustments/{workspace_id}"): "read",
    ("GET", "/api/settings/models"): "read",
    ("GET", "/api/settings/model"): "read",
    ("GET", "/api/settings/reasoning"): "read",
    ("GET", "/api/settings/providers"): "read",
    ("GET", "/api/settings/spend"): "read",
    ("GET", "/api/chat/{workspace_id}"): "read",
    # scans and fixes
    ("POST", "/api/scan"): "scan",
    ("POST", "/api/scans/{scan_id}/cancel"): "scan",
    ("POST", "/api/scans/{scan_id}/resume"): "scan",
    ("POST", "/api/scans/{scan_id}/continue"): "scan",
    ("POST", "/api/scan/estimate"): "scan",
    ("GET", "/api/projects/{project_id}/usage"): "read",
    ("GET", "/api/projects/{project_id}/scans/active"): "read",
    ("POST", "/api/github/scan"): "scan",
    ("POST", "/api/github/preview"): "scan",
    ("POST", "/api/remediate"): "scan",
    ("POST", "/api/remediate/finding"): "scan",
    ("POST", "/api/remediate/decision"): "scan",
    # chat
    ("POST", "/api/chat"): "chat",
    ("POST", "/api/chat/stream"): "chat",
    ("POST", "/api/chat/proposals/{proposal_id}/dismiss"): "chat",
    # score changes (including unlocking a locked scenario)
    ("POST", "/api/scoring/adjustment"): "score",
    ("POST", "/api/workspace/{workspace_id}/findings/state"): "score",
    ("DELETE", "/api/workspace/{workspace_id}/scenarios"): "score",
    ("POST", "/api/chat/proposals/{proposal_id}/apply"): "score",
    # portfolios and projects
    ("POST", "/api/workspace"): "hierarchy",
    ("POST", "/api/portfolios"): "hierarchy",
    ("POST", "/api/portfolios/{portfolio_id}/projects"): "hierarchy",
    ("PATCH", "/api/projects/{project_id}"): "hierarchy",
    ("DELETE", "/api/portfolios/{portfolio_id}"): "hierarchy_delete",
    ("DELETE", "/api/projects/{project_id}"): "hierarchy_delete",
    ("DELETE", "/api/workspace/{workspace_id}/sources"): "hierarchy_delete",
    # settings and keys
    ("PATCH", "/api/settings/model"): "settings",
    ("PATCH", "/api/settings/reasoning"): "settings",
    ("PATCH", "/api/settings/spend"): "settings",      # B-063: only administrators raise the ceilings
    ("PUT", "/api/settings/providers/{provider_id}/key"): "settings",
    ("PUT", "/api/settings/providers/{provider_id}/endpoint"): "settings",
    ("POST", "/api/settings/models/custom"): "settings",
    ("DELETE", "/api/settings/models/custom/{model_id:path}"): "settings",
    ("DELETE", "/api/settings/providers/{provider_id}/key"): "settings",
    ("POST", "/api/settings/providers/{provider_id}/verify"): "settings",
    ("GET", "/api/settings/repo-credentials"): "settings",
    ("PUT", "/api/settings/repo-credentials"): "settings",
    ("DELETE", "/api/settings/repo-credentials"): "settings",
    ("POST", "/api/settings/pricing/refresh"): "settings",
    # pull-request check and the tokens CI uses (B-012)
    ("POST", "/api/import/sarif"): "scan",
    ("GET", "/api/projects/{project_id}/sarif"): "read",
    ("GET", "/api/projects/{project_id}/members"): "read",
    ("GET", "/api/projects/{project_id}/member-candidates"): "read",        # B-096: the handler requires a project owner (or administrator)
    ("PUT", "/api/projects/{project_id}/members/{user_id}"): "read",        # B-064: the handler requires a project owner (or administrator)
    ("DELETE", "/api/projects/{project_id}/members/{user_id}"): "read",
    ("POST", "/api/pr-check"): "pr_check",
    ("GET", "/api/projects/{project_id}/pr-check"): "read",
    ("PUT", "/api/projects/{project_id}/pr-check"): "ci_config",
    ("POST", "/api/portfolios/{portfolio_id}/inventory"): "ci_config",
    ("GET", "/api/portfolios/{portfolio_id}/inventory"): "read",
    ("GET", "/api/projects/{project_id}/crypto/stubs"): "read",
    ("GET", "/api/projects/{project_id}/crypto/exposure"): "read",
    ("POST", "/api/projects/{project_id}/cbom-releases"): "ci_config",
    ("GET", "/api/projects/{project_id}/cbom-releases"): "read",
    ("GET", "/api/projects/{project_id}/cbom-releases/{label}"): "read",
    ("GET", "/api/tokens"): "settings",
    ("POST", "/api/tokens"): "settings",
    ("DELETE", "/api/tokens/{token_id}"): "settings",
    # users
    ("GET", "/api/users"): "users",
    ("POST", "/api/users"): "users",
    ("PATCH", "/api/users/{user_id}"): "users",
}


# B-064 (ADR-027 amendment): how each route finds the project it belongs to, so access can be checked against membership.
#   public           no session needed
#   org              install-wide (settings, users, tokens, sign-in); the organisation role is the whole check
#   project_id, workspace_id, portfolio_id, scan_id, proposal_id, remediation_id
#                    carried in the path or the query string: `enforce` checks membership before the handler runs
#   body:<field>     carried in the request body (or names the project): the handler calls core.access first thing
#   list             returns only what the person may see
# A test fails when a route in POLICY is missing here, so a new route cannot skip the question.
PROJECT_SCOPE: dict[tuple[str, str], str] = {
    ("GET", "/api/health"): "public",
    ("GET", "/api/auth/status"): "public",
    ("POST", "/api/auth/setup"): "public",
    ("POST", "/api/auth/login"): "public",
    ("POST", "/api/auth/logout"): "public",
    ("GET", "/api/auth/oidc/login"): "public",
    ("GET", "/api/auth/oidc/callback"): "public",
    ("GET", "/{path:path}"): "public",
    ("GET", "/api/auth/me"): "org",
    ("GET", "/api/scan/{scan_id}"): "scan_id",
    ("GET", "/api/scans/{scan_id}"): "scan_id",
    ("GET", "/api/scans/{scan_id}/events"): "scan_id",
    ("GET", "/api/scans/{scan_id}/trace"): "scan_id",
    ("GET", "/api/ops/summary"): "org",
    ("GET", "/api/ops/bundle"): "org",
    ("GET", "/api/agents/performance"): "org",
    ("GET", "/api/outcomes/by-agent"): "org",
    ("GET", "/api/projects/{project_id}/outcomes"): "project_id",
    ("GET", "/api/workspace/{workspace_id}/findings/{finding_id}/chain"): "workspace_id",
    ("GET", "/api/scans/{scan_id}/chains.ttl"): "scan_id",
    ("GET", "/api/workspace"): "list",
    ("GET", "/api/workspace/{workspace_id}/scans"): "workspace_id",
    ("GET", "/api/workspace/{workspace_id}/scenarios"): "workspace_id",
    ("GET", "/api/workspace/{workspace_id}/findings"): "workspace_id",
    ("GET", "/api/portfolios"): "list",
    ("GET", "/api/projects/{project_id}/latest-scan"): "project_id",
    ("GET", "/api/remediate/{remediation_id}"): "remediation_id",
    ("GET", "/api/eval/history/{workspace_id}"): "workspace_id",
    ("GET", "/api/telemetry/{workspace_id}"): "workspace_id",
    ("GET", "/api/scoring/adjustments/{workspace_id}"): "workspace_id",
    ("GET", "/api/settings/models"): "org",
    ("GET", "/api/settings/model"): "org",
    ("GET", "/api/settings/reasoning"): "org",
    ("GET", "/api/settings/providers"): "org",
    ("GET", "/api/settings/spend"): "org",
    ("GET", "/api/chat/{workspace_id}"): "workspace_id",
    ("POST", "/api/scan"): "body:workspace",
    ("POST", "/api/scans/{scan_id}/cancel"): "scan_id",
    ("POST", "/api/scans/{scan_id}/resume"): "scan_id",
    ("POST", "/api/scans/{scan_id}/continue"): "scan_id",
    ("POST", "/api/scan/estimate"): "body:workspace",
    ("GET", "/api/projects/{project_id}/usage"): "project_id",
    ("GET", "/api/projects/{project_id}/scans/active"): "project_id",
    ("POST", "/api/github/scan"): "body:workspace",
    ("POST", "/api/github/preview"): "org",
    ("POST", "/api/remediate"): "body:scan_id",
    ("POST", "/api/remediate/finding"): "body:workspace_id",
    ("POST", "/api/remediate/decision"): "body:workspace_id",
    ("POST", "/api/chat"): "body:workspace_id",
    ("POST", "/api/chat/stream"): "body:workspace_id",
    ("POST", "/api/chat/proposals/{proposal_id}/dismiss"): "proposal_id",
    ("POST", "/api/scoring/adjustment"): "body:workspace_id",
    ("POST", "/api/workspace/{workspace_id}/findings/state"): "workspace_id",
    ("DELETE", "/api/workspace/{workspace_id}/scenarios"): "workspace_id",
    ("POST", "/api/chat/proposals/{proposal_id}/apply"): "proposal_id",
    ("POST", "/api/workspace"): "body:workspace",
    ("POST", "/api/portfolios"): "org",
    ("POST", "/api/portfolios/{portfolio_id}/projects"): "portfolio_id",
    ("PATCH", "/api/projects/{project_id}"): "project_id",
    ("DELETE", "/api/portfolios/{portfolio_id}"): "portfolio_id",
    ("DELETE", "/api/projects/{project_id}"): "project_id",
    ("DELETE", "/api/workspace/{workspace_id}/sources"): "workspace_id",
    ("PATCH", "/api/settings/model"): "org",
    ("PATCH", "/api/settings/reasoning"): "org",
    ("PATCH", "/api/settings/spend"): "org",
    ("PUT", "/api/settings/providers/{provider_id}/key"): "org",
    ("PUT", "/api/settings/providers/{provider_id}/endpoint"): "org",
    ("POST", "/api/settings/models/custom"): "org",
    ("DELETE", "/api/settings/models/custom/{model_id:path}"): "org",
    ("DELETE", "/api/settings/providers/{provider_id}/key"): "org",
    ("POST", "/api/settings/providers/{provider_id}/verify"): "org",
    ("GET", "/api/settings/repo-credentials"): "org",
    ("PUT", "/api/settings/repo-credentials"): "org",
    ("DELETE", "/api/settings/repo-credentials"): "org",
    ("POST", "/api/settings/pricing/refresh"): "org",
    ("POST", "/api/import/sarif"): "workspace_id",
    ("GET", "/api/projects/{project_id}/sarif"): "project_id",
    ("GET", "/api/projects/{project_id}/members"): "project_id",
    ("GET", "/api/projects/{project_id}/member-candidates"): "project_id",
    ("PUT", "/api/projects/{project_id}/members/{user_id}"): "project_id",
    ("DELETE", "/api/projects/{project_id}/members/{user_id}"): "project_id",
    ("POST", "/api/pr-check"): "body:repo",
    ("GET", "/api/projects/{project_id}/pr-check"): "project_id",
    ("PUT", "/api/projects/{project_id}/pr-check"): "project_id",
    ("POST", "/api/portfolios/{portfolio_id}/inventory"): "portfolio_id",
    ("GET", "/api/portfolios/{portfolio_id}/inventory"): "portfolio_id",
    ("GET", "/api/projects/{project_id}/crypto/stubs"): "project_id",
    ("GET", "/api/projects/{project_id}/crypto/exposure"): "project_id",
    ("POST", "/api/projects/{project_id}/cbom-releases"): "project_id",
    ("GET", "/api/projects/{project_id}/cbom-releases"): "project_id",
    ("GET", "/api/projects/{project_id}/cbom-releases/{label}"): "project_id",
    ("GET", "/api/tokens"): "org",
    ("POST", "/api/tokens"): "org",
    ("DELETE", "/api/tokens/{token_id}"): "org",
    ("GET", "/api/users"): "org",
    ("POST", "/api/users"): "org",
    ("PATCH", "/api/users/{user_id}"): "org",
}
CENTRAL_SCOPES = {"project_id", "workspace_id", "portfolio_id", "scan_id", "proposal_id", "remediation_id"}


def enforce(request: Request):
    """App-wide dependency: 401 without a session, 403 without the CSRF header or the role."""
    route = request.scope.get("route")
    method = "GET" if request.method == "HEAD" else request.method
    permission = POLICY.get((method, getattr(route, "path", "")))
    if permission is None:
        raise HTTPException(403, "This route has no access policy.")
    if permission == "public":
        return None
    bearer = request.headers.get("authorization", "")
    if bearer.lower().startswith("bearer "):
        token_user = auth.api_token_user(bearer[7:].strip())          # CI: no cookie, no CSRF header
        if token_user is None:
            raise HTTPException(401, "Invalid or revoked token.")
        if permission not in TOKEN_PERMISSIONS:
            raise HTTPException(403, "A token may only run the pull-request check.")
        request.state.user = token_user
        return token_user
    user = auth.session_user(request.cookies.get(SESSION_COOKIE))
    if user is None:
        raise HTTPException(401, "Sign in to continue.")
    if method not in ("GET", "OPTIONS") and request.headers.get(CSRF_HEADER) != CSRF_VALUE:
        raise HTTPException(403, "Missing request header.")
    if permission not in ROLE_PERMISSIONS.get(user["role"], set()):
        raise HTTPException(403, "Your role does not allow this.")
    request.state.user = user
    scope = PROJECT_SCOPE.get((method, getattr(route, "path", "")))
    if scope is None:
        raise HTTPException(403, "This route has no project-scope policy.")
    if scope in CENTRAL_SCOPES:                           # B-064: membership is checked here, before the handler
        raw = request.path_params.get(scope, request.query_params.get(scope))
        if raw is not None and str(raw).lstrip("-").isdigit():
            access.check_param(user, scope, int(raw), "read" if permission == "read" else "write")
    return user
