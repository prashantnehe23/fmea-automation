# FMEA Platform — Product Backlog

> Last updated: 2026-11-23 (system design review `docs/SYSTEM-DESIGN-REVIEW-2026-11.md`: B-058..B-069 approved in the suggested order); 2026-11-21 (re-prioritised for go-to-market from `docs/DISCOVERY-2026-11.md`; added B-042..B-051)  
> 2026-12-05 (proposed B-079..B-088 as PROPOSED pending engineer review; ADR-037..040 drafted, revised 2026-12-05 with the ontology foundation; see the "Proposed 2026-12-05" section at the end)  
> Single source of truth — `docs/BACKLOG.md`  
> Status: `[x]` Done · `[~]` In progress · `[ ]` Not started · Priorities: P0 must-have, P1 next, P2 later, P3 strategic

---

## Go-to-market build order (engineer-approved 2026-11-21) — supersedes earlier orderings

**Why the change:** the discovery review (`docs/DISCOVERY-2026-11.md`) found that scan quality is well advanced but no team can use the product on its own code: no sign-in, public repositories only, results held in the browser, no deployment package, no pull-request check or export. New discovery work is paused once the in-flight items land; the foundation below comes first, then evaluation credibility, then the discovery and prevention programme resumes.

**Rules for this order:** items marked *ADR first* start with a Draft ADR stating options, benefits and trade-offs; implementation starts only after the engineer accepts it (CLAUDE.md rule 5). Items without that mark can start immediately.

### Now — P0: one team can use it on its own code

| Order | Item | Title | ADR first | Depends on | Size |
|---|---|---|---|---|---|
| 1 | B-044 | Repository hygiene and an honest README — **done 2026-11-21** | no | none | S |
| 2 | B-048 phase 0 — **done 2026-11-21** | UX blockers: project selection, scan errors, key status, placeholders | no | none | S |
| 3 | B-042 — **implemented 2026-11-21, container run unverified** | Deployment model and container packaging | **yes** (ADR-026) | none | M |
| 4 | B-015 — **done 2026-11-21** | Sign-in, roles and server-side results | **yes** (ADR-027) | B-042 decision | L |
| 5 | B-043 — **done 2026-11-21** | Private repository access | no (covered by ADR-027) | B-015 | M |
| — | B-051 | Company landing page (go-to-market, not product code) | no | none | S, in progress |

Items 1 and 2 can run in parallel with the ADR work for items 3 and 4.

**ADRs accepted 2026-11-21:** ADR-019, 024, 026 and 027 (the last two with the recommended options). Licence choice (ADR-026 point 8) is still open and must be made before an image goes outside the company. ADR-028 (B-045) is written when B-031 is done. Build order from here: B-042, B-015, B-043, then the P1 list.

### Next — P1: credible in an evaluation and part of the team's workflow

| Order | Item | Title | ADR first | Depends on |
|---|---|---|---|---|
| 6 | B-031 — **done 2026-11-21** | Finding identity, lifecycle and lock semantics (moved up) | ADR-019 accepted | none |
| 7 | B-028 phase 0 — **implemented 2026-11-21, benchmark re-run open** | Remove the 7-finding cap; prioritised handling of large repositories (pulled forward) | no | B-031 |
| 8 | B-012 — **implemented 2026-11-21, real-repository run open** | Pull-request check (moved from P3) | ADR-029 (Accepted) | B-015, B-031, B-043 |
| 9 | B-040 — **implemented 2026-11-22, live measurements open** | Defensive framing and provider-block handling (P2 to P1: before any pilot) | ADR-024 accepted | none |
| 10 | B-047 | More model providers: Azure OpenAI, AWS Bedrock, Anthropic, local endpoint | no (extends ADR-011) | none |
| 11 | B-045 | SARIF import and export; CWE on every finding | **yes** (ADR-028) | B-031 |
| 12 | B-046 | Public benchmark on real code and head-to-head with Semgrep and CodeQL (absorbs B-026 targets) | no (extends ADR-023) | B-028 phase 0 |
| 13 | B-048 phase 1 | Findings-first UI and accessibility (absorbs B-034 phase 3 and B-004) | no | B-015 |
| 14 | B-011 | Report export for auditors and boards (moved up) | no | B-031 |
| 15 | B-049 | Fixes as pull requests | no | B-043 |
| 16 | B-016 | Ticketing (Jira, Linear) and Slack / Teams alerts (moved from P3, widened) | no | B-031 |
| 17 | B-052 | Model selection from published cyber benchmarks and our own evals (added 2026-11-22, engineer-approved at P1; before B-028 phase B) | **yes** (ADR for the default model and the eval method) | B-046 |
| 18 | B-056 — *added 2026-11-23, engineer-approved for today (P0, demo)* | Fix proposals that survive a restart, use the cited code and give a real diff (A, B, C) | **yes** (ADR-033, Accepted 2026-11-23) | B-053 |
| 19 | B-054 steps 2 and 3 — *engineer-approved 2026-11-23; both done 2026-11-23* | Left pane: counts (step 2, done); project switcher, breadcrumb and component picker (step 3, done, **ADR-034 Accepted 2026-11-23**) | step 3 only | B-054 step 1 |
| 20 | B-057 — *proposed 2026-11-23, not yet prioritised by the engineer* | Fixes in the language of the code, and a check that a fix parses beyond Python | no | B-056 |

### Approved from the system design review — *engineer accepted the suggested order 2026-11-23*

From `docs/SYSTEM-DESIGN-REVIEW-2026-11.md` (gaps G1-G12, evidence and reasons there). Order and priorities accepted by the engineer 2026-11-23. Items marked *ADR first* need an accepted ADR before code.

| Order | Item | Title | Priority | ADR first | Depends on | Size |
|---|---|---|---|---|---|---|
| 1 | B-058 | CI for this repository and a reproducible image (G5) | P0 | no | none | S |
| 2 | B-059 | Pre-pilot proof run: close every open live criterion (G10) | P0 | no | B-058, keys and a budget | M |
| 3 | B-063 | Spend ceiling on every scan type (G8) | P1 | no | none | S |
| 4 | B-061 | Stable finding id across API, UI and child records (G2) | P1 | **yes** | B-031 | M |
| 4a | B-089 | Finish id keying in the PR check and the actuary — *added 2026-12-05, engineer-approved P1*; lands before B-016, B-049 and B-011 | P1 | no (ADR-041) | B-061 | S |
| 5 | B-060 | Scans as durable jobs with one id and a bounded queue (G1) | P1 | **yes** | B-061 | M |
| 6 | B-062 | Versioned migrations, backup, restore and upgrade runbook (G3) | P1 | no | B-058 | S-M |
| 7 | B-064 | Project membership and project-scoped access (G6) | P1 | ADR-027 amendment | B-060 | M |
| 8 | B-065 | System threat model and customer data-flow statement (G11) | P1 | no | none | S-M |
| 9 | B-067 | Operator observability and diagnostic bundle (G7) | P2 | no | B-060 | M |
| 10 | B-068 | Outcome signal from human decisions; triage-acceptance metric (G9) | P2 (metric P1) | **yes** (extends ADR-005) | B-061 | M |
| 11 | B-066 | Move JSON state into the database (G4) | P2 | no | B-062 | S-M |
| 12 | B-069 | Remove the legacy Streamlit app from what ships (G12) | P2 | no | none | S |
| 13 | B-070 — *added 2026-12-02* | Explicit timeout and retry policy on every model call | P1 (before B-060) | no | none | S |
| 14 | B-071 — *added 2026-12-02* | Scan stage checkpoints and resume | P1 (after B-060) | **yes** | B-060 | M |
| 15 | B-072 — *added 2026-12-02* | In-run divergence checks on each agent's output | P2 | no | B-060, B-070 | M |

| 16 | B-073 — *added 2026-12-02, ADR-036 accepted 2026-12-04* | Model-call record and replay for development and tests | P1 (first of this group) | **yes** | none | M |
| 17 | B-074 — *added 2026-12-02* | Parallel batches within each scan stage | P1 | no | B-070 | M |
| 18 | B-075 — *added 2026-12-02* | Pull-request fast path with a wall-clock budget | P1 | no | B-074 | M |
| 19 | B-076 — *added 2026-12-02* | Incremental scans: reuse stage output of unchanged batches | P2 | **yes** | B-071 | M |
| 20 | B-077 — *added 2026-12-02* | Cut model output per stage: terse formats and a faster model for mechanical stages | P2 | **yes** | B-046, B-052 | M |
| 21 | B-078 — *added 2026-12-02* | Show findings as each batch finishes | P2 | no | B-074 | S |

B-060 also takes the atomic end-of-scan commit (added 2026-12-02, see its scope). Suggested order for the reliability and speed items: B-073, B-070, B-074, B-060, B-075, B-071, then B-076; B-072 feeds B-067; B-077 and B-078 after the P1 items. The engineer sets the final order. *Superseded 2026-12-05 by the two-lane build order below.*

B-061 comes before B-016, B-049 and B-011, because those publish finding references to external systems.

### Build order 2026-12-05: two lanes — *engineer-approved 2026-12-05; supersedes the suggested reliability order above and the proposed order below for the items it lists*

Two delivery threads run at once, one item at a time per lane: reliability (lane R) and new capability (lane N). Each item still follows its own rules (*ADR first* where marked, criteria proven by tests, CI green).

**Lane R: reliability**

| # | Item | Title | ADR | Depends on | Size |
|---|---|---|---|---|---|
| R1 | B-073 | Model-call record and replay; makes everything after it testable without live calls | ADR-036 Accepted | none | M |
| R2 | B-070 | Timeout and retry policy on every model call | no | none | S |
| R3 | B-063 | Spend ceiling on every scan type; before any new model-assisted stage ships and before paid live runs | no | none | S |
| R4 | B-060 | Scans as durable jobs (unblocked by B-061) | **yes** | B-061 | M |
| R4b | B-094 — *added 2026-12-05* | Show partial (budget-stopped) scans in the UI | no | B-060, B-063 | S |
| R5 | B-062 | Versioned migrations, backup, restore, upgrade runbook | no | B-058 | S-M |
| R6 | B-064 | Project membership and project-scoped access | ADR-027 amendment | B-060 | M |
| R7 | B-074 | Parallel batches within each scan stage (after B-080 phase 1 has added its stage, to avoid clashing pipeline edits) | no | B-070 | M |
| R8 | B-071 | Stage checkpoints and resume | yes | B-060, B-074 | M |
| R9 | B-097 — *added 2026-12-06, engineer-approved P1* | Spend limits by key owner, warnings, pre-scan prediction, continue budget-stopped scans | **yes** (ADR-044) | B-063, B-071 | M-L |
| R10 | B-075 | Pull-request fast path (moved after B-097, 2026-12-06) | no | B-060, B-074 | M |
| R11 | B-098 phase 1 with B-072 — *added 2026-12-06, engineer-approved P1* | Agent decision trace; B-072's in-run checks come from the same record | **yes** (ADR-045) | B-060, B-071, B-073 | M |
| R12 | B-098 phase 2 | Persisted per-agent scores and the fixture eval runner (replay, and live under a spend ceiling); includes lane N's synthetic fixtures | no | R11, B-097 | M |
| R13 | B-068 | Outcome signal and triage-acceptance metric (ADR first), attributed per agent through the trace | **yes** | R11 | M |
| R14 | B-098 phase 3 with B-067 | Agent performance view and the operations page | no | R12, R13 | M |

B-068's triage-acceptance metric (P1 for pilots) goes in after R5 once a pilot date is set.

**Lane N: new capability**

| # | Item | Title | ADR | Depends on | Size |
|---|---|---|---|---|---|
| N1 | B-080 phase 1 | Deterministic crypto inventory: code-index rules, manifest inventory, ontology instances, drift, standards table, CBOM per scan, PR-check gate | ADR-038 Accepted | B-087 | M |
| N2 | B-065 | System threat model and customer data-flow statement | no | none | S-M |
| N2a | B-065 follow-up | Landing page: remove the two claims the code does not back (B-065 criterion 3) | no | B-065 | S |
| N2b | B-090 — *added 2026-12-05, engineer-approved P1* | Refuse plain-text key storage without `FMEA_SECRET_KEY` (threat model G-3) | no | none | S |
| N2c | B-092 — *added 2026-12-05, engineer-approved P1* | Learning-memory default and a record-mode guard (G-4, G-7) | no | none | S |
| N2d | B-091 — *added 2026-12-05, engineer-approved P1* | Scanned code in prompts inside an untrusted-data block (G-1); before the first real B-073 recording and the B-059 proof run | no | none | M |
| N3 | B-080 phase 2 | Model context pass, OSV/GHSA enrichers, quantum-exposure factor, agility policy, test stubs, CBOM per release | ADR-038 Accepted | B-063, B-073 | M |
| N4 | B-088 | Identity layer | ADR-040 Accepted | B-087 | L |
| N5 | B-079 | Exploit-chain composition (fix order: greedy marginal risk removed, engineer 2026-12-06) | ADR-037 Accepted | B-088 | L |
| N6 | B-095, then B-096 — *engineer 2026-12-06* | Scan queue, cancel, resume and continue in the UI; project membership screen | no | B-060, B-064, B-071, B-097 | S + S |
| — | B-046 | Public benchmark on real code. *Deferred 2026-12-05 (engineer):* the baselines run once the agent-pipeline changes are done, by the engineer in the same keyed, budgeted session as B-059; nothing about the benchmark (manifest, labels, results) is committed for now | no | B-063 | M |

**Engineer gates (not thread work):** B-059 pre-pilot proof run (P0, needs keys and a budget). It runs after R2, R3 and B-091 (B-091 changes prompts, and replay recordings key on prompts) so live runs are bounded in time and cost, and it is the go/no-go for a pilot.

**After both lanes:** B-093 (P2, threat-model hardening), B-081..B-086 (live tier, still proposed), B-067, B-066, B-069, B-072, B-076, B-077, B-078.

### Proposed 2026-12-05 — *B-087, B-080, B-088 and B-079 are now ordered in the two-lane table above; B-081..B-086 still pending engineer review*

Suggested order for B-079..B-088 (details in the "Proposed 2026-12-05" section at the end and in `docs/PLAN-2026-12-05-ontology-chains-crypto-live-tier.md`). All start after the approved list above (B-059, B-060, B-062, B-064, B-065 stay ahead) and after B-061 lands; none blocks the pilot. Every item is *ADR first* (ADR-037..040, Draft).

| Order | Item | Title | Priority | ADR first | Depends on |
|---|---|---|---|---|---|
| 1 | B-087 — *approved 2026-12-05* | FMEA ontology as code + triple/Turtle export of the registry | P1 | ADR-040 Accepted 2026-12-05 | B-061, B-058 |
| 2 | B-080 | Crypto inventory and PQC readiness scan phase | P1 | **yes** (ADR-038) | B-087 |
| 3 | B-088 | Identity and catalog layer: gated URIs + customer asset inventory import | P1 | **yes** (ADR-040) | B-087, B-061 |
| 4 | B-079 | Exploit-chain composition across findings (linker) + real-repo eval fixtures | P1 | **yes** (ADR-037) | B-087, B-046 |
| 5 | B-081 | Live tier foundation: telemetry ingest + OCSF + ontology mapping | P2 | **yes** (ADR-039) | B-087 |
| 6 | B-082 | Detection packs emitted per scan | P2 | ADR-037 | B-079, B-081 |
| 7 | B-083 | Correlation engine via gated URIs | P2 | ADR-039 | B-081, B-082, B-087, B-088 |
| 8 | B-085 | Response: playbooks, tickets, containment with approval gates | P2 | ADR-039 | B-083 |
| 9 | B-086 | Feedback loop: incidents and human reasoning to evals | P2 | ADR-039 | B-083, B-085, B-068 |
| 10 | B-084 | Predictor: baselines + intel-driven occurrence recalibration | P3 | ADR-039 | B-083 |

B-080 moved to second (engineer, 2026-12-05): it depends only on B-087, and PQC/CBOM questions already come up in procurement. The engineer sets the final order.

**Parallel streams (engineer-requested 2026-12-05):**

| When | Can run in parallel |
|---|---|
| Now, before B-087 | B-046 (needed by B-079) and B-068 (needed by B-086), alongside the approved P0/P1 work |
| After B-061 | B-087 alone: every other item here depends on it |
| After B-087 | Four independent streams: B-080, B-088, B-079 (once B-046 is done), B-081 |
| After B-079 + B-081 | B-082 |
| After B-082 + B-088 | B-083 |
| After B-083 | B-085 and B-084 together; then B-086 (also needs B-068) |

After B-087 the work fits two or three people: crypto (B-080), identity then live tier (B-088, B-081 onward), and chains (B-079). Parallelism inside one scan (the new linker and `crypto_scanner` stages) comes from B-074, not from this table.

### Paused — resume after the P1 list (moved to P2)

B-036 phase 3 (land the open branch, then pause the two remaining criteria) · B-033 phase 3 (lockfile inventory partly replaced by SARIF import of dependency scanners) · B-027 phase 1 · B-028 phases B0, A-D · B-035 · B-029 · B-030 · B-032 · B-008 · B-009 · B-019 · B-020. B-050 (control mapping) is new at P2. Prevention (B-029, B-030) is the long-term differentiator and is the first thing to resume.

---

## Now — go-to-market foundation (P0)

### B-044 · Repository Hygiene and an Honest README `[x]` DONE 2026-11-21 — P0

**Why:** `memory/fmea.db` and `memory/workspaces/**` (scan output for third-party repositories) are committed; the README describes an older product (API "planned", OpenAI only, Python only, 34 tests, ADRs 001-008, mock data) and claims GDPR / PCI-DSS / SOC 2 / ISO 27001 alignment that no code implements. A prospect or investor reading it sees a prototype and an unbacked claim.

**Scope:** untrack runtime data (`memory/fmea.db`, `memory/*.json`, `memory/workspaces/`, `memory/core/`) and add them to `.gitignore`, keeping a way to create an empty database on first run; rewrite README to match the product today (stack, providers, languages, how to run API + frontend, test count, ADR index link, known limits); remove the compliance alignment claims until B-050 exists; delete or merge the duplicate `SKILSS.md`.

**Acceptance criteria:**
- [x] `git ls-files memory/` lists only Python sources (`tests/test_repo_hygiene.py::test_only_python_sources_tracked_under_memory`; ignore rules also tested)
- [x] A fresh clone starts the API and creates an empty database with no committed data (`test_fresh_checkout_starts_api_and_creates_empty_database` copies only tracked files to a temp dir, calls `GET /api/portfolios`, expects `[]` and a new `fmea.db`)
- [x] README states only capabilities that exist; every command in it runs (checked by hand 2026-11-21: `uvicorn api.main:app --port 8000` served `/docs` and `/api/portfolios`; `npm run build` built; `pytest tests/` 439 passed). `npm install` / `npm run dev` not re-run on a fresh clone; the dev proxy config was read, not exercised. Tests also check that README links resolve and every registered provider is named
- [x] No compliance alignment claim remains in README or landing page (`test_no_compliance_alignment_claims_in_readme_or_landing`, case-insensitive regex over README and `landing/*.html`)
- [x] Full test suite green (439 passed)

**Follow-up 2026-11-21 (hygiene, discovery report E2):** `get_latest_scan` ordered by timestamp alone, and so did the scan history and the eval history queries, so rows saved within the clock's resolution could come back in the wrong order and `tests/test_db.py::test_latest_scan_returns_most_recent` and `test_multiple_evals_ordered` failed in about one run in ten; they now break ties by id. **Done:** `memory/fmea.db`, `memory/*.json`, `memory/workspaces/`, `memory/core/` untracked and in `.gitignore` (files stay on disk; the database is created on first connection by `memory/db.py`); README rewritten (adds a "Known limits" section, 439-test count, ADR index link); `SKILSS.md` deleted (an older strict subset of `CLAUDE.md`). **Not done, needs the engineer:** the files remain in git history (third-party scan output); purging needs a history rewrite. Branches cut before this change (for example `feature/b036-code-index-phase2`) still track `memory/fmea.db`, so merging them gives a modify/delete conflict: resolve by deleting the file. `frontend/src/data.js` still holds mock constants with a "GDPR breach exposure" sample string (UI placeholder, B-048 phase 0).

---

### B-042 · Deployment Model and Container Packaging `[~]` IMPLEMENTED 2026-11-21, 1 criterion unverified — P0 — *ADR-026 accepted 2026-11-21*

**Why:** There is no way to install the product for a customer: no container, no licence, SQLite, scans serialised by global call counters, customer code and keys stored unencrypted. The deployment model decides how much of A5 and A7 in the discovery report the product must solve itself.

**Proposed decision for the ADR (engineer to accept or change):** single-tenant, self-hosted container image (API + built frontend) run in the customer's environment with the customer's own model key; hosted SaaS later. Benefits: customer code leaves their environment only for the provider they chose; fits the existing bring-your-own-key design; acceptable to regulated buyers. Trade-offs: upgrades and support across customer installs; no usage data unless reported; SQLite limits concurrency (Postgres option to be decided in the ADR).

**Scope:** ADR-026; `Dockerfile` and compose file; configuration by environment variables; database location on a mounted volume; provider keys encrypted at rest (key from the environment); scan source retention setting with delete; per-scan state instead of global call counters so two scans can run at once; health and version endpoint; licence file chosen by the engineer.

**Acceptance criteria:**
- [x] ADR-026 accepted by the engineer before any other scope starts (2026-11-21, with SQLite for v1, `cryptography`, 30-day retention)
- [ ] `docker compose up` on a clean machine serves the app and runs a scan on a benchmark repository (recorded). **Unverified:** Docker Desktop failed to start on the dev machine (stale `dockerInference` socket error), so the image was never built; no valid provider key was available for a scan. Checked instead: the API run from a temp data dir with `FMEA_DATA_DIR`, `FMEA_STATIC_DIR` and `FMEA_SECRET_KEY` served the built UI, `/api/health`, SPA routes and a 404 for unknown API routes, and created its database and settings in the data dir; `test_container_files_follow_the_adr` checks the Dockerfile and compose file
- [x] Provider keys are not readable in plain text on disk (test: `test_key_is_not_readable_on_disk_but_round_trips`; needs `FMEA_SECRET_KEY`, health reports `key_storage`)
- [x] Stored scan sources are deleted after the configured retention, and on request per project (tests: purge, `DELETE /api/workspace/{id}/sources`, zero retention)
- [x] Two scans run concurrently with correct, separate call counts and costs (tests: thread-local usage in `core/llm.py`; costs derive from those counts)
- [x] `/api/health` reports version and database status (test; 503 when the database fails)

**Done 2026-11-21 (design: ADR-026; plan and report in `docs/harness/B-042/`):** `FMEA_DATA_DIR` moves every runtime file to one volume (`core/paths.py`); provider keys encrypted with `FMEA_SECRET_KEY` via Fernet (`core/secrets.py`, plain text without it, `/api/health` reports `key_storage` and `undecryptable_keys`); per-scan usage counters in a `ContextVar` (`core/llm.py`); source retention (`core/retention.py`: default 30 days, startup and 6-hourly purge, purge after each scan, `0` stores nothing) and `DELETE /api/workspace/{id}/sources`; `/api/health`; `FMEA_STATIC_DIR` serves the built frontend; `Dockerfile`, `docker-compose.yml` (localhost only, requires `FMEA_SECRET_KEY`), `.dockerignore`. **Open:** the container build and `docker compose up` run, plus a benchmark scan (above); the licence file (engineer's choice); a copy of each finished scan stays in the API's in-memory `scan_store` until restart, so retention `0` does not cover process memory; whether `analysis_cache.json` or per-workspace output hold code was not checked; the delete endpoint is unauthenticated like every route until B-015; the results chat with no stored source was not exercised (it receives an empty file list); rotating `FMEA_SECRET_KEY` has no re-encryption path (keys must be re-entered; health shows `undecryptable_keys`). `cryptography` is unpinned (`>=42`).

---

### B-015 · Sign-in, Roles and Server-Side Results `[x]` DONE 2026-11-21 (see open points) — P0 (moved from P3 on 2026-11-21) — *ADR-027 accepted 2026-11-21, amended*

**Why:** Every endpoint is open, including those that set provider keys and delete scenarios; personas are a dropdown; scan results live in browser localStorage, so a teammate or a second browser sees "No scan data" for a project that has scans. No team can share or trust results without this.

**Scope:** ADR-027 (OIDC single sign-on plus a local admin account for first setup; roles mapped from today's personas: admin, security engineer, risk manager, developer, viewer); every API route requires a session and checks the role (score changes: security engineer; settings and keys: admin); scan results and history read from the server (`scan_snapshots`), localStorage only as a cache; audit trail records the real user instead of a persona; persona switcher removed outside demo mode; workspace membership.

**Acceptance criteria:**
- [x] ADR-027 accepted by the engineer before implementation (2026-11-21; amendments listed at the end of the ADR)
- [x] Every API route except health and sign-in returns 401 without a session (`tests/test_auth.py`: every route has a policy entry, every non-public route returns 401 anonymously, no route exists outside the policy; the API docs pages are off by default)
- [x] Role rules enforced on the server: a developer cannot apply a score change or set a key (tests, including a matrix of every route against every role)
- [x] A scan run in one browser appears in a second browser for another user of the same workspace (browser check 2026-11-21 on a copy of the real database: with the browser cache cleared the project showed the stored scan, 1 Critical, RPN 270, from the server; a second user, a viewer, read it over the API. The scan was inserted into the temp database because the real database holds none and the provider key is expired; no live scan was run)
- [x] Adjustments and chat proposals record the signed-in user (tests: `adjusted_by`, `decided_by`; key, model and user changes and sign-ins are in `audit_events`)
- [x] Existing data loads after migration: projects, scans, adjustments (test on a hand-built old-schema database; plus a manual run on a copy of the real `fmea.db`: the API started, health ok, portfolios and projects loaded after sign-in. The real database has no stored scans, so scan migration was exercised only on the inserted demo scan)

**Done 2026-11-21 (plan and report in `docs/harness/B-015/`):** local accounts with scrypt hashes, server-side sessions (`core/auth.py`, `api/routers/auth.py`); one policy table and an app-wide check for session, CSRF header and role (`api/policy.py`); five roles; first-run setup in the UI or by environment; admin user API; OpenID Connect sign-in with PKCE, signed-token checks and group-to-role mapping (`core/oidc.py`); login page, role-based view, persona switcher only in demo mode, browser cache cleared on sign-out or session loss; the latest scan of a project comes from the server (`GET /api/projects/{id}/latest-scan`). **Open:** user-management screen (API only); per-project membership (organisation-wide today); default workspace owner; an audit-trail screen; SSO tested only against a stand-in provider (no real identity provider, and group claims that sit only in the userinfo response are not read); older scan history is still per browser; the first-run setup is open to whoever reaches a new install unless `FMEA_SETUP_TOKEN` is set; two projects with the same names in different portfolios would share a workspace (pre-existing); the sign-in is new and has had one independent review.

---

### B-043 · Private Repository Access `[x]` DONE 2026-11-21 (1 criterion proven only against a fake GitHub) — P0 — *ADR-027 point 9, amended*

**Why:** Only public GitHub repositories can be scanned (`core/github_fetcher.py`); customers' code is private.

**Scope:** GitHub App installation (preferred) or fine-grained token per workspace, stored encrypted (B-042); fetcher uses it for tree and file requests; clear errors for missing access and rate limits; GitLab next, Bitbucket and Azure DevOps later (separate items when asked for); token never sent to a model or shown after save.

**Acceptance criteria:**
- [x] A private GitHub repository is scanned end to end with a stored credential (`tests/test_repo_access.py::test_private_repository_is_scanned_end_to_end_with_the_credential` against a fake GitHub that only answers to the bearer token. **Not run against real GitHub:** no private repository or token was available. Credentials are per GitHub owner, see the ADR amendment)
- [x] Missing or revoked access shows a plain message naming the repository and the fix (tests for not found, rejected, no access, rate limit, malformed token; browser check against real GitHub: a nonexistent repository gave "Repository … was not found. If it is private, add an access token for '…' in Settings" with an Open Settings button; a fake token was rejected by GitHub on save)
- [x] The credential never appears in prompts, logs, telemetry or API responses (test capturing all four plus stored scans, on the success path and on revoked, rate-limited, no-access and malformed-token paths, and in the delete response)
- [x] Public repositories still scan without a credential (regression tests: no Authorization header is sent for an owner without a token, and the raw-file host never receives one)

**Done 2026-11-21 (plan and report in `docs/harness/B-043/`):** `core/repo_credentials.py` (per-owner tokens, encrypted with `FMEA_SECRET_KEY`, masked hints only); `core/github_fetcher.py` (bearer token to `api.github.com` only, contents API for file bodies when a token exists, `RepoAccessError` with plain messages, redirect and URL hardening); `GET/PUT/DELETE /api/settings/repo-credentials` (administrators, validated with GitHub on save, audited); `scan_with_stored_token` audit events; Settings section "Private repositories". **Open:** a run against a real private repository; no allowed-repository list (anyone with the scan role can scan any repository the token reaches, recorded in the ADR); GitLab, Bitbucket and Azure DevOps (separate items); GitHub App installation (planned for B-012); 403 messages cannot tell a missing permission from a file over 1 MB; for owners that have a token, public repository files also come through the contents API (1 MB per file limit).

---

### B-048 · UX Blockers and Findings-First Interface `[~]` PHASE 0 DONE 2026-11-21; PHASE 1 SLICE A (findings view) DONE 2026-11-22 — phase 0 P0, phase 1 P1

**Why:** From the UI/UX review (discovery report U1-U16). Phase 0 fixes what stops a first-time user; phase 1 restructures the app around triage and is built together with B-015 because both touch every page.

**Phase 0 scope (P0, can start now):** any persona can open a project (roles restrict actions, not navigation) (U1); scan failures shown as plain messages in view with a next step, e.g. "Your Mistral key has expired" with a button to Settings (U13); provider key validated on save and before a scan, status shown in Settings and beside the scan button (U14); remove hard-coded "Acme Financial Services", `demo@fmea.io`, the "coming soon" bell and the "Within 7 days" promise (U8); no empty scope title (U9); destructive "Clear local data" behind confirmation (U10); new-project form not clipped (U16).

**Phase 1 scope (P1):** navigation Overview · Findings · Coverage · Reports · Settings; one finding detail view with evidence, score, fix and history; cost and system health moved to an admin page; plain-language impact and CWE beside RPN; one icon set replacing emoji; accessibility pass (semantic buttons, labels, 4.5:1 contrast); first-run flow that starts from a repository URL with a cost and time estimate; catastrophic watchlist and `priority_reason` display (absorbs B-034 phase 3); scan history and "what changed" (absorbs B-004, needs B-031).

**Acceptance criteria — phase 0:**
- [x] With the Developer persona, clicking a project selects it and the scan page shows that project (browser check 2026-11-21: Test File Selection opened, header "PROJECT / Test File Selection")
- [x] An expired or invalid key produces a plain message and a Settings action; no raw provider error text is shown (`tests/test_ux_blockers.py`: fake 401 over the scan stream, plus rate limit, missing key, unknown error; browser check with the real expired Mistral key: banner "Your Mistral AI API key was rejected…" and an Open Settings button that opens the panel; raw text appears only in the server log)
- [x] Saving an invalid key is rejected with a message; Settings shows key status per provider (tests; browser check: a fake key was rejected with "Mistral AI rejected this key", the stored key showed "Key rejected" after Check)
- [x] `grep` finds no "Acme", `demo@fmea.io` or "coming soon" in `frontend/src` (`test_no_placeholders_in_frontend_source`; also "Within 7 days")
- [x] "Clear local data" requires confirmation (already true: `confirm()` in `Header.jsx`; unchanged, moving it to its own section left for phase 1)
- [x] Frontend builds; existing tests green (469 passed)

**Phase 0 done:** U1 project selection for every persona (`HierarchyTree.jsx`); U8 placeholders (`data.js`, `Sidebar.jsx`, `KpiRow.jsx`, bell removed from `Header.jsx`); U9 never an empty title (`helpers.js`, and a "component" scope without a component now shows the selected project, `App.jsx`); U13 plain scan errors (`core/llm_errors.py`, scan, GitHub scan and remediation streams, `ScanPage.jsx`); U14 key validation on save, `POST /api/settings/providers/{id}/verify`, `status` on `GET /api/settings/providers`, status in Settings and above the scan controls (`core/providers.py`, `api/routers/settings.py`, `KeyStatus.jsx`, `Header.jsx`); U16 new-project form scrolled into view (`HierarchyTree.jsx`, browser check at 800x600). **Decisions to confirm:** only a 401 rejects a key on save; a network failure or a key that cannot list models (restricted keys) is saved as "unverified". There is no check before each scan: the status line and the fail-fast message cover it. **Not done / not checked:** the Developer persona's role-play switch itself (B-015); personas other than Developer were not clicked through in the browser; no JS test framework exists, so frontend behaviour rests on the browser check and the grep test. A finding for you: scan output for the shown repository was not produced (the key is expired), so result pages remain unreviewed.

**Phase 1 slice A done 2026-11-22 (ADR-031; plan and report in `docs/harness/B-048/`):** the frontend now has an automated test suite (Vitest, Testing Library, jsdom: `npm test`, `make test-ui`, 17 tests); new Findings step with a severity 9+ watchlist (with the reason for each band), a filterable list (priority, root cause, source), and one detail view with plain-language impact and score, why the priority, evidence and attack chain, why the score, validator view, root cause chain, CWE, source, fix actions with verification, state history and decide buttons for those allowed. **Not in slice A (still open in phase 1):** navigation Overview / Findings / Coverage / Reports / Settings, cost and health to an admin page, one icon set instead of emoji, the accessibility pass with an automated axe check (the new page uses labelled controls, regions and buttons, tested by role and name only), the first-run flow from a repository URL, scan history and "what changed" (slice B), the watchlist on the Dashboard.

**Follow-up 2026-11-22 (engineer-requested while preparing a demo; two small items under the phase 0 error and key work):** (1) a provider refusal for billing (HTTP 402, for example Mistral's "API budget exhausted") now shows "the account's spending limit or balance is used up" with the Settings button, instead of the generic "scan failed"; (2) Settings has a **Replace** button (with **Cancel**) for a key that is already set, so a key can be swapped without removing it first. Acceptance: a 402 gives code `billing_limit`, action `open_settings` and no raw provider text (`tests/test_ux_blockers.py`); Replace opens the key box for a valid key, saves through the existing key endpoint, closes after saving, and Cancel changes nothing (`frontend/src/__tests__/Header.test.jsx`). Tests: 914 Python, 31 JS.
**Settings layout, same day (engineer: Replace was hard to find, panel cluttered):** the panel now reads top to bottom as AI Model, the key row (status, Check, Replace, Remove) directly under the model choice, Reasoning, then a collapsed **Advanced** section (own endpoint, private repository tokens, Clear Local Data). The separate "Model key" block (its status moved into the key row) and the static "Risk Registry: Active" label are gone; the panel is about 340 px tall instead of 870. Test: `frontend/src/__tests__/Header.test.jsx` (order and Advanced), 32 JS tests.

**Acceptance criteria — phase 1:**
- [x] A finding is fully reviewable (evidence, score with reason, fix, history) from one view (slice A: `FindingsPage`, tested in jsdom with Testing Library; **not yet looked at in a real browser**)
- [ ] Every interactive element is reachable and labelled for keyboard and screen-reader use (automated accessibility check with zero serious violations)
- [x] The watchlist lists every severity 9+ finding, including locked ones; old stored scans show current bands without migration (from B-034) (slice A: watchlist unit and component tests; `core/priority.refresh_bands` applied when a project's stored scan is opened; the watchlist is shown on the new Findings page, not yet on the Dashboard)
- [ ] A new user scans a repository from the first screen in one step (browser check)

---

### B-051 · Company Landing Page `[~]` IN PROGRESS — P0 (go-to-market)

**Why:** A page for design-partner outreach whose goal is clicks on "Book an assessment" and "How it works". Draft built 2026-11-17 and redesigned 2026-11-21 at `landing/index.html`.

**Acceptance criteria:**
- [x] Every call to action carries a `data-cta` label; the hero and how-it-works sections lead to the booking form
- [x] No horizontal scroll at 375 px; animations respect reduced-motion settings; no console errors (checked in the browser pane)
- [ ] Company name chosen and checked for trade mark and domain; "Faultmap" placeholder replaced
- [ ] Booking form sends to a real address or scheduling tool (placeholder `hello@example.com` today)
- [ ] `window.trackCta` wired to the chosen analytics tool; clicks per CTA visible
- [ ] Every claim matches the product (re-checked after B-044); "limited places" and "results in days" kept only if true
- [ ] Desktop two-column layout checked above 980 px

---

## Next — evaluation credibility and workflow (P1, new items)

### B-045 · SARIF Import and Export; CWE on Every Finding `[~]` IMPLEMENTED 2026-11-22, fixtures hand-made — P1 — *ADR-028 accepted 2026-11-22*

**Why:** Buyers already run scanners and will not trust a new detector on day one. Importing their findings and scoring, deduplicating and registering them alongside ours makes the product "the risk layer above your scanners" and adds dependency (SCA) results without building SCA. Security teams and auditors also need standard identifiers.

**Scope:** ADR-028 (imported findings as a source in the finding identity model of B-031; how imported findings are scored and verified); `POST /api/import/sarif`; CWE (and OWASP category where clear) on every finding, ours and imported; SARIF export per scan; source shown on each finding.

**Done 2026-11-22 (plan and report in `docs/harness/B-045/`):** `core/cwe.py`, `core/sarif.py` (parse, merge, export), `source` and `cwe` on every finding, the CWE from the root-cause analyst, `imported_findings` table, `POST /api/import/sarif?workspace_id=N`, `GET /api/projects/{id}/sarif`, pending imports joined to the next scan (and bypassing the scan cache), Import and Export buttons, CWE and source badges. **Not done:** CWE names (ids only); real tool exports as fixtures; imported findings are not independently verified (needs B-028 phase B); not checked in a browser; scoring at import time.

**Acceptance criteria:**
- [x] ADR-028 accepted before implementation (2026-11-22)
- [x] SARIF files from Semgrep, CodeQL and one dependency scanner (Trivy) import without error (fixtures, tests). **Limit:** the fixtures are written by hand from the tools' documented shapes; the tools were not run, so real exports of other versions may differ
- [x] An imported finding at the same location and class as one of ours is merged, not duplicated (tests: same code quote; same file, within three lines and the same known CWE, after the root-cause stage)
- [x] Imported findings receive S/O/D, priority and the catastrophic floor like our own (test: the pipeline test shows the actuary scoring imported findings together with ours; the floor is applied inside that shared stage, not separately tested for imports). They are scored by the next scan, not at import
- [x] Every finding has a CWE or an explicit "unmapped" (test: model default, normaliser, SARIF extraction, analyst CWE applied to our findings)
- [x] Exported SARIF validates against the SARIF 2.1.0 schema (test against the official schema, vendored in `tests/fixtures/sarif/`)

---

### B-046 · Public Benchmark on Real Code and Head-to-Head `[ ]` APPROVED — P1

**Why:** The internal benchmark (6 small seeded repositories, 17 items written in-house) will not convince a buyer, and the false-positive rate is unknown — the first question an AppSec lead asks. Absorbs the open B-026 criterion "targets for B-028 written after the baseline".

**Scope:** at least three open-source projects at commits with published vulnerabilities (CVE or advisory), labelled from the advisories; same code scanned by this product, Semgrep and CodeQL; a triaged sample of our extra findings to estimate the false-positive rate; method, results and misses written up for publication; targets for B-028 set from the results.

**Acceptance criteria:**
- [ ] Three or more real projects labelled from public advisories, labels signed off by the engineer
- [ ] Recall on advisories reported for this product, Semgrep and CodeQL on identical code
- [ ] False-positive rate estimated from a triaged sample of at least 50 findings, with the triage recorded
- [ ] Write-up with method and misses ready for publication (engineer approves before it is published)
- [ ] B-028 targets recorded in B-026 and approved

---

### B-052 · Model Selection from Published Cyber Benchmarks and Our Own Evals `[ ]` APPROVED — P1 — *ADR-032 accepted 2026-11-22* (engineer-approved 2026-11-22; before B-028 phase B)

**Why:** Internal experiments on real open-source projects (B-046, write-up not yet approved for publication) showed that the model changes the result a great deal: with the same files and the same question, two models of one vendor differed widely in how many known flaws they found and in how many of their claims were wrong. Model choice is a product decision, today made by feel. Published cyber benchmarks can shortlist, but they measure other tasks (exploit CTFs, security knowledge, insecure-code generation) on public data, are self-reported and may be contaminated; they cannot say which model finds the missing authorisation check in a real repository. Design record: [ADR-032](decisions/ADR-032-model-selection-and-evals.md) (draft).

**Scope:**
- A shortlist of candidate models from published cyber benchmarks (CyberSecEval, Cybench, CyberGym and similar; versions, dates, harness and whether results are vendor-reported or independent recorded for each) plus availability, price, refusal and guardrail behaviour, data handling and latency.
- Our own eval as the gate: the direct-question probe (`benchmarks/probe.py`) for cheap screening, then the real pipeline on the real-code set (B-046), with the seeded set as regression. The set grows from 11 labels in 3 projects towards about 100 labels in about 20 projects, labelled largely automatically from advisory fix-commit diffs with a human sign-off sample, a held-out split that prompts are never tuned on, and a patched-version negative control (scan the fixed release; a finding that persists at the fixed code is a false positive).
- A per-model profile stored as data in the registry: probe recall, share of claims wrong, block rate, JSON failure rate, cost and time per scan, date measured, model version.
- The settings page shows the profile, recommends a model, and says plainly when a model has no profile.
- A re-measurement trigger when a provider's `-latest` alias or a model version changes.

**Acceptance criteria:**
- [x] ADR accepted (ADR-032, accepted 2026-11-22): how models are shortlisted and gated, how the default model is chosen, and the eval method (including the held-out split and negative controls). Numeric limits and publication still to be set by the engineer
- [ ] Shortlist document with at least 8 candidate models, each published-benchmark claim cited with source and date and labelled vendor-reported or independent
- [ ] At least 4 models measured with the probe and at least 2 through the pipeline on the real-code set, with cost, time, block rate and claim-quality recorded (needs keys for the providers and a spend decision)
- [ ] Per-model profile fields in the model registry, filled for the measured models, with a test that a model without a profile is flagged in the settings API
- [ ] The settings page shows the profile and a recommendation
- [ ] The real-code label set extended (target about 100 labels in about 20 projects, labels signed off in a sampled review) and a patched-version negative control run for at least 5 projects
- [ ] The default model recorded with its measured numbers and approved by the engineer

**Notes:** Needs provider keys the engineer enters (OpenAI, Anthropic, Azure, local) and a budget; the probe costs about $0.2 to $0.5 per model for three projects. Interacts with B-040 (guardrail blocks) and B-047 (providers).

---

### B-047 · More Model Providers `[~]` PHASE 1 IMPLEMENTED 2026-11-22 (Anthropic, Azure OpenAI, local endpoint; live checks and Bedrock open) — P1

**Why:** Enterprises commonly require Azure OpenAI, AWS Bedrock, Anthropic or a self-hosted model; today only OpenAI and Mistral are registered (ADR-011).

**Decision:** [ADR-030](decisions/ADR-030-more-model-providers.md) (accepted 2026-11-22: OpenAI-protocol providers first, Bedrock later).

**Scope:** registry entries and request adapters for Azure OpenAI (deployment names, API version), AWS Bedrock, Anthropic, and any OpenAI-compatible local endpoint (base URL configurable); prices and reasoning capabilities taken from provider documentation at implementation time; embeddings per provider.

**Done 2026-11-22 (plan and report in `docs/harness/B-047/`):** registry entries for Anthropic (fixed models, no built-in price), Azure OpenAI and a local endpoint (user-set URL and model names); endpoint and custom-model settings with validation and the `settings` role; `omit_temperature` for Anthropic; unknown prices estimated conservatively and flagged; scenario matching without embeddings; a settings-panel block "Your own endpoint". **Not done:** AWS Bedrock (native adapter, later phase); the Azure token parameter and stream usage are unverified against a live resource; provider-block shapes for the new providers are not classified (B-040); not checked in a browser; the Anthropic layer is documented by Anthropic as not production-ready.

**Acceptance criteria:**
- [x] Each new provider passes the existing provider tests with a fake client (request shape, keys, token parameter) (`tests/test_more_providers.py`: Anthropic, Azure, local; **Bedrock is not built**, so this holds for three of the four providers)
- [ ] A local OpenAI-compatible endpoint runs a full scan (recorded). **Open:** configuration and request shape are tested with a fake client; no local model server was run
- [ ] At least one new hosted provider verified live on the benchmark, block rate recorded (B-040). **Open:** needs a key for Anthropic or Azure and a spend decision
- [x] Adding a provider still needs only registry entries plus an adapter where the protocol differs (test: `tests/test_providers.py` AC5 still passes; the three new providers are registry entries, with per-provider flags for endpoint, optional key, token parameter and temperature)

---

**Update 2026-11-22 (engineer-requested for the demo):** OpenAI `gpt-6.2-astra` (Power) and `gpt-6.2-sol` (Standard) are built-in models, ids as given by the engineer. No price was given, so none is built in: the live price refresh fills it when the model is listed, and until then the interface shows "no listed price" and costs are estimated. Reasoning levels are not set for them (not known). The older GPT-6 Astra and GPT-5.6 Sol entries stay. Test: `tests/test_more_providers.py::test_gpt_6_2_astra_and_sol_are_built_in_openai_models_without_a_made_up_price`; 915 tests pass.
**Found live the same day:** the first scan with `gpt-6.2-sol` failed with HTTP 400, "'temperature' does not support 0.2 with this model". A model that refuses a temperature is now retried once without one and remembered for the run (`core/llm.py::_create`); other bad requests are not retried. Tests in `tests/test_more_providers.py` (917 pass). Live: a deep scan of the seeded chain-api repository with `gpt-6.2-sol` completed and reported the chain (one path, status uncertain, three steps).

### B-049 · Fixes as Pull Requests `[ ]` APPROVED — P1

**Why:** Generated fixes are applied only in memory; engineers need them where they work.

**Scope:** from a finding, open a branch and pull request containing the corrective diff and the proposed test, with the finding, evidence and expected score change in the description; never pushes to the default branch; link the pull request to the finding and update its lifecycle when merged (B-031).

**Acceptance criteria:**
- [ ] A fix opens a pull request on a test repository with diff, test and description (recorded)
- [ ] No write to the default branch is possible (test)
- [ ] Merging the pull request and rescanning marks the finding `fixed` (test with B-031)
- [ ] Requires the security engineer or developer role (B-015)

---

### B-012 · Pull-Request Check `[~]` IMPLEMENTED 2026-11-21, real-repository run open — P1, order 8 (moved from P3 on 2026-11-21) — *design: ADR-029 (Accepted 2026-11-21, CI-invoked instead of a GitHub App)*

**Why:** Risk is only seen when someone opens the app. Teams need it on the pull request, before merge.

**Scope:** GitHub check run (via the B-043 GitHub App) on pull requests: comment listing new and regressed findings with evidence links; fail on new or regressed severity 9+ findings (B-034) and, once B-028 phases exist, on unresolved catastrophic cells; Quick depth by default with a USD budget per check; configurable per workspace.

**Acceptance criteria:**
- [x] A pull request that introduces a catastrophic finding fails the check with a comment naming file and line (recorded on a test repository). **Recorded 2026-11-22** on the private repository `prashantnehe23/fmea-pr-check-test` with `mistral-medium-latest`: PR #1 (a reporting export with string-built SQL and an unescaped shell command) failed, naming the command injection at `app.py:45` (severity 10), the arbitrary file write and the unauthenticated export, each linked to its line at the commit; $0.34 of the $1.00 budget, about 3.5 minutes. The same run also reported two old issues as new and **missed the new SQL injection** (matched to the baseline's existing SQL-injection finding)
- [x] A pull request with no new or regressed findings passes and comments nothing, or one summary line (test: empty comment text and the summary "No new or regressed findings.")
- [x] Unchanged findings are not reported again (uses B-031 identity; tests: renamed, moved, and old rows without a stored identity matched through the baseline snapshot)
- [x] The check never exceeds its USD budget; reaching it passes with a "budget reached" notice rather than failing silently (tests: the call that crosses the limit stops the work, no further call starts, so the limit is exceeded by at most that one call; a stop inside the validator still ends the check with the notice; agents that fall back on errors cannot swallow it; a request can only lower the project's budget. Embedding calls are not priced but are refused once the limit is reached)

**Done 2026-11-21 (plan and report in `docs/harness/B-012/`):** `POST /api/pr-check` and the verdict logic (`core/pr_check.py`); `run_fmea(persist=False)` so a branch scan changes nothing on record; API tokens for CI, optionally limited to one repository (`core/auth.py`, `api/routers/ci.py`); per-project settings (enabled, failure severity, budget) via `GET/PUT /api/projects/{id}/pr-check`; spend limit (`core/budget.py`); changed files scanned first; sanitised comment; GitHub Actions template `docs/ci/fmea-pr-check.yml`. **Live run 2026-11-22 found a design flaw, fixed here:** the docstring-only PR #2 also failed (a severity-9 "missing rate limiting" the model reported outside the changed code), because the model re-reads the whole head and names things differently from the baseline. The check now reports a finding only when it sits on a line the pull request changed (or within 3 lines of one; whole-file changes and missing diff information report everything); others are counted in the summary, not posted (`core/github_fetcher.fetch_pr_changes`, `core/pr_check._in_diff`, 5 tests). **Not yet re-run live** with this fix. **Open:** re-run the live check with the diff filter; screens for tokens and per-project settings (API only); the check in a GitHub App form (webhooks) if a customer can expose the install; failing on unresolved catastrophic coverage cells (needs B-028 later phases); telemetry rows of checks still land in the project's cost view; the failure verdict depends on model-assigned severity and a determined author could steer it (ADR-029); fork pull requests fail; a pull request can edit the workflow unless a required workflow or ruleset enforces it; matching of renamed old findings is heuristic and can wrongly block at severity 9 or more.

---

### B-016 · Ticketing and Alerts `[ ]` APPROVED — P1, order 16 (moved from P3 and widened on 2026-11-21)

**Why:** Findings need to land where work is tracked, and owners need to hear about new catastrophic risk without opening the app.

**Scope:** create a Jira or Linear issue from a finding, with status synced back to the finding lifecycle (B-031); Slack / Teams webhook on new or regressed severity 9+ findings; configurable per workspace.

**Acceptance criteria:**
- [ ] Creating an issue from a finding links them both ways; closing the issue moves the finding to "fix pending verification" (test with a fake tracker)
- [ ] A new severity 9+ finding sends one alert; a rescan with no change sends none (test)
- [ ] Tracker and webhook credentials are stored encrypted and never returned by the API (test)

---

### B-053 · Remediate Button and Fix Review Panel `[~]` IMPLEMENTED 2026-11-23, live check on a real scan partly done — P1 (engineer-requested for the demo; approved 2026-11-22)

**Why:** corrective and preventive actions tell an engineer what to do; the next step is a proposed fix they can review.

**Scope:** a **Remediate** button on each corrective and preventive action (Mitigations and Findings pages). It asks the model for a fix for that action (diff, replacement code, test) and opens a side panel where a developer or security engineer **accepts**, **rejects** or **edits** it. Every decision goes to the audit trail with the person's name. Accepted code can be copied or downloaded as a patch. **Not in this item:** raising a pull request (B-049, needs a GitHub write token and an ADR; engineer chose to skip it for the first demo), applying the change to a repository, Python-only fix generation limits (the existing remediation agent writes Python).

**Found while checking it live (2026-11-23):** after a finding is renamed to its locked canonical name, its controls, fix plan and validation kept the old name, and the interface pairs them with the finding by name, so a rescanned finding could show no actions at all. The pipeline now renames all three with the finding (test in `tests/test_finding_lifecycle.py`; it failed before the fix). **Known limits (from the independent review):** any signed-in user who may scan can ask for a fix on any scan id the server holds (the scan store has no owner; the older scan routes share the gap; matters once several teams share one server); the audit trail proves a person called the decision route, not what code was shown or accepted, and the downloaded file is a readable proposal (diff, code, test), not a patch for `git apply`; scanned code can steer the model, so the panel says to review first; the fix is written for Python code; the server keeps scans in memory, so after a server restart a fix can only be proposed after rescanning; in the development server the panel asks twice (React strict mode), in a production build once; the slow part is the model (GPT-6.2 Sol answered in 15 to 150 seconds in checks).

**Superseded in part by B-056 (2026-11-23):** the first real use failed with "scan no longer available" after a server restart, because fixes were taken from the server's memory. B-056 (ADR-033) replaces where the code comes from, what the model is shown, and how the diff is made; the panel, the audit trail and the Remediate button stay.

**Acceptance criteria:**
- [x] `POST /api/remediate/finding` returns a diff, replacement code and test for one chosen action of one finding; a missing scan or finding is a 404 with a plain message; a provider refusal is a plain message, not a trace (tests)
- [x] The chosen action, not just the top one, steers the fix (test)
- [x] `POST /api/remediate/decision` records accepted, edited or rejected with the user and the finding in the audit trail; only roles that may scan can call either route (tests, policy table)
- [x] The button shows on both kinds of action; the panel shows the diff, lets the code be edited, and offers Accept, Reject and Edit; a rejected fix changes nothing (JS tests)
- [x] Accepted or edited code can be copied and downloaded (JS test)

---

### B-054 · Left Pane and Navigation Redesign `[~]` STEPS 1, 2 AND 3 IMPLEMENTED 2026-11-23 — P1 (engineer-requested 2026-11-22; proposal approved 2026-11-23)

**Why:** the engineer finds the left pane unintuitive: seven numbered steps, some dimmed, a role switcher and a project tree all stacked together.

**Stage 1 done 2026-11-23: the proposal is in `docs/design/left-pane-proposal.md`, waiting for the engineer's decision.** **Scope, stage 1 (approved 2026-11-22): research and proposal only.** Compare how comparable tools lay out navigation (Claude Code, GitHub security tab, Snyk, Linear, Semgrep and similar) and propose a design with trade-offs for the engineer to approve; no code until then. Builds on the open B-048 phase 1 items (navigation Overview / Findings / Coverage / Reports / Settings).

**Acceptance criteria (stage 1):**
- [x] A design note in `docs/` with the comparison, the proposed structure and its trade-offs, and screenshots or a sketch of the proposal
- [x] The engineer approves, changes or rejects it: approved 2026-11-23 (with the hierarchy direction), step 1 to be built before the demo

**Step 1 (built 2026-11-23, tests in `frontend/src/__tests__/Sidebar.test.jsx` and `Header.test.jsx`):** the left pane lists Overview, Scan, Findings, Fixes and Settings with no numbered process; Findings holds Findings, Scenarios and Scoring as tabs, Fixes holds Fix actions and Auto-remediation as tabs; Settings opens the existing panel; the header no longer says "Step N of 7". The role was already shown under the name at the top, so no second role label was added. No page, API or permission changed. **Open (after the demo):** counts on Findings and Fixes, the project switcher and breadcrumb, folding the scenario and scoring views into Findings, and the project / portfolio / component direction in the proposal.

**Steps 2 and 3, approved 2026-11-23 (to follow B-056):**

*Step 2, counts (no ADR) — **built 2026-11-23, tests in `frontend/src/__tests__/navCounts.test.jsx`; also checked in the browser on a real scan (Findings 1, Fixes 1)**:* a count beside Findings (findings in the selected scope) and beside Fixes (findings in that scope that have at least one corrective action in the Now band). Numbers come from the results the page already holds; no new store. Acceptance: the counts match the findings list for the selection; zero shows nothing (no "0" badge); a count never blocks navigation; tests for each role and for no selection.

*Step 3, project switcher, breadcrumb and component picker (**ADR-034 accepted 2026-11-23; built 2026-11-23, tests in `selection.test.js`, `ProjectSwitcher.test.jsx`, `Breadcrumb.test.jsx`; checked in the browser on a real scan: the switcher listed the portfolio and its projects, the component picker listed the two files the finding cites, choosing one kept the finding and showed the component in the page heading**):* replaces the tree and the View level buttons as described in the ADR and in the proposal's hierarchy section. Acceptance: one place to choose a project and component; scope follows the selection; roles start at their natural depth; saved selections still load; "New portfolio" and "New project" still work; the tree and View level buttons are removed only after the same behaviours pass in tests; the existing pages keep working with the computed scope.

*Independent review of step 3, fixed before merge (2026-11-23):* a component name left over from another project or from an old saved selection is now dropped unless a finding of that project cites it (it could leave a developer on an empty page); a project's components now come from that project's own stored scan, so a project switch never shows the previous project's files; switching role in demo mode no longer clears the saved selection (the role's limits already hide what it may not use); an executive is no longer offered "New project"; Escape returns focus to the switcher button; a role without an organisation view no longer sees an "All portfolios" crumb. **Known limits:** no arrow-key navigation inside the switcher list (the tree had none either); a failed create of a project or portfolio closes the form without saying why (the create call is not awaited, as before); a risk manager or executive with nothing selected now lands on the organisation overview instead of the scan page.

*Later in stage 2 (not scheduled):* portfolio page (table of projects), Component filter and grouping on Findings, projects created by scanning, folding Scenarios and Scoring into Findings, deep links (own ADR).

**Acceptance criteria (step 1):**
- [x] Four plain entries plus Settings, each opening the first page of its group; no numbering; the group stays highlighted on its other pages
- [x] Scenarios, Scoring and Auto-remediation stay reachable as tabs
- [x] No entry is dimmed; groups with a main step for the role are marked
- [x] Settings in the left pane opens the settings panel; the header shows no step count

---

### B-055 · Dimmed Steps Read as Disabled `[x]` DONE 2026-11-23 — P0 (demo; engineer-reported)

**Why:** Mitigations, Auto-Remediation and Dashboard look disabled for the signed-in role. They are only dimmed (steps outside the role's main ones), but the dimming and the dot read as "not available", and the engineer expected the steps to be enabled by role.

**Scope:** every step is clearly available and clickable for every signed-in role; the role's main steps are marked as such instead of the others being faded. Whether a role may act on a step is shown by the step's own controls and by the server (already enforced). **Not in this item:** changing what each role may do (`api/policy.py`) or adding an SRE role (none exists today; SRE is only a view in demo mode).

**Acceptance criteria:**
- [x] No step is dimmed or dotted for any role; the role's main steps carry a visible marker (JS test for every role)
- [x] Every step can be opened by every signed-in role (JS test)

---

### B-056 · Fix Proposals that Survive a Restart, Use the Cited Code and Give a Real Diff `[x]` DONE 2026-11-23 — P0 (demo) — *ADR-033 accepted 2026-11-23*

**Why:** the first real use of the Remediate button (B-053) failed with "This scan is no longer available on the server": fixes were looked up in server memory, which a restart empties, the model was shown 60 lines picked by keyword guess even when the finding cites exact files and lines, and the diff was written by the model and could not be trusted to apply. The engineer's requirement: if the page shows a fix action, Remediate must produce rewritten code.

**Scope (A, B, C as approved 2026-11-23):**
- **A. From the stored snapshot:** the request carries `workspace_id` and `db_scan_id`; the server loads the saved findings, fix plans and source files of that exact scan. No match is a plain 404; sources not stored (retention 0 or purged) is a plain 409 that says why and what to do. No re-fetch from the repository.
- **B. The cited code:** the model sees the files named by the exploit path or the evidence (up to 3 files, size-limited, with line numbers), with the chosen action leading; the keyword heuristic stays as a labelled fallback.
- **C. Server-built diff:** the model returns edits (`file`, line range, replacement) plus a test; the server validates them, applies them, builds a standard unified diff with `difflib`, and flags a changed Python file that does not parse. The panel shows each file's change with an editable replacement; the decision route rebuilds the diff from the person's final text and audits the files and a SHA-256 of the diff.
- Because the response is a list of edits, a proposal can span up to 3 files (the old "D"); the languages beyond Python and the parse check for them are B-057.
- **Not in this item:** raising a pull request (B-049), storing proposals, per-project access control (known limit, see ADR-033), measuring fix quality.

**Acceptance criteria:**
- [x] After the in-memory store is emptied (simulated restart), a fix is proposed for a scan found in the database (test)
- [x] The snapshot is matched on both ids exactly: a different project's scan id, or an id that exists only in memory, is a 404 and never produces a fix for other code (test)
- [x] A scan whose sources are not stored gets a 409 with a plain message and no model call (test)
- [x] The prompt contains the files and lines the finding cites and the chosen action, and the fallback heuristic is used and labelled only when nothing is cited (tests)
- [x] Edits outside the shown files, outside the file's lines, or overlapping are dropped with a reason; the rest are applied (tests)
- [x] The returned diff applies with `git apply --check` to the original files (test using a temporary repository)
- [x] A changed Python file that does not parse is returned flagged (test)
- [x] A person's edited replacement gives a rebuilt diff; the audit entry names the files and a diff hash, and no code (test)
- [x] The panel shows one section per file with an editable replacement, the rebuilt diff after accepting, and the flag when present; Accept, Edit and Reject keep working (JS tests)
- [x] A live proposal on the seeded chain-api repository after a server restart (2026-11-23): the proposal was written from the stored scan, one file, `context: cited`, no dropped edits, parses; through the panel it showed three sections, Accept recorded it and gave the final diff to copy or download. About 66 seconds with GPT-6.2 Sol.

**Independent review (2026-11-23), fixed before merge:** an insertion and a replacement at one line could lose the insertion depending on order; an insertion after a last line without a line ending glued onto it; lines were split on characters git does not count (form feed and similar), and CRLF files got mixed endings; edits to lines the model was never shown (large files are shown as windows) were applied; an accepted or edited decision could be recorded with no edits; paths starting with a dot were not matched; a path with a newline could forge a diff header; edit numbers were not strictly integers and the number of edits was unbounded; the panel could show the previous fix while a new one loaded and could record a decision twice. Eight of these have a test that failed before the fix. **Known limits kept:** no per-project access check (ADR-033), the proposal itself is not stored so the server cannot prove an accepted edit is the one it proposed (only the hash of what was accepted is recorded), and a rescan of identical code replaces the stored snapshot's scan id.

---

### B-057 · Fixes in the Language of the Code `[ ]` PROPOSED 2026-11-23 — P1 (engineer to confirm)

**Why:** the fix prompt still says Python. Repositories in JavaScript, TypeScript, Java, Go or Rust would get Python-flavoured instructions.

**Scope:** the prompt names the language from the file extension; a parse check for languages the code index already supports (JavaScript, TypeScript, Java via tree-sitter), flagged the same way as the Python check; tests per language with a faked model. **Not in this item:** running the generated test.

**Acceptance criteria:**
- [ ] The prompt carries the language of the cited files (tests for each supported language)
- [ ] A changed file in a supported language that no longer parses is flagged (tests)
- [ ] An unsupported language is proposed without a parse check and says so

---

### B-058 · CI for This Repository and a Reproducible Image `[x]` DONE 2026-11-23 — P0 — *ADR-035 accepted 2026-11-23*

**Why:** there is no `.github/` workflow; every "tests green" in this file rests on one machine, the container has never been built (B-042), and `cryptography` is unpinned. Design review G5.

**Scope:** a GitHub Actions workflow on every push and pull request: pytest, vitest, frontend build, Docker image build, container smoke test (health, first-run sign-in, one scan with a fake provider), dependency audit; pinned Python dependencies.

**Acceptance criteria:**
- [x] A pull request shows a check that runs the Python and JS suites and fails on one failing test. Recorded: [run 45278182644](https://github.com/prashantnehe23/fmea-automation/actions/runs/45278182644) all six jobs green; [run 45278642853](https://github.com/prashantnehe23/fmea-automation/actions/runs/45278642853) with one deliberate `assert False` (commit cad9d99, reverted in 802cf87): the three Python jobs failed, the others passed. **Making it a required check is a repository setting only the owner can switch on (Settings, Branches or Rules: require the CI checks before merging); `main` has no protection today.**
- [x] The image builds in CI and the smoke test passes against the running container (run 45278182644, job "Container image builds and passes the smoke test": health, first administrator, sign-in, fake model, one finished scan)
- [x] Python dependencies are pinned; the audit step fails on a known-vulnerable pin: `pip-audit` on `requests==2.19.0` found 37 vulnerabilities and exited 1 (run locally, file not committed); on the real pins it reports none and exits 0 (also in CI)

**Found while building it (2026-11-23):** the first dependency audit of the pinned requirements reported 44 known vulnerabilities: `cryptography` 49.0.0 (PYSEC-2026-3552, fixed in 50.0.0, a direct pin; bumped) and `pillow` 12.3.0 (42 advisories, fixed only in 13.0.0, which `streamlit` 1.56.0 does not allow). Only `dashboard.py`, the original Streamlit prototype, imports `streamlit`, `plotly` or `pandas`, so those three moved to `requirements-legacy.txt`, which neither the image nor CI installs. This is the packaging half of B-069 (the prototype's files are still in the repository). Building the clean install also showed that `numpy` was imported by the product (`memory/`, `api/`) but never declared: it had only been there because `pandas` pulled it in, so a fresh install without the prototype's packages failed at import. It is now pinned (`numpy==2.2.3`), with `httpx`, which `core/` imports directly. **Not done in this item:** deleting `dashboard.py`, `app.py` and the rest of the prototype (B-069); a lock file for packages the pins pull in; making the check required in the repository settings (the repository owner switches that on).

---

### B-059 · Pre-Pilot Proof Run `[ ]` APPROVED 2026-11-23 — P0

**Why:** several shipped items are implemented but unproven at their real edges, which is where a pilot breaks first. Design review G10.

**Scope:** close, with a recorded run, the open live criteria of B-042 (`docker compose up` plus a benchmark scan), B-028 phase 0 (Quick-depth cost and B-026 recall), B-012 (live re-run with the diff filter), B-043 (real private repository), B-045 (one real Semgrep or CodeQL export), B-047 (one new hosted provider), B-015 (one real identity provider). Licence file chosen. No new features.

**Acceptance criteria:**
- [ ] Each listed criterion is ticked in its own item with the date, model, cost and result file, or recorded as failed with the follow-up item
- [ ] Total spend stays within the budget the engineer sets before starting

---

### B-060 · Scans as Durable Jobs with One Id and a Bounded Queue `[x]` APPROVED 2026-11-23 — P1, built 2026-12-05, *ADR-042 accepted*

**Why:** a scan runs inside the SSE request (`api/routers/scan.py`, `api/routers/github.py`) on the default thread pool; its UI id is a process counter (`api/store.py`) unrelated to the database id; no queue, no cancel, no record of a running scan. A dropped connection hides a result that is still being paid for; a restart loses it; PR-check volume has no backpressure. Design review G1.

**Scope:** ADR; `scan_jobs` table (state, owner, project, started, finished, cost so far, error); bounded worker pool with a per-install concurrency limit; the stream reads the job; one database id everywhere; `GET /api/scans/{id}` and cancel; `scan_store` and the counters retired. *Added 2026-12-02:* the end-of-scan persistence (scan row, eval, scenario registry, lifecycle) becomes one transaction that fails the job loudly; today these are separate writes and some sit inside `except: pass` (`workflows/fmea_pipeline.py`, registry block).

**Acceptance criteria:**
- [x] ADR accepted — ADR-042 accepted 2026-12-05 (engineer)
- [x] A failure injected into any final write leaves no scan row, registry change or lifecycle change, and the job is `failed` with the stage named (test) — `tests/test_b060_scan_jobs.py::test_a_failure_in_any_final_write_leaves_nothing_and_fails_the_job_naming_the_write` (registry, scan row, imported findings, eval, lifecycle x2)
- [x] Closing the stream mid-scan does not stop the scan; reopening shows progress and the result (test) — `tests/test_b060_scan_jobs.py::test_closing_the_stream_mid_scan_does_not_stop_the_scan_and_reopening_shows_progress_and_result`, `test_the_scan_route_returns_the_job_id_in_its_first_event`
- [x] With the limit at N, scan N+1 waits in `queued` and starts when one finishes (test) — `tests/test_b060_scan_jobs.py::test_with_the_limit_at_two_the_third_scan_waits_queued_and_starts_when_one_finishes`, `test_a_full_queue_refuses_the_next_scan_with_a_plain_message`
- [x] A restart marks running jobs `failed` with a plain reason; no result is attributed to the wrong id (test) — `tests/test_b060_scan_jobs.py::test_a_restart_fails_unfinished_jobs_with_a_plain_reason_and_no_result_is_attributed_to_the_wrong_id`
- [x] Cancel stops further model calls within one in-flight call (test with a fake model) — `tests/test_b060_scan_jobs.py::test_cancel_stops_further_model_calls_within_one_in_flight_call`, `test_cancelling_a_queued_job_cancels_it_at_once_and_it_never_runs`
- [x] No route reads `scan_store` (grep test) — `tests/test_b060_scan_jobs.py::test_no_route_reads_scan_store`
- [x] Engineer additions (2026-12-05): PR checks run on a reserved slot — `test_a_pr_check_starts_at_once_while_the_main_pool_is_full_of_long_scans`; a budget-stopped partial result is the job's result and never reaches registry, cache, learning or snapshot — `test_a_budget_stopped_partial_result_is_the_jobs_result_and_changes_nothing_else`; a finished job's copy of the code follows source retention — `test_a_finished_jobs_copy_of_the_code_follows_source_retention`; the crypto stage (B-080 phase 2a) respects cancel — `test_a_cancel_during_the_crypto_stage_stops_its_model_call_and_the_scan`

**Built (2026-12-05):** `core/scan_jobs.py` (pool, queue, cancel, restart recovery, event broker), `core/job_context.py`, `memory/scan_jobs.py` (table), `api/routers/jobs.py` (`GET /api/scans/{id}`, `/events`, `POST /cancel`), routers `scan`, `github`, `ci`, `remediation` on jobs, `memory/db.py::transaction()` and the end-of-scan commit in `workflows/fmea_pipeline.py`; `scan_store` and the scan counter removed. Defaults `FMEA_SCAN_WORKERS=2`, `FMEA_SCAN_QUEUE=20`, `FMEA_PR_CHECK_WORKERS=1`.
**Not done / unverified:** the frontend still reads the first event's `job_id` only through the existing flow (no running-scans list, no reopen-progress view, no cancel button); no live-model or multi-process run; the job's final row is written just after, not inside, the end-of-scan transaction (see ADR-042 implementation notes). Two existing tests were adjusted because their precondition is gone by design: `tests/test_sarif.py::test_imports_are_not_used_up_when_the_scan_could_not_be_saved` (a scan that cannot be saved now fails loudly, imports stay pending) and `tests/test_fix_review.py` (no in-memory store to clear).

---

### B-061 · Stable Finding Id Across API, UI and Child Records `[x]` DONE 2026-12-05 — P1 — *ADR-041 accepted 2026-12-05*

**Why:** routes and the UI address findings by `failure_mode` name (`api/routers/remediation.py`); controls, fix plans and validations are paired to findings by name (B-053 found a bug from this). Tickets, pull requests and reports would carry names into other systems. Design review G2.

**Scope:** ADR; `finding_id` stable across scans (from the B-031 identity), on every finding and every child record; routes take the id; names are display text; old snapshots get ids on read.

**Acceptance criteria:**
- [x] ADR accepted (ADR-041, engineer 2026-12-05)
- [x] Two findings with the same name keep their own controls, plans and fixes (test)
- [x] A finding renamed to its locked canonical name keeps its id and children (test)
- [x] The same finding in two scans has the same id; the fix and decision routes accept only ids (tests)
- [x] Stored scans from before the change load with ids (test on a fixture snapshot)
- [x] The `scenarios` rebuild runs once on an old-schema database and keeps rows, adjustments, events and chat proposals (test, ADR-041 correction A)
- [x] SARIF export carries `finding_id` on every result (test, ADR-041 correction B)
- [x] The state route and the score-adjustment route accept only ids; `finding_uri_token` is the one function B-087 imports (tests)

**Done 2026-12-05 (design: [ADR-041](decisions/ADR-041-stable-finding-id.md); plan and report in `docs/harness/B-061/`):** `finding_id` (`f_` + 16 hex) minted once per finding and stored on its registry row; `core/findings.py` holds the one place it is made (`finding_id_for`), matched (`match_finding_ids`, `ensure_finding_ids`) and exposed for `fmea:` URIs (`finding_uri_token`, B-087). On every finding and child model; the scan pipeline stamps it after names are final; stored snapshots and cached results get ids on read. `scenarios` rebuilt once (UNIQUE per id, not name) with `adjustments`, `finding_events`, `chat_proposals` linked by id. Fix, decision, state and score-adjustment routes take `finding_id` only (a name is 422); chat proposals, SARIF export (`properties.finding_id`, `partialFingerprints["findingId/v1"]`) and the frontend use ids. Tests: `tests/test_finding_id.py`, `tests/test_b061_stable_finding_id.py`, `frontend/src/__tests__/findingId.test.js`; existing tests updated where they sent names. **Not done:** the PR check (`core/pr_check.py`) pairing and the actuary's locked-score lookup were still by name: done in B-089; the chat model sees names (it must pass `finding_id` only when two share one); the rebuild was tested on hand-built old-schema databases, not a real install; not checked in a browser; the independent fresh-subagent review was not run (self-review only).

---

**Follow-up 2026-12-06 (found in B-079):** `FailureMode(**stored)` dropped `finding_id` (its input coercion is for model output, and a model must not choose ids). Every site that reads a stored finding back (analysis cache, workspace cache, the remediation route twice, imported findings) now uses `core.findings.failure_from_stored`; `tests/test_b061_finding_id_round_trip.py` covers each, and a model's own `finding_id` is still ignored.

### B-089 · Finish id keying in the PR check and the actuary `[x]` DONE 2026-12-05 — P1 — *covered by ADR-041*

**Why:** B-061 left two places keyed by finding name. In `core/pr_check.py`, baseline lifecycle states are paired by `failure_mode`, so two same-name findings can show each other's state on a pull request. The actuary's locked S/O/D lookup is also by name, so a second same-name finding inherits the first one's locked scores.

**Scope:** pair by `finding_id` in both places. Names stay display text. No ADR is needed (covered by ADR-041).

**Acceptance criteria:**
- [x] Two same-name findings with different lifecycle states each show their own state in the PR check output (test)
- [x] Two same-name findings keep their own locked S/O/D through a rescan (test)
- [x] No remaining name-keyed pairing of findings in `core/pr_check.py` or `agents/actuary.py` (test or grep-based check, stated in the report)
- [x] Full suite and CI green; report in `docs/harness/B-089/`

**Done 2026-12-05 (report in `docs/harness/B-089/`):** the pipeline gives each finding its registry row's id (and canonical name) before scoring; `score_all_failures` takes `locked_rpn` keyed by finding id; the pipeline's locked, claimed and new checks and `core/pr_check.py` (baseline states, risks, new and regressed findings) use ids. Tests: `tests/test_b089_id_keying.py`; the two test fakes and two actuary tests that keyed locked scores by name now key by id. **Not done:** `_known_elsewhere` in the PR check still compares names by word overlap, as a rename heuristic, not as pairing; the saboteur prompt and the chat model still see names.

---


### B-090 · Refuse Plain-Text Key Storage Without `FMEA_SECRET_KEY` `[ ]` APPROVED 2026-12-05 — P1 — *from the B-065 threat model, gap G-3*

**Why:** without `FMEA_SECRET_KEY`, provider keys and repository tokens are written to disk in plain text. `/api/health` reports the mode but nothing refuses it, so a default install on a shared server leaks credentials to anyone who can read the data directory.

**Scope:** no key or token is stored in plain text. Without a secret key, either refuse to store one with a plain message, or generate a key into the data directory with owner-only permissions (decide in design and report the choice). Existing plain-text keys are encrypted on first start with a key, or reported by health. Update `docs/CUSTOMER-DATA-FLOW.md` and `docs/THREAT-MODEL.md`.

**Acceptance criteria:**
- [x] With no `FMEA_SECRET_KEY`, saving a provider key or repository token never writes it to disk in plain text (test) — `tests/test_b090_no_plaintext_keys.py::test_without_a_secret_key_a_provider_key_is_refused_and_nothing_is_written`, `::test_without_a_secret_key_a_repository_token_is_refused_and_nothing_is_written`, `::test_the_routes_refuse_with_a_message_that_says_what_to_do`
- [x] An install with existing plain-text keys either migrates them encrypted or reports them in `/api/health`, and the user is told what to do (test) — `::test_existing_plaintext_keys_are_reported_by_health_with_what_to_do`, `::test_existing_plaintext_keys_are_migrated_encrypted_when_a_secret_key_is_set`
- [x] The customer statement's "no key written in plain text" claim holds without conditions; its test is updated (test) — C4 and C5 in `docs/CUSTOMER-DATA-FLOW.md` now cite the refusal tests; `tests/test_b065_threat_model.py` checks the citations
- [x] Report in `docs/harness/B-090/`

**Decision (design, 2026-12-05):** refuse rather than generate a key file. A generated key stored in the data directory next to the encrypted data protects almost nothing against anyone who can read that directory, adds a key-management surface, and hides the operator's responsibility; a refusal with a plain message is simple and honest. A key given as an environment variable still works without a secret key.

### B-091 · Scanned Code in Prompts Inside an Untrusted-Data Block `[ ]` APPROVED 2026-12-05 — P1 — *from the B-065 threat model, gap G-1*

**Why:** scanned code is the strongest hostile input, and it is interpolated into the surveyor, saboteur and controls prompts with no data delimiter. Model-derived text is already framed (B-065); the code itself is not.

**Scope:** every agent prompt that carries scanned code wraps it in an untrusted-data block with a per-scan random delimiter that the code cannot close. Re-measure on the adversarial benchmark cases. This must land before the first real B-073 recording and before the B-059 proof run, because recordings key on the prompt text.

**Acceptance criteria:**
- [x] Every prompt route that carries scanned code puts it only inside the delimited block; a planted closing delimiter in code cannot end the block (tests) — `tests/test_b091_code_in_blocks.py::test_scanned_code_reaches_every_prompt_only_inside_a_block_the_code_cannot_close` (9 routes), `::test_a_closing_line_planted_with_the_blocks_own_id_is_impossible_because_the_id_depends_on_the_code`
- [x] Adversarial benchmark cases (prompt injection in code) score no worse than before, with the numbers in the report (fake-model or replay run; live confirmation in B-059) — offline, what can be measured is that the adversarial repository's injected lines reach the real surveyor and saboteur prompts only inside blocks (`::test_the_adversarial_benchmark_repository_reaches_the_prompts_only_inside_blocks`); a score needs a live model, so **the numbers are B-059's** (stated in the report)
- [x] `docs/THREAT-MODEL.md` G-1 closed with its control and tests; the landing page wording is updated if it can now claim more — done; landing L2 reworded (heading unchanged)
- [x] Report in `docs/harness/B-091/`

**Design note (2026-12-05; deviation — engineer to note; anchor-approved 2026-12-05):** the block id is derived from a hash of the code, not random. A random id would change every prompt on every run and make replay recordings (ADR-036) impossible; a content-derived id still cannot be known to the code (it would have to contain its own hash) and is deterministic.

### B-092 · Learning-Memory Default and a Record-Mode Guard `[ ]` APPROVED 2026-12-05 — P1 — *from the B-065 threat model, gaps G-4 and G-7*

**Why:** learning memory is on by default for each project, although the code comment says opt-in, and it stores finding names and attack chains (G-4). `FMEA_LLM_MODE=record` has no guard, and a recorded reply can quote customer code (G-7).

**Scope:** the learning-memory default is decided by the engineer and shown in the project settings. Record mode is refused unless an explicit development flag is set, and the docs say recordings are made from public repositories only. Update the customer statement.

**Acceptance criteria:**
- [x] Learning memory follows the engineer-decided default for a new project (on, projects opt out), and the setting is visible and changeable per project (test) — `tests/test_b092_learning_and_record_guard.py::test_a_new_project_has_learning_on_and_the_setting_is_visible`, `::test_the_setting_can_be_turned_off_and_on_per_project_and_only_for_that_project`, `::test_a_scan_uses_the_projects_stored_setting_not_the_request`, `::test_an_existing_database_gains_the_column_with_learning_on`; front end `ScanPage.test.jsx` (Learning memory option)
- [x] `record` mode without the development flag refuses to start with a plain message (test) — `::test_record_mode_without_the_development_flag_refuses_with_a_plain_message`, `::test_the_api_refuses_to_start_in_record_mode_without_the_flag`, `::test_record_mode_with_the_flag_and_the_other_modes_are_unchanged`
- [x] The customer statement and threat model match (G-4 and G-7 closed) — C13 and section 4 of the statement; G-4 and G-7 closed in the threat model; `tests/test_b065_threat_model.py` checks the citations
- [x] Report in `docs/harness/B-092/`

### B-093 · Threat-Model Hardening: PR Verdict Floor, Chat Framing, Business-Context Redaction `[ ]` APPROVED 2026-12-05 — P2 — *from the B-065 threat model, gaps G-2, G-5, G-6*

**Why:** the PR-check verdict depends on a model-assigned severity that diff text can influence (G-2). Chat decision titles are not framed as data (G-5). Typed business context is sanitised but not redacted for secrets (G-6).

**Scope:** more deterministic PR gates or a minimum-severity floor for classes of weakness (G-2, building on ADR-020 floors and the B-080 gate pattern); frame chat decision titles as data (G-5); run the secret redactor on typed business context (G-6).

**Acceptance criteria:**
- [x] A diff whose text asks the model to lower a finding's severity cannot pass the PR check for a weakness class with a floor (test) — 93b, ADR-029 amendment (accepted 2026-12-05): `tests/test_b093b_pr_floor.py::test_a_diff_that_asks_the_model_to_lower_a_floor_class_finding_cannot_pass` and 49 neighbours
- [x] Chat decision titles reach prompts only inside an untrusted-data block (test) — 93a: `tests/test_b093a_context_and_titles.py::test_chat_decision_titles_reach_the_prompt_only_inside_a_data_block_and_the_decisions_stay_outside`, `::test_a_title_cannot_close_its_block_or_fake_a_decision`
- [x] A secret pasted into business context is redacted before any prompt (test) — 93a: `::test_a_secret_in_business_context_is_redacted_and_ordinary_prose_is_kept`, `::test_no_prompt_built_from_the_context_carries_the_secret`, `::test_the_workspace_api_never_stores_or_returns_the_secret`
- [x] Threat model G-2, G-5 and G-6 closed; report in `docs/harness/B-093/` (`report-93a.md`, `report-93b.md`)

### B-097 · Spend Limits by Key Owner, Warnings and Continuing Budget-Stopped Scans `[x]` APPROVED 2026-12-06 — P1 (lane R, after B-071), *ADR first (ADR-044)* — built 2026-12-06

**Why:** B-063 stops a scan at its spend ceiling and B-094 shows that it stopped, but the person gets no warning as spend approaches the ceiling, no estimate before starting, and no way to finish a stopped scan. Who may change a ceiling should depend on who pays for the model: the platform's key or the customer's own (BYOK / enterprise).

**Scope (engineer, 2026-12-06):**
- Platform key (the model is provided by us): hard default ceilings that users cannot raise; a cost prediction shown before a scan starts, so the developer decides whether to proceed.
- BYOK and enterprise: per-scan and daily ceilings are set in settings (by an administrator).
- For both: notifications at 70%, 80% and 90% of the ceiling while a scan runs, and a usage meter in the UI showing limits approaching (in the manner of Claude's usage display).
- A budget-stopped scan can be continued on the same job id using B-071 checkpoints, so finished work is not paid for twice: BYOK/enterprise after raising the ceiling; platform-key users only within the hard limit.

**Acceptance criteria:**
- [x] ADR-044 accepted (key-owner modes, who sets ceilings, prediction method, warning thresholds, continuation rules) — ADR-044 accepted by the engineer 2026-12-06 (answers recorded in the ADR)
- [x] With the platform key, a user cannot raise a ceiling above the hard default (test) — `tests/test_b097_spend_by_key_owner.py::test_with_the_platform_key_a_ceiling_cannot_be_raised_above_the_hard_default`
- [x] A cost prediction is shown before a scan starts, and the scan starts only after the person confirms (test) — `tests/test_b097_spend_by_key_owner.py::test_the_platform_key_shows_the_prediction_and_starts_only_after_the_person_confirms`, `test_with_the_customers_key_it_is_confirmed_only_when_above_half_the_scan_ceiling`, `test_the_estimate_is_calibrated_by_the_projects_last_five_scans_and_shows_both_figures`; UI: `frontend/src/__tests__/SpendLimits.test.jsx` (`shows the prediction and starts only on a click on Start scan`)
- [x] With BYOK or enterprise, an administrator sets the per-scan and daily ceilings in settings and they apply (test) — `tests/test_b097_spend_by_key_owner.py::test_with_the_customers_key_an_administrator_sets_the_ceilings_and_they_apply`
- [x] Notifications are emitted once each at 70%, 80% and 90% of the ceiling during a scan (test) — `tests/test_b097_spend_by_key_owner.py::test_warnings_are_emitted_once_each_at_70_80_and_90_percent_with_parallel_batches`
- [x] The UI shows a usage meter with the limit approaching (test) — `frontend/src/__tests__/SpendLimits.test.jsx` (The usage meter), backend ``tests/test_b097_spend_by_key_owner.py::test_the_usage_route_reports_day_spend_and_the_running_scan_against_their_ceilings`
- [x] A budget-stopped scan continues after the ceiling is raised (BYOK/enterprise), without repeating finished units, and gives the findings of an uninterrupted run (test) — `tests/test_b097_spend_by_key_owner.py::test_a_budget_stopped_scan_continues_on_the_same_job_without_repeating_finished_units`, `test_with_the_customers_key_the_scan_continues_after_the_ceiling_is_raised`; UI: `frontend/src/__tests__/SpendLimits.test.jsx` (Continuing a scan)
- [x] A platform-key user cannot continue past the hard limit (test) — `tests/test_b097_spend_by_key_owner.py::test_continuing_counts_what_was_spent_so_a_platform_key_cannot_pass_the_hard_limit`

**Built (2026-12-06):** see ADR-044 "As built". `core/budget.py` (key owner, hard ceilings, warnings), `core/predict.py`, `core/scan_jobs.py` (warnings, continuation), `api/routers/{scan,github,jobs,settings}.py`, migration 7, `frontend/src/components/SpendNotices.jsx` and the scan page. Environment: `FMEA_KEY_OWNER`, `FMEA_PLATFORM_CEILING_*_USD` (README).

### B-098 · Agent Decision Trace, Per-Agent Performance and Fixture Evals `[ ]` APPROVED 2026-12-06 — P1 (phases 1 and 2), P2 (phase 3), *ADR first (ADR-045)*

**Why:** the engineer wants observability across the agents and their decisions, and the start of evals, to understand how each agent performs. Today: telemetry records each agent's time, tokens and errors (`core/telemetry.py`); a rule-based evaluator scores each agent per scan and `memory/eval_store.py` keeps those as JSON files with a drift check; the judge stage's verdicts are only in the scan result; nothing keeps what an agent decided (the raw and repaired model output, what the merge, cap and dedup dropped, the actuary's score before the validator changed it); B-026's harness scores whole scans by hand; replay (B-073) cannot say whether a new prompt or model is better. B-072 (in-run checks), B-067 (operator view) and B-068 (outcomes) each need part of this record.

**Scope (engineer, 2026-12-06: in-product, OpenTelemetry-compatible shape, no external tool now; B-068 after phase 1):**
- **Phase 1, trace:** one record per stage per scan (stage, model, provider, prompt-version digest, duration, tokens, cost, items in and out, repairs, truncation, items dropped with the reason) and a per-finding chain (created by which stage, actuary score, validator adjustment, floor or overrule, human adjustment, later outcome). Ids, counts, numbers and a closed set of reasons only: no source, prompt, model text or key. B-072's checks are produced from the same record and shown as warnings.
- **Phase 2, evals:** rule scores and judge verdicts stored per scan with model and prompt version; a fixture eval runner that gives per-agent scores on labelled fixtures, reproducible under replay for everything after the model, and run live only under a spend ceiling (B-063/B-097) when a prompt or model changes, with a before/after delta per agent. The first fixtures are the synthetic chain repositories of B-079 (`tests/chain_fixtures.py`) and the seeded repositories of B-026; the pinned reference repository follows its B-073 recording.
- **Phase 3, view:** an Agent performance page for administrators and security leads (per agent and model over time; warnings; eval scores; outcome rates from B-068 when they exist), and a "how this finding was produced" panel from the trace; shares its shell with B-067's operations page.

**Acceptance criteria:**
- [x] ADR-045 accepted — ADR-045 accepted by the engineer 2026-12-06 (answers recorded in the ADR)
- [x] Every stage of a scan writes one trace record with model, prompt digest, duration, tokens, cost, items in and out, repair count and truncation flag (test with a fake model) — `tests/test_b098_agent_trace.py::test_every_stage_of_a_scan_writes_one_span_with_model_digest_time_tokens_cost_and_counts`
- [x] Items dropped by merge, cap, dedup or rejection are listed with the reason (test) — `tests/test_b098_agent_trace.py::test_items_dropped_by_merge_cap_and_rejection_are_listed_with_the_reason` (duplicate across batches, over the cap, the linker's rejections)
- [x] A finding's chain shows the actuary's original score, the validator's adjustment and a later human adjustment, in order (test) — `tests/test_b098_agent_trace.py::test_a_findings_chain_shows_the_actuary_score_the_validator_change_and_a_later_human_adjustment_in_order`
- [x] Traces and eval records contain no source, prompt, model text or key (test with planted secrets) and follow the retention ADR-045 sets — `tests/test_b098_agent_trace.py::test_a_scan_with_planted_secrets_leaves_none_in_the_trace_and_a_refused_event_stores_nothing`, `test_the_writer_refuses_text_a_finding_that_is_not_an_id_and_unlisted_kinds_reasons_and_numbers`, `test_traces_follow_trace_retention_days_and_are_deleted_with_their_project` (phase 1 proves the traces and their retention; the criterion is ticked when phase 2 adds the eval records) — (phase 1) the traces: `tests/test_b098_agent_trace.py::test_a_scan_with_planted_secrets_leaves_none_in_the_trace_and_a_refused_event_stores_nothing`; (phase 2) the eval records: `tests/test_b098_agent_eval.py::test_scores_hold_only_numbers_no_source_prompt_model_text_or_key`
- [x] B-072's four warnings (repair, truncation, a cited line outside the file, a baseline factor) come from the same record (tests as in B-072) — `test_a_reply_that_needs_repair_and_one_that_is_cut_short_each_record_a_warning_on_their_stage`, `test_a_finding_citing_a_line_beyond_the_end_of_its_file_records_a_warning`, `test_a_stage_far_above_its_baseline_in_time_or_tokens_records_a_warning`, `test_a_finding_count_far_from_the_projects_history_records_a_warning` (all in tests/test_b098_agent_trace.py)
- [x] Rule scores and judge verdicts persist per scan with model and prompt version and can be compared across versions (test) — `tests/test_b098_agent_eval.py::test_rule_scores_and_judge_verdicts_persist_per_scan_with_model_and_prompt_digest_and_compare_across_versions` (the judge never enters `gate_scores`)
- [x] The fixture eval runner gives per-agent scores that are identical on two replay runs and change when a fixture's recording changes (test) — `tests/test_b098_agent_eval.py::test_replay_gives_identical_per_agent_scores_twice_and_changes_when_a_recording_changes`
- [x] The eval suite (ADR-032) passes with B-079's synthetic fixtures included; report in `docs/harness/B-098/` *(moved from B-079)* — `tests/test_b098_agent_eval.py::test_the_eval_suite_passes_with_the_synthetic_fixtures_included_and_matches_the_stored_baseline`; report with the numbers in `docs/harness/B-098/report-phase2.md`
- [x] A live eval run refuses to start without a spend ceiling and stops at it (test) — `tests/test_b098_agent_eval.py::test_a_live_run_refuses_to_start_without_a_ceiling_and_stops_at_it`, `test_a_live_run_never_goes_above_the_platforms_hard_limit`
- [x] A prompt or model change shows a per-agent before/after delta (test on two recordings) — `tests/test_b098_agent_eval.py::test_a_prompt_or_model_change_shows_a_per_agent_delta_between_two_recordings` (two stored recordings of two models)
- [x] The Agent performance view shows per-agent trends and flags a drop, for administrators and security leads only (frontend and policy tests) — `tests/test_b067_ops_and_agent_view.py::test_per_agent_trends_by_model_and_prompt_version_with_a_flag_for_a_drop`, `test_the_judge_alone_never_raises_a_flag_and_the_filters_narrow_the_view`, `test_the_performance_route_is_for_administrators_and_security_engineers_only`; frontend: `frontend/src/__tests__/OperationsPage.test.jsx` (the flag in words, the judge labelled advisory, the menu entry for administrators and security engineers only)

**Order (lane R):** phase 1 with B-072, then phase 2, then B-068 (ADR first), then phase 3 with B-067. B-052's live model comparison uses the phase 2 runner and needs the engineer's keys and spend decision.

**Phase 1 built (2026-12-06, with B-072):** `core/trace.py` (the only writer: ids, counts, numbers and two closed lists), `memory/trace_store.py` (tables `trace_spans`, `trace_events`; migration 9), spans written by `core/telemetry.py::agent_span`, decision events from the stage bodies of `workflows/fmea_pipeline.py`, repair and truncation counters in `core/llm.py`, `GET /api/scans/{id}/trace` and `GET /api/workspace/{id}/findings/{finding_id}/chain` (in `POLICY` and `PROJECT_SCOPE`), settings `trace_retention_days` (180) and `trace_baseline_factor` (3.0), the job's `warnings` and a `stage_warning` event on its progress stream, and a notice list on the scan page. Remaining in B-098: phase 2 (persisted rule and judge scores, the fixture eval runner) and phase 3 (the view, `GET /api/agents/performance`).

**Phase 2 built (2026-12-06):** `memory/agent_score_store.py` and `core/agent_scores.py` (rule scores and judge verdicts per scan with model and prompt digest; numbers and flags only; the judge is advisory and `gate_scores` never returns it), migration 10 (`agent_scores`, `eval_runs`), `core/agent_eval.py` (replay and live runner, ceiling and platform hard limit, split rule from 10 fixtures, `compare`), `benchmarks/eval_fixtures.py` (the three B-079 chain repositories and the six seeded B-026 repositories, scored from a stored recording), `benchmarks/eval_baseline.json`, `scripts/agent_eval.py` (`python -m scripts.agent_eval`, `--mode live --model M --max-usd N`, `--compare A B`, `--write-baseline`). Remaining in B-098: phase 3 (the view).

**Phase 3 built (2026-12-06, with B-067):** `core/agent_performance.py` (per agent, model and prompt version: scans, time, cost, repair and truncation rates, notices, rule, fixture and judge scores; a flag when the rule or fixture score falls by `agent_regression_drop` (0.10) from one version to the next; the judge never flags), `GET /api/agents/performance` (new permission `observe`: administrators and security engineers), the Operations page and the "How this was produced" panel on a finding (`GET /api/workspace/{id}/findings/{finding_id}/chain`). Outcome rates from B-068 appear when that item is built (`outcomes` is null until then). B-098 is complete except for the criteria that need the engineer's keys (a live eval) or the pinned repository's recording.

---

### B-096 · Project Membership Screen `[x]` DONE 2026-12-06 — P2 (after both lanes) — *follow-up from B-064*

**Why:** B-064 adds project membership and its API (`/api/projects/{id}/members`) but no screen, so admins and project owners would manage members through the API alone.

**Scope:** a members panel on the project page: list members with their project role, add a user, change a role, remove a member. Only admins and project owners see the controls. Uses the B-064 API; one read route is added (decided below).

**Decided 2026-12-06 (engineer):** an owner user search, because `GET /api/users` is administrator-only and an owner could not find a user to add. `GET /api/projects/{id}/member-candidates?q=`: read permission, scope `project_id` (non-member 404), then only a project owner or an administrator; username prefix search, at least 2 characters, at most 10 results, and only `id`, `username` and `display_name` (no email, no roles). Not an architecture or technology change, so no ADR.

**Acceptance criteria:**
- [x] An owner or admin sees the members with their roles and can add, change and remove one (test) *(`frontend/src/__tests__/MembersPanel.test.jsx`)*
- [x] A member or viewer sees no controls (test) *(MembersPanel.test.jsx)*
- [x] A refused change shows the API's plain message (test) *(MembersPanel.test.jsx)*
- [x] The member-candidates route lets an owner or administrator find users by username prefix and returns exactly `id`, `username` and `display_name`, at most 10, for a query of at least 2 characters (test) *(`tests/test_b096_member_candidates.py`)*
- [x] A member who is not an owner is refused (403), a non-member gets 404, no sign-in 401 and a CI token 403 on it; it is in POLICY and PROJECT_SCOPE (test) *(same file)*

### B-095 · Scan Queue, Running Scans and Cancel in the UI `[x]` DONE 2026-12-06 — P2 (after both lanes) — *follow-up from B-060*

**Why:** B-060 made scans durable jobs that can be queued, listed and cancelled through the API (`/api/scans/{id}`, cancel), but the UI shows none of it: a queued scan looks stuck and a person cannot cancel one.

**Scope:** the UI shows queued and running scans with their stage, lets a permitted person cancel one, and reattaches to a running scan after the page is reloaded. Uses the B-060 job API only; no backend change.

**Decided 2026-12-06 (engineer):** one read route is added, `GET /api/projects/{id}/scans/active`, because after a reload nothing could find a project's queued, failed or cancelled jobs. It returns the project's queued and running jobs and its latest job when that one failed or was cancelled, as id, state and stage only, plus `resumable` for a failed or cancelled one. Permission `read`, scope `project_id` (a non-member gets 404, a CI token 403). Not an architecture or technology change, so no ADR.

**Acceptance criteria:**
- [x] A queued scan shows as queued, and a running scan shows its current stage (test) *(2026-12-06: `frontend/src/__tests__/ScanJobs.test.jsx`; a queued scan started in this page; after a reload only a running scan is found)*
- [x] Cancelling from the UI calls the cancel route and the scan shows as cancelled (test) *(ScanJobs.test.jsx)*
- [x] Reloading the page during a scan reattaches to its progress and shows the result when it finishes (test) *(2026-12-06: running and queued scans are re-attached, a failed or cancelled latest scan is offered for Resume; `frontend/src/__tests__/ScanJobs.test.jsx`, 'Reloading the page during a scan')*
- [x] A full queue shows the plain "queue is full" message (test) *(ScanJobs.test.jsx, page and API layer)*
- [x] `GET /api/projects/{id}/scans/active` returns a member only id, state and stage (plus `resumable` for a failed or cancelled job), lists the project's queued and running jobs and its latest job if it failed or was cancelled, and is in POLICY and PROJECT_SCOPE (test) *(`tests/test_b095_active_scans.py`)*
- [x] A non-member gets 404, an unauthenticated request 401 and a CI token 403 on it (test) *(same file)*

### B-094 · Show Partial (Budget-Stopped) Scans in the UI `[x]` APPROVED 2026-12-05 — P1 (lane R, right after B-060) — built 2026-12-05

**Why:** B-063 stops a scan at the spend ceiling and stores a partial result with `budget_reached` and `stages_not_run`, but the UI does not show this, so a stopped scan looks complete.

**Scope:** the scan view and scan list show that a scan stopped at the spend ceiling and which stages did not run; no API change beyond what B-060 exposes.

**Acceptance criteria:**
- [x] A scan result with `budget_reached` shows a visible "stopped at spend ceiling" notice in the scan view (test) — `frontend/src/__tests__/PartialScan.test.jsx` — 'shows a visible "stopped at spend ceiling" notice in the scan view'
- [x] The notice lists the stages that did not run (test) — `frontend/src/__tests__/PartialScan.test.jsx` — 'lists the stages that did not run'
- [x] The scan list marks partial scans differently from complete ones (test) — `frontend/src/__tests__/PartialScan.test.jsx` — 'marks partial scans differently from complete ones in the scan list and the last-scan card'
- [x] A complete scan shows no notice (test) — `frontend/src/__tests__/PartialScan.test.jsx` — 'shows no notice for a complete scan'

**Built (2026-12-05):** `frontend/src/components/PartialNotice.jsx` (notice + stage labels), used by `ScanComplete` and `LastScanCard` in `ScanPage.jsx`; `ScanBadge` (project list) shows a partial marker (B-094). No API change. Unverified: not viewed in a browser against a real budget-stopped scan; the 'scan list' is the per-project badge and last-scan card (there is no job list yet).

### B-062 · Versioned Migrations, Backup, Restore and Upgrade Runbook `[x]` APPROVED 2026-11-23 — P1 — built 2026-12-05

**Why:** `memory/db.py::get_db` applies a list of `ALTER TABLE` statements on every connection and ignores errors; there is no schema version, backup or restore. Self-hosted installs (ADR-026) upgrade on their own. Design review G3.

**Scope:** `PRAGMA user_version` with numbered migrations; an online SQLite backup before each migration; backup and restore commands that cover the database and the data volume; an upgrade and rollback runbook; CI runs the previous release's database through the upgrade (B-058).

**Acceptance criteria:**
- [x] A database from the previous release upgrades and the existing data loads (test) — `tests/test_b062_migrations.py::test_a_database_from_the_previous_release_upgrades_and_its_data_loads` (also runs in CI with the rest of the suite)
- [x] A failing migration leaves the database at its earlier version and the backup restorable (test) — `tests/test_b062_migrations.py::test_a_failing_migration_leaves_the_database_at_its_earlier_version_and_the_backup_restorable`
- [x] Backup then restore on a clean volume gives the same projects, scans, findings, users and settings (test) — `tests/test_b062_migrations.py::test_backup_then_restore_on_a_clean_volume_gives_the_same_projects_scans_findings_users_and_settings`, `test_restore_refuses_a_backup_from_a_newer_release`
- [x] The runbook is in `docs/` and was followed once by hand (recorded) — `docs/RUNBOOK-UPGRADE.md` (checked by `tests/test_b062_migrations.py::test_the_runbook_names_the_commands_and_the_rollback`); followed by hand once on 2026-12-05 in a scratch data volume, output recorded in `docs/harness/B-062/report.md`

---
- [x] Added with the anchor (2026-12-05): concurrent first opens of an old database never raise 'database is locked' (test, repeated in a loop of 60 rounds x 12 threads, with the thread switch interval at 1 microsecond) — `tests/test_b062_migrations.py::test_concurrent_first_opens_of_an_old_database_never_raise_database_is_locked`; `tests/test_b061_stable_finding_id.py::test_ac6_connections_opened_at_once_rebuild_only_once` is unchanged. Root cause (reproduced): every connection ran the whole DDL script, including the switch to WAL, in `get_db()` (`conn.executescript(_DDL)`); the schema now runs once per process under a file lock (`memory/migrations.py`).
- [x] A database written by a newer release is refused with a plain message — `tests/test_b062_migrations.py::test_a_database_from_a_newer_release_is_refused_with_a_plain_message`; a new database is created at the newest version with no backup — `test_a_new_database_is_created_at_the_latest_version_without_a_backup`

**Built (2026-12-05):** `memory/migrations.py` (framework: `PRAGMA user_version`, online backup before upgrading a database that holds data, one transaction per migration, process and file lock), `memory/db.py` (`MIGRATIONS`: 1 baseline schema [the old DDL, column list and scenarios rebuild, run once], 2 `scan_jobs` and `spend_log` tables [B-060, B-063 now created by migration, not by their modules]), `scripts/fmea_backup.py` (backup and restore of the whole data volume), `docs/RUNBOOK-UPGRADE.md`. Migration 1 is not atomic as a whole (it manages the scenarios rebuild's own transaction) but every step in it is idempotent; its failure leaves version 0 and the backup.
**Not done / unverified:** backup and restore handle one data directory (`FMEA_DATA_DIR`), not the scattered default locations of a non-container run; no restore drill on Windows; the CI step that upgrades a stored previous-release database file belongs to B-058 (here the old schema is built by the B-061 test fixture); old `.bak` files are not pruned.

### B-063 · Spend Ceiling on Every Scan Type `[x]` APPROVED 2026-11-23 — P1

**Why:** `core/budget.py` guards the PR check only; interactive multi-batch and deep scans show an estimate but have no limit, and the customer pays the provider directly. Design review G8. Brings forward the budget part of B-028 phase D.

**Scope:** per-scan USD ceiling (default from settings, lowerable per request) and a per-project daily ceiling, for pasted, GitHub, deep and PR scans; reaching it ends the scan with residual risk and a notice.

**Acceptance criteria:**
- [x] Every scan type stops within one in-flight call of its ceiling (tests with a fake model) — `tests/test_b063_spend_ceiling.py::test_a_scan_stops_within_one_call_of_its_ceiling`, `test_every_model_calling_entry_point_runs_under_a_ceiling` (scan, GitHub scan, remediation, fix proposal, business context; PR check keeps its own limit), `test_chat_pump_and_blocking_turn_run_under_the_turns_tracker`, `test_a_retry_does_not_start_once_the_ceiling_is_reached`, `test_replay_stops_at_the_same_call_as_the_recorded_run`
- [x] Reaching the ceiling returns the findings so far and lists what was not examined, not an error (test) — `tests/test_b063_spend_ceiling.py::test_a_scan_stopped_after_the_saboteur_returns_its_findings_unscored`, `test_a_scan_stopped_before_any_finding_is_a_result_not_an_error`, `test_the_pull_request_check_still_sees_the_budget_exception`
- [x] The daily project ceiling refuses a new scan with a plain message (test) — `tests/test_b063_spend_ceiling.py::test_the_daily_project_ceiling_refuses_a_new_scan_with_a_plain_message`, `test_scan_spend_is_added_to_the_day_and_capped_at_what_is_left`
- [x] Only administrators can raise the defaults (policy test) — `tests/test_b063_spend_ceiling.py::test_only_administrators_change_the_ceilings`

**Decided (engineer, 2026-12-05):** defaults USD 5.00 per scan, 1.00 per chat or fix request, 25.00 per project per day (settings `spend_ceiling_*_usd`; only administrators raise them via `PATCH /api/settings/spend`; a request may only lower its own ceiling with `max_spend_usd`); partial results approved as option A (stop at the stage boundary, unscored findings flagged `budget_stopped`, result carries `budget_reached`, `stages_not_run` and the not-examined manifest; a partial result is never saved to the registry, cache or learning memory); table `spend_log` approved, created idempotently in `memory/spend_log.py` (B-062 brings it into numbered migrations). Retries: `budget.check_before_call()` now runs before every attempt in `core/llm.py::_create`. Code: `core/budget.py`, `core/partial_result.py`, `workflows/fmea_pipeline.py` (`run_fmea` wrapper, `keep_partial`), `core/chat.py`, routers (B-063).
**Not done / unverified:** the daily ceiling is not applied to the pull-request check (it has its own per-check limit); the frontend does not yet show `budget_reached`, `stages_not_run` or `budget_stopped` findings (priority text 'Not scored' is shown as is); no live-model run.

---

### B-064 · Project Membership and Project-Scoped Access `[x]` APPROVED 2026-11-23 — P1 (ADR-027 amendment accepted 2026-12-05) — built 2026-12-05

**Why:** roles are organisation-wide; any user who may scan can read any project's findings and source, and ask for fixes on any scan id; a repository token reaches every repository of its owner. Several teams in one install would see each other's code. Design review G6; B-015 open point.

**Scope:** project membership (owner, member, viewer) on top of the organisation role; every project-scoped route checks it; allowed-repository list per token; admins see all.

**Acceptance criteria:**
- [x] A user who is not a member gets 404 on another project's scans, findings, sources, fixes and chat (policy matrix test) — `tests/test_b064_project_access.py::test_matrix_reads_a_non_member_gets_404_and_every_member_does_not` and `test_matrix_writes_non_members_get_404_viewers_403_members_and_admins_through` (every path-scoped route, as member, project viewer, non-member and administrator), `test_body_scoped_routes_hide_another_teams_project_and_keep_a_viewer_read_only`, `test_the_sarif_import_that_names_its_workspace_in_the_query_is_scoped_too`, `test_a_scan_job_is_visible_through_its_project_and_a_job_without_one_to_its_creator`, `test_every_route_in_the_policy_table_is_in_the_project_scope_table_and_vice_versa`
- [x] A scan of a repository outside the token's allowed list is refused (test) — `tests/test_b064_project_access.py::test_a_scan_of_a_repository_outside_a_ci_tokens_list_is_refused` (CI token), `test_a_stored_token_with_a_repository_list_is_not_used_for_another_repository` and `test_the_preview_route_refuses_a_repository_outside_the_stored_tokens_list` (stored repository token)`
- [x] Existing installs migrate with every user a member of every existing project (test), so nothing disappears on upgrade — `tests/test_b064_project_access.py::test_existing_installs_migrate_with_every_user_a_member_of_every_project_and_workspaces_linked`
- [x] Engineer decisions (2026-12-05, ADR-027 amendment accepted): effective permission is the lower of organisation and project role — `test_effective_permission_is_the_lower_of_the_organisation_role_and_the_project_role`; new users see nothing until added, risk managers and viewers only their own projects — `test_a_new_user_sees_nothing_until_added_and_risk_managers_and_viewers_see_only_their_projects`; lists filtered — `test_lists_are_filtered_to_the_persons_projects`, `test_a_new_portfolio_with_no_project_is_listed_for_everyone_until_it_has_projects`; project-less workspace for its creator and administrators — `test_a_project_less_workspace_is_visible_to_its_creator_and_administrators_only`; owners manage members, audited, last owner kept — `test_owners_and_administrators_manage_members_and_it_is_audited`, `test_a_project_keeps_its_last_owner_unless_an_administrator_removes_them`; portfolio delete — `test_deleting_a_portfolio_needs_every_project_in_it`; PR check for another team's repository — `test_a_pull_request_check_for_another_teams_repository_is_not_found_for_a_person`

**Built (2026-12-05):** migration 5 (`project_members`, `workspaces.project_id` and `created_by`, `api_tokens.scope_repos`); `core/access.py`, `memory/project_members.py`, `api/routers/members.py` (`GET/PUT/DELETE /api/projects/{id}/members`); `PROJECT_SCOPE` and central checks in `api/policy.py`; body-scoped checks in the scan, GitHub scan, workspace, remediation, scoring, chat and PR-check routes; CI token and stored-credential repository lists (`core/auth.py`, `core/repo_credentials.py`, `core/github_fetcher.py`); `GET /api/scans/{id}` and friends check through the project. Existing tests that created a user after the project now add the user to it (`tests/membership.py`): `test_auth.py`, `test_b080_phase2b.py`, `test_finding_lifecycle.py`, `test_pr_check.py`. `docs/THREAT-MODEL.md` TB-9 and `docs/CUSTOMER-DATA-FLOW.md` now describe membership instead of "access is by role, not by project".
**Not done / unverified:** no membership screen or token/credential list editing in the UI (the engineer will decide whether it becomes an item); no browser check; the upgrade of a real database copy (the test builds a pre-membership database with the migrations as released); existing sessions need no sign-out.

---

### B-065 · System Threat Model and Customer Data-Flow Statement `[ ]` APPROVED 2026-11-23 — P1

**Why:** the product reads hostile input by design, but the handling is spread over ADR-014, 017, 024 and 033; model-derived finding names enter prompts unsanitised (B-031 note); buyers will ask "where does my code go" before a pilot. Design review G11.

**Scope:** one threat model in `docs/` (trust boundaries: scanned code, README, SARIF uploads, model output, pull-request authors, CI tokens, identity provider) with the control and test for each; sanitise model-derived text before it re-enters a prompt; a one-page data-flow and security statement for customers.

**Acceptance criteria:**
- [x] Each boundary in the document names its control and at least one test that exercises it — `docs/THREAT-MODEL.md` (16 boundaries); `tests/test_b065_threat_model.py::test_each_boundary_names_a_control_with_a_citation_or_code_path_and_at_least_one_test`, `::test_every_citation_points_at_code_that_still_holds_the_quoted_text_near_the_cited_line`, `::test_every_named_test_exists`
- [x] A finding name containing prompt instructions reaches later prompts only inside an untrusted-data block (test) — `tests/test_b065_model_text_in_prompts.py` (12 prompt routes)
- [ ] The customer statement matches the code (engineer review) and the landing page claims nothing beyond it — `docs/CUSTOMER-DATA-FLOW.md` is written and every claim in it is tied to a cited line and a test; landing page corrected 2026-12-05 (L2, L5 in section 5 of the statement); **open:** the engineer's review of the statement and the page

---

### B-066 · Move JSON State into the Database `[ ]` APPROVED 2026-11-23 — P2

**Why:** the analysis cache, learning memory and non-secret settings are whole-file JSON read-modify-write stores; concurrent scans can lose updates, a crash can truncate a file, backup covers two stores, and workspace directories are keyed by slugged names (`core/workspace.py::_slugify`). Design review G4.

**Scope:** tables keyed by workspace id for cache and learning memory; settings in the database (keys stay encrypted); one-time import of existing JSON files.

**Acceptance criteria:**
- [ ] Two concurrent scans of different projects both keep their cache and learning updates (test)
- [ ] Two projects with the same names in different portfolios do not share cache or memory (test)
- [ ] Existing JSON files are imported once and the app runs with them removed (test)

---

### B-067 · Operator Observability and Diagnostic Bundle `[x]` APPROVED 2026-11-23 — P2 — built 2026-12-06 with B-098 phase 3

**Why:** on a customer install the vendor has no visibility, and the admin has none either beyond product telemetry; the likely first incident (a provider key failing every PR check) would be found by users. Design review G7.

**Scope:** structured JSON logs with run id; an admin-only operations page (recent failures, provider and key status, queue depth, retention runs); optional metrics endpoint; a downloadable diagnostic bundle with secrets and code removed.

**Acceptance criteria:**
- [x] Every scan failure is logged once with run id, project, stage and error code, without code or keys (test) — `tests/test_b067_ops_and_agent_view.py::test_every_scan_failure_is_logged_once_with_run_id_project_stage_and_code_and_nothing_secret`
- [x] The operations page shows the last failures and provider status to admins only (policy test) — `tests/test_b067_ops_and_agent_view.py::test_the_operations_summary_shows_failures_providers_queue_and_retention_to_administrators_only` (administrators only: 403 for security engineers, developers, risk managers, viewers; the route matrix tests cover it too); UI: `frontend/src/__tests__/OperationsPage.test.jsx`
- [x] The diagnostic bundle contains no key, token or source text (test with planted secrets) — `tests/test_b067_ops_and_agent_view.py::test_the_diagnostic_bundle_holds_no_key_token_source_or_finding_text` (planted secrets)


**Built (2026-12-06):** `core/logs.py` (`FMEA_LOG_JSON=1` for JSON lines; `scan_failed`: one record per failed scan job with job, run, project, stage, error code, exception class and our own source line, never the exception text), `core/ops.py` (failures, provider status without keys, queue depth, last retention run, and the bundle built from a list of what to include), `api/routers/ops.py` (`GET /api/ops/summary`, `GET /api/ops/bundle`, permission `settings` = administrators), `frontend/src/pages/OperationsPage.jsx`. The optional metrics endpoint is not built.
---

### B-068 · Outcome Signal from Human Decisions; Triage-Acceptance Metric `[x]` BUILT 2026-12-06 (ADR-046 accepted) — APPROVED 2026-11-23 — P2 (metric part P1 for pilots), *ADR first (extends ADR-005)*

**Why:** learning memory counts the system's own output (`memory/learning_memory.py`); human decisions in `finding_events`, `adjustments` and `audit_events` are never read back. The pilot's success metric, the share of findings accepted as real, cannot be computed in the product. Design review G9; Layer 1 of the System of Context target.

**Scope:** ADR; outcome events derived from existing decisions (signal, source human / automated / self, confidence); per-project triage acceptance and fix acceptance on the Overview; learning memory weighted by outcome only after the ADR is accepted.

**Acceptance criteria:**
- [x] ADR accepted (ADR-046, engineer 2026-12-06; ADR-019 amended)
- [x] Confirm fixed, Still present, state changes, adjustments and fix decisions each produce one outcome event with the actor (tests: `test_confirm_fixed_still_present_accepted_dismissed_and_reopened_each_produce_one_event_with_the_actor`, `test_an_adjustment_is_a_score_signal_against_the_score_the_actuary_gave`, `test_a_fix_decision_is_an_event_of_the_remediation_agent_with_the_person`, `test_a_chat_proposal_applied_or_dismissed_is_an_event_and_a_failed_apply_takes_its_event_back`)
- [x] The Overview shows triage acceptance and fix acceptance for the project, matching a hand count on a fixture (tests: `test_the_projects_acceptance_matches_a_hand_count_with_the_latest_decision_per_finding`, `test_below_five_decided_findings_there_is_no_percentage`, frontend `Outcomes.test.jsx` "The Overview outcome numbers")

**Built (2026-12-06):** `outcome_events` (migration 11), written where each decision is already recorded; the `dismissed` state ("Not a real finding", reopen to confirmed) with the findings list hiding it behind "Show dismissed"; `GET /api/projects/{id}/outcomes` (members) and `GET /api/outcomes/by-agent` (administrators and security leads); acceptance per agent version on the Agent performance page. Engineer's answers: no backfill (counts start the day it ships; agent numbers come from B-046/B-098 eval runs), no learning-memory weighting, the metric measures agents not people (no per-person view). Not done: the Overview's findings count and the navigation counts still include dismissed findings (only the findings list hides them).

---

### B-069 · Remove the Legacy Streamlit App from What Ships `[ ]` APPROVED 2026-11-23 — P2

**Why:** `dashboard.py` (1,389 lines, 9 uses of `unsafe_allow_html`, not reviewed for injection) and `app.py` are superseded by the React app, but `streamlit` is still in `requirements.txt` and installed in the image. Design review G12.

**Scope:** delete the Streamlit app and its dependency (or move them to an optional extra), after the engineer confirms nothing uses them.

**Acceptance criteria:**
- [ ] `streamlit` is not installed in the image (test on the built image's package list)
- [ ] Full test suite green

---

### B-070 · Explicit Timeout and Retry Policy on Every Model Call `[x]` APPROVED 2026-12-02 — P1 — built 2026-12-05

**Why:** the main model client is built with the OpenAI SDK defaults (`core/llm.py`); the code sets no timeout or retry policy of its own (only the key check in `core/providers.py` does). One transient provider error late in a scan, after minutes of paid work, fails the whole scan. Found while analysing the 2026-12-02 scan failures; reliability review with the engineer.

**Scope:** one place that sets timeout, a bounded number of retries with backoff and jitter for rate-limit, timeout, connection and 5xx errors, and a clear final error naming the stage; retries counted in telemetry and in the spend tracker; no retry for authentication, content-policy or budget errors.

**Acceptance criteria:**
- [x] A fake model failing twice with a transient error and then succeeding completes the stage (test) — `tests/test_b070_retry_policy.py::test_two_transient_failures_then_success`
- [x] A fake model that always fails raises one error after the configured attempts, naming the stage (test) — `tests/test_b070_retry_policy.py::test_always_failing_raises_one_error_naming_stage_after_attempts`
- [x] Authentication, provider-block and budget errors are not retried (test) — `tests/test_b070_retry_policy.py::test_non_transient_errors_are_not_retried, test_provider_block_and_budget_are_not_retried`
- [x] Every retry appears in telemetry and in the scan's spend (test) — `tests/test_b070_retry_policy.py::test_retries_appear_in_telemetry_and_in_scan_calls`
- [x] Added with the anchor (2026-12-05): fault injection (ADR-036 point 9) and a replay miss never swallowed — `test_replay_miss_is_not_retried`, `test_replay_miss_through_the_real_agent_and_pipeline_fails_naming_the_stage`. Code: `core/llm.py`, `core/llm_replay.py`, `core/telemetry.py` (B-070).
- [x] **Defaults, engineer-confirmed 2026-12-05:** 300 s timeout per request (`FMEA_LLM_TIMEOUT_S`), 4 attempts (`FMEA_LLM_MAX_ATTEMPTS`), 2 s base backoff doubling with jitter (`FMEA_LLM_BACKOFF_S`); revisit with real timings from the B-059 proof run.

---

### B-071 · Scan Stage Checkpoints and Resume `[x]` APPROVED 2026-12-02 — P1, *ADR first* — built 2026-12-06

**Why:** a scan keeps every stage's output in memory and writes to the database only at the end (`workflows/fmea_pipeline.py`). A failure after surveyor and saboteur loses that paid work: the 2026-12-02 scan that was cut off lost 833 s of surveyor and saboteur output (telemetry run `db31dde4`). B-060 as approved records the failure but does not resume.

**Scope:** ADR (run state kept apart from committed results; resume only on identical inputs; what is kept and for how long); a job-scoped table of stage outputs keyed by job, stage, batch or chunk, and a hash of the inputs (code fingerprint, model, scope, locked scenarios, discovery mode); the pipeline skips a stage whose output exists; per-finding checkpoints only where the loop is per finding (SRE); the scenario registry is written only at the end; the job records "resumed from stage X, attempt N". Single model calls (the saboteur's list) are not checkpointed item by item.

**Acceptance criteria:**
- [x] ADR accepted — ADR-043 accepted by the engineer 2026-12-06 (answers recorded in the ADR)
- [x] A scan failed after surveyor and during saboteur resumes: surveyor is not called again; saboteur runs again (test with a fake model and call counts) — `tests/test_b071_checkpoints.py::test_a_scan_failed_during_the_saboteur_resumes_without_calling_the_surveyor_again`
- [x] A resumed scan whose code, model, scope or locked scenarios changed starts from the beginning (test) — `tests/test_b071_checkpoints.py::test_a_resumed_scan_whose_inputs_changed_starts_from_the_beginning` (model, scope, code, locked scenarios)
- [x] A resumed scan that finishes gives the same findings as an uninterrupted run on a deterministic fake model (test) — `tests/test_b071_checkpoints.py::test_a_resumed_scan_gives_the_findings_of_an_uninterrupted_run`
- [x] Resuming twice does not duplicate findings or scan rows (test) — `tests/test_b071_checkpoints.py::test_resuming_twice_does_not_duplicate_findings_or_scan_rows`
- [x] The scenario registry and lifecycle are unchanged until the final commit (test) — `tests/test_b071_checkpoints.py::test_the_registry_and_lifecycle_are_unchanged_until_the_final_commit`
- [x] Stage outputs are removed after the retention period and with the source (test) — `tests/test_b071_checkpoints.py::test_stage_outputs_are_removed_when_the_scan_completes_and_after_retention_with_the_source`

**Built (2026-12-06):** `core/checkpoints.py` (`begin`, `resumable`), table `scan_checkpoints` and job fields `attempt`, `resumed_from_stage`, `run_json` (migration 6), `memory/scan_jobs.py` (checkpoint and run storage), `core/scan_jobs.py::resume`, `api/scan_body.py` (the job body from plain values), `POST /api/scans/{id}/resume`, and `resumable`, `attempt`, `resumed_from_stage` on `GET /api/scans/{id}`. Units: paths, surveyor, saboteur and controls per batch, root cause, actuary and validator per chunk, SRE per finding, crypto and the judge as one. A stage is checkpointed by wrapping its call in `checkpoints.resumable(stage, key, compute, type)`, and the stage must be in `partial_result.STAGES` (lane N's linker is wrapped the same way). Manual resume only; cancelled jobs resume; a fresh scan ceiling per attempt, cost summed. Not built: a resume button in the UI (B-095), continuing budget-stopped scans.

---

### B-072 · In-Run Divergence Checks on Each Agent's Output `[x]` APPROVED 2026-12-02 — P2 — built 2026-12-06 with B-098 phase 1 (ADR-045)

**Why:** drift is compared once, after a run, on aggregate evaluation scores (`memory/eval_store.py`); `agent_span` records time and tokens per agent (`core/telemetry.py`) but nothing is checked as a stage finishes, and nothing shows a running scan's stages. Whether an agent is diverging (invalid or repaired output, truncated, invented citations, far more or fewer findings than usual) is found only afterwards, if at all. Reliability review with the engineer.

**Scope:** after each stage, cheap checks: output valid against its schema and how much coercion was needed (`core/llm_coercion.py`), response truncated, finding count against the project's history, cited lines exist in the scanned code, tokens and duration against the baseline for that stage and model; results recorded per stage on the job and shown on the scan's progress and in B-067's operations page as warnings, never as failures; thresholds in settings.

**Acceptance criteria:**
- [x] A fake model returning invalid JSON that needs repair records a warning on its stage (test) — `tests/test_b098_agent_trace.py::test_a_reply_that_needs_repair_and_one_that_is_cut_short_each_record_a_warning_on_their_stage`
- [x] A truncated response records a warning (test) — `tests/test_b098_agent_trace.py::test_a_reply_that_needs_repair_and_one_that_is_cut_short_each_record_a_warning_on_their_stage`
- [x] A finding citing a line outside the file records a warning (test) — `tests/test_b098_agent_trace.py::test_a_finding_citing_a_line_beyond_the_end_of_its_file_records_a_warning`
- [x] A stage whose duration or tokens exceed the baseline by the set factor records a warning (test) — `tests/test_b098_agent_trace.py::test_a_stage_far_above_its_baseline_in_time_or_tokens_records_a_warning` (and `test_a_finding_count_far_from_the_projects_history_records_a_warning`)
- [x] The warnings appear on the job and in the progress stream; a scan with warnings still completes (test) — `tests/test_b098_agent_trace.py::test_a_job_shows_its_warnings_on_the_job_and_in_the_progress_stream_and_still_completes`


**Built (2026-12-06):** the checks run when a stage closes, from the same trace record as B-098 phase 1 (`core/trace.py::_warn_about`, `check_citations`), as events of kind `warning`; thresholds in settings (`trace_baseline_factor`); on the job (`GET /api/scans/{id}` `warnings`), as `stage_warning` events on the progress stream, and on the scan page. B-067's operations page will show them when it is built.
---

### B-073 · Model-Call Record and Replay for Development and Tests `[ ]` APPROVED 2026-12-04 — P1, *ADR first; [ADR-036](decisions/ADR-036-model-call-record-and-replay.md) Accepted 2026-12-04, ready to build*

**Why:** developing the scan pipeline (parallel batches, retries, checkpoints, the pull-request path) needs many full scans of a large repository. The 2026-12-02 scan took about 25 minutes and its four recorded stages cost about USD 0.69 (telemetry run `04341c2c`); the main cost of each development run is the wait, plus model output that differs from run to run, so results cannot be compared. Nothing records or replays model calls today; `benchmarks/run.py` stores final findings only.

**Scope:** ADR (options: record and replay at `call_llm`, a hand-written fake model, an HTTP-level recorder, live calls on a small model); a mode setting (live, record, replay); recordings keyed by a hash of model, prompt, token limit and reasoning settings, never by call order, so parallel batches replay correctly; a recording stores the reply, token usage, finish reason and the original duration, not the prompt (it contains the scanned code); in replay a missing recording is an error naming the stage, never a silent live call; replayed duration is simulated at a configurable scale so timing and parallelism work can be measured; one pinned repository (commit SHA) with a stored snapshot and one recorded scan; the ADR decides whether chat calls and embeddings are covered.

**Acceptance criteria:**
- [x] ADR accepted (ADR-036, 2026-12-04)
- [x] Replaying the recorded scan makes zero network calls and gives the same findings as the recorded run (test with the network blocked) — `tests/test_b073_record_replay.py::test_replay_same_output_network_blocked`
- [x] A changed prompt in replay mode fails with an error naming the stage and makes no live call (test) — `tests/test_b073_record_replay.py::test_changed_prompt_fails_naming_stage`
- [x] Replay is correct with calls issued in a different order and in parallel (test) — `tests/test_b073_record_replay.py::test_replay_order_and_parallel_independent`
- [x] Token usage and spend of a replayed scan equal the recorded run (test) — `tests/test_b073_record_replay.py::test_usage_and_spend_equal`
- [x] With simulated latency set, the replay's duration follows the recorded durations at the chosen scale (test) — `tests/test_b073_record_replay.py::test_replay_duration_follows_scale`
- [x] A recording file contains no API key, no prompt text and no source code (test with planted secrets) — `tests/test_b073_record_replay.py::test_recording_has_no_secret_prompt_or_key`
- [ ] **Still open (needs a person with live keys, ADR-036 point 8):** make the one paid recording of `FiloSottile/age` at the pinned SHA (`benchmarks/recordings/PINNED.json`, fetched by `scripts/fetch_pinned_repo.py`, test `test_fetch_pinned_repo_uses_pinned_sha`) and check the SHA against `scan_sources`. The criteria above are proven on recordings made through record mode against a fake provider. Code: `core/llm_replay.py`, hook in `core/llm.py::_create` (B-073). Fault injection (ADR point 9) is left to B-070.

---

### B-074 · Parallel Batches Within Each Scan Stage `[x]` APPROVED 2026-12-02 — P1 — built 2026-12-06

**Why:** surveyor, saboteur and controls loop over the code batches one at a time (`workflows/fmea_pipeline.py`); each batch call depends only on its own code and shared read-only inputs, so a stage takes the sum of its batches. Telemetry for the 2026-12-02 scan: 210 s, 588 s and 585 s for those three stages. Model output speed is about 70 tokens per second in all three, so time follows output size.

**Scope:** the batch calls of a stage run together under a concurrency limit (setting, default 3 to 4), results collected in batch order so merging is unchanged; the scan's usage counters and spend tracker work across the worker threads (`contextvars.copy_context()`, see `core/llm.py`); the chunk loops of root cause, actuary and validator may follow if measured to matter. The stage order and the merge steps stay sequential.

**Acceptance criteria:**
- [x] With a fake model of fixed latency and 5 batches, a stage takes no more than 1.3 times the slowest batch (test) — `tests/test_b074_parallel_batches.py::test_five_batches_take_no_more_than_1_3_times_the_slowest` (limit set to 5; the default limit of 3 takes two rounds)
- [x] Findings, order and scores are identical to the sequential run on the recorded scan (B-073 replay, or a deterministic fake model) — `tests/test_b074_parallel_batches.py::test_findings_order_and_scores_equal_the_sequential_run` and `test_results_come_back_in_batch_order_whatever_finishes_first` (deterministic fake pipeline; the real recorded scan is not yet available)
- [x] The number of calls in flight never exceeds the limit (test) — `tests/test_b074_parallel_batches.py::test_calls_in_flight_never_exceed_the_limit`
- [x] Call counts, tokens and spend equal the sequential run (test) — `tests/test_b074_parallel_batches.py::test_call_counts_tokens_and_spend_equal_the_sequential_run`
- [x] With a spend ceiling, the overshoot is at most the concurrency limit in calls (test) — `tests/test_b074_parallel_batches.py::test_with_a_spend_ceiling_the_overshoot_is_at_most_the_limit_in_calls`
- [x] A transient error in one batch is retried (B-070) without repeating the finished batches (test) — `tests/test_b074_parallel_batches.py::test_a_transient_error_in_one_batch_retries_only_that_call`

**Built (2026-12-06):** `core/parallel.py` (`ordered_map`, `FMEA_BATCH_CONCURRENCY`, default 3, 1 = sequential) used in the surveyor, saboteur and controls stages of `workflows/fmea_pipeline.py`. Measured on a fixture: 5 batches of 0.4 s, 2.00 s sequential, 0.40 s parallel. The root-cause, actuary and validator chunk loops stay sequential (not measured to matter).

---

### B-075 · Pull-Request Fast Path with a Wall-Clock Budget `[ ]` APPROVED 2026-12-02 — P1

**Why:** a check that runs for 20 minutes will not be used in CI. The pull-request check has a spend limit only (`core/pr_check.py`) and runs the full pipeline on the whole checkout.

**Scope:** a time budget per check (setting) that stops starting new model calls when reached and returns what is finished, saying what was not examined; the fast path examines the changed files and their direct dependents (using `core/code_index.py` or the component map, to be chosen in the item), runs surveyor and saboteur, and skips controls, root cause, SRE and validator; the full scan on the main branch (scheduled or on merge) keeps the full detail; the comment says which depth ran.

**Acceptance criteria:**
- [x] With the time budget reached, the check returns a verdict on what was examined and names what was not (test with a fake slow model) — `tests/test_b075_pr_fast_path.py::test_with_the_time_budget_reached_the_check_names_what_was_examined_and_what_was_not` (a fake slow model on a fake clock), `test_a_deterministic_finding_still_fails_the_check_when_the_time_budget_is_reached`, `test_the_deadline_stops_new_calls_only_and_a_spend_stop_still_says_money`
- [x] A change to one file examines that file and its direct dependents only (test on a fixture repository) — `tests/test_b075_pr_fast_path.py::test_a_change_to_one_file_examines_that_file_and_its_direct_dependents_only`
- [x] The fast path makes no controls, root-cause, SRE or validator calls (test with call counts) — `tests/test_b075_pr_fast_path.py::test_the_fast_path_makes_no_controls_root_cause_sre_or_validator_calls`
- [x] The comment states the depth and what was skipped (test) — `tests/test_b075_pr_fast_path.py::test_the_comment_states_the_depth_and_what_was_skipped`
- [ ] On the recorded repository with a one-file change, the check finishes within **120 s** (budget agreed with the engineer 2026-12-06; measured with B-073 simulated latency; pending the B-073 recording of the pinned reference repository, B-059 session)

**Built (2026-12-06), criterion 5 still open:** `run_fmea(depth="fast")` (surveyor, saboteur and actuary; placeholders for controls, root cause, the crypto model stage, remediation, validation, judge and linker), `core/pr_scope.py` (direct dependents from `core/code_index.py` call edges, at most 20, within the files the check fetched), the time budget (`Tracker` deadline in `core/budget.py`: no model call starts after it; per-project `time_budget_s`, migration 8; a request may lower it), `POST /api/pr-check` fields `depth` (default `fast`) and `time_budget_s`, and the comment's depth line and "Not examined by the model pass" list. The verdict rule and the B-093 floor and tripwire are unchanged. **Criterion 5 (the recorded repository, one-file change, the agreed number) is not proven:** the paid B-073 recording of the pinned repository does not exist yet, so it needs that recording and the engineer's number.

---

### B-076 · Incremental Scans: Reuse Stage Output of Unchanged Batches `[ ]` APPROVED 2026-12-02 — P2, *ADR first*

**Why:** a rescan after a small change repeats the surveyor and saboteur work for every unchanged batch. The stage outputs saved for resume (B-071) can serve as a cache keyed by the hash of each batch's input. Risk: a change in one file can alter findings in files that did not change.

**Scope:** ADR (cache key, dependency-aware invalidation, when to force a full scan); a batch whose code, settings and locked scenarios are unchanged reuses its stored output; a changed file invalidates its batch and the batches holding files that depend on it; a scheduled full scan bounds how stale reused output can get.

**Acceptance criteria:**
- [ ] ADR accepted
- [ ] A rescan with one changed file calls the model only for the batches that hold it or depend on it (test with call counts)
- [ ] On a fixture where one change affects another file's finding, the incremental result equals the full scan's (test)
- [ ] Changing the model, scope or locked scenarios reuses nothing (test)
- [ ] The result shows which batches were reused (test)

---

### B-077 · Cut Model Output per Stage: Terse Formats and a Faster Model for Mechanical Stages `[ ]` APPROVED 2026-12-02 — P2, *ADR first*

**Why:** stage time follows output tokens (about 70 per second): controls wrote 41k tokens in 585 s, saboteur 42k in 588 s. Smaller models write faster and mechanical stages (controls, root cause, validator) may not need the largest model. The risk is lower quality, so it is measured, not assumed.

**Scope:** ADR (which stages, which models, the quality bar); output formats trimmed to the fields the next stage and the UI use; a model setting per stage with the current model as default; measured on the benchmark (B-046) and the recorded scan.

**Acceptance criteria:**
- [ ] ADR accepted
- [ ] Output tokens of the changed stages fall by the target set in the ADR (measured on the recorded repository)
- [ ] The benchmark score is not worse than the baseline by more than the margin set in the ADR (benchmark run)
- [ ] With no per-stage model set, behaviour is unchanged (test)

---

### B-078 · Show Findings as Each Batch Finishes `[ ]` APPROVED 2026-12-02 — P2

**Why:** even a faster scan is a wait; the first findings exist after the first batches finish but are shown only at the end.

**Scope:** after each batch's saboteur result the progress stream sends the findings so far, marked as preliminary; the final result replaces them; no change to what is stored.

**Acceptance criteria:**
- [ ] The stream carries preliminary findings after the first batch finishes and before the scan ends (test with a fake model)
- [ ] The final result and what is stored are identical to a scan without preliminary events (test)
- [ ] Preliminary findings are marked as such in the UI (UI test)

---

### B-050 · Control Mapping as Data `[ ]` PROPOSED — P2

**Why:** Compliance alignment was claimed without an implementation (removed by B-044). Risk owners need findings mapped to the controls they report on.

**Scope:** control catalogues as data files (ISO 27001 Annex A, SOC 2, DORA, NIS2, PCI DSS where applicable); mapping from CWE and root-cause domain to controls; evidence export per control.

**Acceptance criteria:**
- [ ] Adding a catalogue needs only a data file (test)
- [ ] Each finding lists the controls it bears on, with the mapping rule shown
- [ ] Evidence export per control for a project
- [ ] Compliance wording in README and landing page only after this ships

---

## Shipped ✅

| # | Item | Key files |
|---|---|---|
| [x] | Multi-agent FMEA pipeline (saboteur → actuary → controls → sre → validator → registry → eval) | `workflows/fmea_pipeline.py` |
| [x] | SQLite persistence layer (workspaces, scans, scenarios, eval_history) | `memory/db.py` — ADR-001 |
| [x] | Scenario registry + semantic deduplication (embedding cosine ≥ 0.85) | `memory/scenario_registry.py` — ADR-003 |
| [x] | Deterministic results — locked S/O/D survive rescan; actuary short-circuit for known scores | `agents/actuary.py`, `agents/saboteur.py` |
| [x] | Auto-remediation agent (code diff + pytest stub + before/after RPN + in-memory apply) | `agents/remediator.py`, `core/models.py` |
| [x] | Four-level memory architecture (L1 workspace learning implemented) | `memory/workspace_store.py` — ADR-005 |
| [x] | Eval / LLM-as-judge pipeline | `agents/validator.py`, `agents/evaluator.py` |
| [x] | ADRs 001–014 accepted (015–022 proposed, see `docs/decisions/README.md`) | `docs/decisions/` |
| [x] | FastAPI API layer with SSE streaming (scan, remediation, github routers) | `api/main.py`, `api/routers/` — ADR-008 |
| [x] | GitHub-first scan flow — README fetched for business context, entire repo scanned | `api/routers/github.py`, `core/github_fetcher.py` |
| [x] | React + Vite + Tailwind frontend — 5 personas, 6 pages, scope-aware views | `frontend/` — ADR-007 |
| [x] | ScanPage 4-scenario state machine (no-selection / no-repo / repo-no-scan / has-scan) | `frontend/src/pages/ScanPage.jsx` |
| [x] | Dynamic workspace hierarchy — create portfolios and projects at runtime, persists on refresh | `frontend/src/App.jsx`, `frontend/src/components/HierarchyTree.jsx` |
| [x] | Scan history persistence — localStorage per project; project switch restores last scan | `frontend/src/App.jsx` |
| [x] | Rich failure scenario UI — attack chain, code evidence, validator confidence, S/O/D rationale, business context card | `frontend/src/pages/ScenariosPage.jsx`, `ScoringPage.jsx`, `MitigationsPage.jsx` |
| [x] | Cache transparency — ⚡/🔬 badge, registry lock badge, new-scenario count | `frontend/src/pages/ScanPage.jsx`, `DashboardPage.jsx` |
| [x] | Mock data removal — all pages use `liveRisks ?? []` with proper empty states | All page components |
| [x] | RemediationPage — mock fallback removed; real API call + proper empty state | `frontend/src/pages/RemediationPage.jsx` |
| [x] | Test suite — 34 tests passing (db, scenario_registry, remediator) | `tests/` |
| [x] | Scenario Lock/Unlock UI — lock badge, 🆕 new badge, Unlock & Rescan button | `ScanPage.jsx`, `ScenariosPage.jsx`, `api.js`, `App.jsx` |
| [x] | Expert Score Adjustment (B-001) — L2 memory loop closed; adjustments persist to DB and override locked S/O/D on rescan | `api/routers/scoring.py`, `memory/db.py`, `memory/scenario_registry.py`, `ScoringPage.jsx` |
| [x] | Workspace Business Tier (B-003) — Business Tier + User Type dropdowns in New Project form; values flow through to saboteur via workspace object | `HierarchyTree.jsx`, `App.jsx`, `ScanPage.jsx` |
| [x] | Multi-File Repository Context (B-005) — File selection right-rail panel; user picks which repo files to scan; backend filters before pipeline | `api/routers/github.py`, `frontend/src/pages/ScanPage.jsx`, `frontend/src/api.js` |
| [x] | Full Hierarchy Persistence (B-007) — portfolios/projects moved to SQLite; API-first with localStorage cache; one-time Option A migration of existing data | `memory/db.py`, `api/routers/workspace.py`, `frontend/src/App.jsx`, `frontend/src/api.js` — ADR-010 |
| [x] | Cost Per Run Tracking + Model Selector (B-021) — per-agent cost_usd via LiteLLM pricing; model selector in settings panel; CostPanel on dashboard | `core/costs.py`, `core/settings.py`, `api/routers/settings.py`, `Header.jsx`, `DashboardPage.jsx` |
| [x] | Multi-Provider Model Selection + User API Keys (B-022) — OpenAI + Mistral registry, per-provider keys in Settings, embeddings follow the provider | `core/providers.py`, `core/costs.py`, `core/llm.py`, `api/routers/settings.py`, `Header.jsx` — ADR-011 |
| [x] | User-Selectable Reasoning Level + Token Scaling (B-023) — Off/Low/Medium/High per model capability; evaluator cost uses active model rates | `core/reasoning.py`, `core/llm.py`, `api/routers/settings.py`, `Header.jsx` — ADR-012 |
| [x] | Adaptive Handling of Verbose / Truncated Model Output (B-024) — wide budget, continuation, JSON recovery, safe salvage | `core/llm.py` — ADR-013 |
| [x] | Results Chat (B-025) — persistent scan memory, streaming chat panel with code tools, model proposals the user applies or dismisses | `core/chat.py`, `core/llm.py`, `api/routers/chat.py`, `memory/db.py`, `ChatPanel.jsx`, `Markdown.jsx`, `App.jsx` — ADR-014 |
| [x] | Untrusted README hardening (B-027 phase 0) — stored XSS closed; README is sanitised and reaches models only as a labelled data block | `core/untrusted.py`, `ScenariosPage.jsx`, `api/routers/github.py` — ADR-017 |
| [x] | Mistral Large 4 reasoning levels corrected (B-037) — the API now rejects `reasoning_effort: "none"`; Large 4 offers low/medium/high, default low | `core/costs.py`, `core/reasoning.py`, `tests/test_reasoning.py`, `tests/test_providers.py` — ADR-012 |

---

## Shipped — item details ✅

### B-001 · Expert Score Adjustment — Close the L2 Memory Loop `[x]` DONE
**Why:** The Scoring page lets a security engineer propose RPN adjustments with justification. Those adjustments are currently local UI state only — never written back to the scenario registry. Without persistence, every rescan ignores human corrections.

**Scope:**
- `POST /api/scoring/adjustment` — persist `{workspace_id, failure_mode, new_s, new_o, new_d, justification}`
- `memory/db.py` — `adjustments` table; `save_adjustment()`, `get_adjustments(workspace_id)`
- `memory/scenario_registry.py` — apply approved adjustments when loading locked scenarios
- React ScoringPage — call the API on "Propose Adjustment"; show "✓ Saved to registry" confirmation

**Acceptance criteria:**
- [x] Adjustment persisted to DB on "Propose Adjustment" click
- [x] On next rescan for the same workspace, the adjusted S/O/D values are used as the locked baseline
- [x] Audit trail visible in ScoringPage shows saved adjustments with date

**ADR:** ADR-005 (Level 2 memory — closes the loop, updated 2026-06-20)

**Shipped:** 2026-06-20 — `api/routers/scoring.py`, `memory/db.py` (adjustments table), `memory/scenario_registry.py` (overlay), `frontend/src/pages/ScoringPage.jsx`, `tests/test_adjustments.py` (7 tests, all passing)

---

### B-003 · Workspace Business Tier — User Configurable `[x]` DONE
**Why:** `business_tier` and `user_type` are currently hardcoded to `'Tier 1'` and `'external_customers'` in ScanPage. These affect how the saboteur prioritises failure modes. They must come from the project definition.

**Scope:**
- "New Project" form — optional fields: Business Tier (Tier 1 / 2 / 3), User Type (external / internal / partner)
- Project object in localStorage hierarchy stores `businessTier` and `userType`
- `runGithubScan()` reads these from project when building the workspace object sent to the API

**Acceptance criteria:**
- [x] New project form has Business Tier and User Type dropdowns (optional, defaults to Tier 1 / external)
- [x] Selected values are stored with the project and survive page refresh
- [x] Workspace object sent to API reflects these values, not hardcoded strings

**Shipped:** 2026-06-20 — `frontend/src/components/HierarchyTree.jsx` (form dropdowns), `frontend/src/App.jsx` (addProject signature + project object), `frontend/src/pages/ScanPage.jsx` (reads from project, fallback defaults)

---

### B-005 · Multi-File Repository Context (File Selection) `[x]` DONE
**Why:** For large repos, scanning all files produces too much noise and hits LLM token limits. Users need to select the files or directories most relevant to their review.

**Scope:**
- `POST /api/github/preview` already returns file tree — wire it to the UI
- ScanPage: after repo URL is entered, show the file tree; user can select/deselect files
- "Scan Selected Files" button — passes selected paths to `streamGithubScan()`
- Default: top 30 files by extension relevance (current behaviour) with manual override

**Acceptance criteria:**
- [x] File tree appears after clicking "Select files" (preview load)
- [x] User can select/deselect individual files via checkboxes; grouped by directory
- [x] Only selected files are sent to the pipeline (`selected_files` in API request)
- [x] Default selection is pre-populated with code files (`.py`, `.ts`, `.go`, etc.)

**Implementation notes:**
- Right-rail `FilePanel` component renders in ScanPage's own flex layout (`flex h-full`); no App.jsx changes needed
- Quick-select buttons: All / Code / Clear
- "Select files" button appears in `repo-no-scan` and `has-scan` scenarios alongside existing scan buttons
- Backend: `selected_files: list[str] | None` field on `GithubScanRequest`; `None` = scan all (existing behaviour unchanged)
- Preview endpoint now returns all files (removed previous `[:50]` cap)

**Shipped:** 2026-06-21 — `api/routers/github.py` (selected_files filter + full preview), `frontend/src/api.js` (selectedFiles param), `frontend/src/pages/ScanPage.jsx` (FilePanel, loadPreview, flex layout)

---

### ~~B-006 · Eval Drift Detection Dashboard~~ — **Superseded by B-018**
**Why:** The LLM-as-judge eval runs on every scan and results are stored in `eval_history`. There is no UI to show whether model quality is improving, degrading, or drifting. The eval system is currently write-only.

**Scope:**
- React Dashboard page — "Eval Health" panel: sparkline of `overall_score` over last 20 scans
- Red flag if score drops > 0.1 in 3 consecutive scans
- Warning banner on ScanPage if latest eval score < 0.6
- `GET /api/eval/history/{ws_id}` → `get_eval_history()` from `memory/db.py`

**Acceptance criteria:**
- [ ] Eval health sparkline visible on Dashboard for the selected project
- [ ] Banner warning shown on Scan page when quality is degraded
- [ ] API endpoint returns eval history correctly ordered by timestamp

---

### B-007 · Full Hierarchy Persistence in SQLite (Replace localStorage) `[x]` DONE
**Why:** Portfolios and projects are stored in browser localStorage. This means the hierarchy is device-local, lost on clearing storage, and cannot be shared across team members. The DB already has a `workspaces` table; projects and portfolios should be rows, not localStorage keys.

**Scope:**
- `memory/db.py` — `portfolios`, `projects` tables; `create_portfolio`, `list_portfolios`, `delete_portfolio`, `create_project`, `update_project`, `delete_project`
- `api/routers/workspace.py` — 6 new endpoints: `GET/POST /api/portfolios`, `DELETE /api/portfolios/{id}`, `POST /api/portfolios/{id}/projects`, `PATCH /api/projects/{id}`, `DELETE /api/projects/{id}`
- `api/schemas.py` — `PortfolioIn`, `ProjectIn`, `ProjectPatch` models
- `frontend/src/api.js` — `listPortfolios`, `createPortfolio`, `deletePortfolio`, `createProject`, `updateProject`, `deleteProject` + camelCase mappers
- `frontend/src/App.jsx` — bootstrap effect (API-first, localStorage as cache); async `addPortfolio`/`addProject`/`updateProjectRepo`; one-time Option A migration (remap scanHistory keys)
- `tests/test_hierarchy.py` — 6 tests covering all ACs
- `docs/decisions/ADR-010-hierarchy-persistence.md` — new ADR

**Migration strategy (Option A):** On first load after upgrade, if API is empty but localStorage has old hierarchy, sequential POST of each portfolio/project to API, scanHistory rekeyed to new integer IDs, old hierarchy key cleared, selection reset to empty.

**Acceptance criteria:**
- [ ] Creating a portfolio/project writes to SQLite, not just localStorage
- [ ] Hierarchy loads from API on page load (localStorage used only as a cache/fallback)
- [ ] Two browser tabs see the same hierarchy
- [x] All 7 `tests/test_hierarchy.py` tests pass
- [x] Existing test suite (48 tests total) still passes

**ADR:** ADR-010

**Shipped:** 2026-06-21 — `memory/db.py` (portfolios/projects tables + CRUD), `api/schemas.py` (PortfolioIn/ProjectIn/ProjectPatch), `api/routers/workspace.py` (6 new endpoints), `frontend/src/api.js` (6 new functions + camelCase mappers), `frontend/src/App.jsx` (bootstrap effect, async mutations, Option A migration with StrictMode guard), `tests/test_hierarchy.py` (7 tests), `docs/decisions/ADR-010-hierarchy-persistence.md`

---

### B-018 · Observability — Latency, Quality & System Health `[x]` DONE

**Why:** The platform is currently a black box at runtime. There is no visibility into how long each agent takes, whether scan quality is degrading, which components fail most, or how the SSE stream behaves under load. Without this, every production incident is a guessing game. Observability is the foundation that makes all other improvement loops (B-020, B-021) meaningful.

**Areas to instrument:**

| Signal | What to measure | Why it matters |
|---|---|---|
| **Scan latency** | End-to-end wall time; per-agent duration (saboteur / actuary / controls / SRE / validator / registry / eval) | Identify bottlenecks; detect regressions after prompt or model changes |
| **LLM call latency** | Time-to-first-token, total response time, retries per call | Catch rate-limit degradation; flag models responding slowly |
| **Validator quality score** | `overall_score` per scan (already in `eval_history`); trend over last 20 scans | Detect silent quality drift before it affects users |
| **Cache efficiency** | Cache hit rate per workspace; stale-cache age distribution | Low hit rate → expensive re-scans; very high hit rate → may be stale |
| **Scenario confidence distribution** | p10/p50/p90 of `confidence` across all scenarios in a scan | Shift in distribution signals prompt quality change |
| **Error rate** | Agent exception count; SSE stream drops; scan failure rate | Reliability baseline |
| **API latency** | p50/p95 of FastAPI endpoint response times | UX impact visibility |
| **SSE stream health** | Events-per-second during active scan; client disconnect events | Detect mid-scan dropouts |
| **Registry deduplication rate** | % of new scenarios matched against existing registry (cosine ≥ 0.85) | Very high → stagnant scan; very low → noisy prompt |
| **RPN drift** | Mean RPN per workspace across consecutive scans | Flag unexpected risk score inflation or deflation |

**Scope:**
- `core/telemetry.py` — lightweight structured logger: `record_event(type, payload, scan_id)` writing to `telemetry` table in SQLite
- `memory/db.py` — `telemetry` table: `(id, scan_id, event_type, agent, duration_ms, value, ts)`
- Instrument each agent in `fmea_pipeline.py` with `time.perf_counter()` start/end; log to telemetry on completion
- `api/routers/telemetry.py` — `GET /api/telemetry/{workspace_id}?last_n=20` aggregates: avg latency per agent, quality trend, cache hit rate, error count
- React Dashboard page — new "System Health" panel:
  - Agent latency bar chart (last scan breakdown: saboteur/actuary/SRE/validator)
  - Quality trend sparkline (eval score over last 20 scans — extends B-006)
  - Cache hit rate gauge
  - Error rate indicator (green / amber / red)
  - Scenario confidence distribution (p10/p50/p90)
- Header component — amber warning badge if last eval score < 0.6 or error rate > 10%

**Acceptance criteria:**
- [x] Every scan writes per-agent duration to `telemetry` table
- [x] `GET /api/telemetry/{ws_id}` returns correctly aggregated latency, quality, cache, and error metrics
- [x] Dashboard Health panel shows agent latency breakdown for the last scan
- [x] Quality trend sparkline covers last 20 scans and highlights drops in 3 consecutive scans
- [ ] Header warning badge appears when quality is degraded *(deferred — requires workspaceId in App state)*
- [x] All telemetry writes are non-blocking (failures silently logged, never crash the scan pipeline)

**ADR:** ADR-009

**Note:** This item overlaps with B-006 (Eval Drift Dashboard). B-006 should be folded into B-018 and closed. The `eval_history` data B-006 depended on is already available — this item expands the surface.

---

### B-021 · Cost Per Run Tracking + Model Selector `[x]` DONE

**Why:** Each scan makes multiple LLM calls across 7 agents. Token usage is currently invisible — there is no way to know the cost of a single scan, which agent spends the most tokens, or how costs change as repositories grow. Without this, cost attribution and budgeting are impossible. Additionally, the active model is hardcoded via env var with no way for developers to switch it at runtime. Model selection and cost tracking are coupled: you can only show accurate costs if you know which model is running.

**Design note — SRE verbosity:** SRE is the only agent at `max_tokens=8192`, called 7× per scan. It is the dominant cost driver (hypothesis). B-021 will confirm this empirically via the per-agent cost breakdown. No SRE prompt changes in this item — instrument first, optimise with data.

**Scope:**

*Infrastructure*
- `core/costs.py` (NEW) — `AVAILABLE_MODELS` dict: GPT-5.1, GPT-4o, GPT-4o-mini with $/1M prompt + completion rates; `compute_cost(model, prompt_tok, completion_tok) → float`
- `core/settings.py` (NEW) — JSON-backed key-value store (`core/settings.json`); `get_setting(key)` / `set_setting(key, value)`; default `active_model = "gpt-5.1"`
- `core/llm.py` — `_get_model()` reads from settings (falls back to `OPENAI_MODEL` env var); `get_model_name()` exposes it; `call_llm()` uses the live setting
- `core/telemetry.py` — store active model in `_ctx` at `set_scan_context()`; pass model to `_record()`; compute and pass `cost_usd` via `compute_cost()`
- `memory/db.py` — idempotent `ALTER TABLE telemetry ADD COLUMN cost_usd REAL DEFAULT 0`; add `cost_usd` param to `save_telemetry_span()`; extend `get_telemetry_summary()` → `cost_summary` block

*API*
- `api/routers/settings.py` (NEW) — `GET /api/settings/models` (list with prices), `GET /api/settings/model` (active), `PATCH /api/settings/model` (switch)
- `api/main.py` — include settings router
- `api/schemas.py` — `ModelPatch` schema

*Frontend*
- `frontend/src/api.js` — `getModels()`, `getActiveModel()`, `setActiveModel(modelId)`
- `frontend/src/components/Header.jsx` — model selector added to existing settings panel: dropdown showing model name + price tier; saves to API on change
- `frontend/src/pages/DashboardPage.jsx` — `CostPanel` component: last scan $, per-agent cost bar chart, cost trend sparkline (last 20 scans), projected monthly $

*Tests*
- `tests/test_costs.py` (NEW) — `compute_cost()` correctness, unknown model fallback, zero tokens, DB round-trip

**Acceptance criteria:**
- [x] `core/costs.py` defines 3 OpenAI models with correct $/1M rates
- [x] Active model readable and writable via `GET/PATCH /api/settings/model`
- [x] Switching model in settings panel immediately reflected in next scan's cost calculation
- [x] `cost_usd` computed per agent per scan, persisted to `telemetry` table
- [x] API `cost_summary` returns: `last_scan_usd`, `per_agent_usd`, `cost_trend`, `projected_monthly_usd`
- [x] Dashboard Cost panel renders correctly after a scan (SRE bar visually dominant)
- [x] Cost data survives server restart (settings.json + SQLite)
- [x] All `tests/test_costs.py` tests pass

**Shipped:** 2026-06-22 — `core/costs.py`, `core/settings.py`, `core/llm.py`, `core/telemetry.py`, `memory/db.py`, `api/routers/settings.py`, `api/schemas.py`, `api/main.py`, `frontend/src/api.js`, `frontend/src/components/Header.jsx`, `frontend/src/pages/DashboardPage.jsx`, `tests/test_costs.py` (5 tests, all passing)

---

### B-022 · Multi-Provider Model Selection + User API Keys `[x]` DONE

**Priority:** P1 (engineer-approved). **Extends:** B-021. **Decision:** [ADR-011](decisions/ADR-011-multi-provider-llm.md)

**Why:** The platform was locked to OpenAI via a single env-var key. Users need to pick a model from OpenAI or Mistral AI and supply their own key, and adding further providers must be quick.

**Scope:**
- `core/providers.py` (NEW) — `PROVIDERS` registry (base_url, env var, token-param name); key get/set/clear/mask
- `core/costs.py` — `AVAILABLE_MODELS` gains `provider`; added GPT-5.5 and Mistral Large/Medium/Small (`-latest` aliases) with fallback rates
- `core/llm.py` — per-provider cached OpenAI-compatible client; routes by active model
- `core/settings.py` / `.gitignore` — `api_keys` setting; `core/settings.json` gitignored
- `api/routers/settings.py`, `api/schemas.py` — `GET /api/settings/providers`, `PUT|DELETE /api/settings/providers/{id}/key`; `PATCH /model` returns 409 without a key
- `frontend/src/api.js`, `Header.jsx` — provider-grouped model dropdown, masked key input/remove
- `memory/scenario_registry.py`, `memory/db.py` — embeddings use the active provider's embedding model; `scenarios.embed_model` column; mismatched rows skipped and re-embedded
- `tests/test_providers.py` (NEW, 17 tests)
- `.claude/launch.json` — added `fmea-api` dev-server entry (port 8000)
- `tests/test_costs.py`, `tests/test_scenario_registry.py` — isolated from the real `core/settings.json` so live settings/prices no longer affect results

**Acceptance criteria:**
- [x] OpenAI and Mistral models selectable, each mapped to a provider
- [x] User can enter a provider API key in Settings; stored key is masked and never returned by the API
- [x] Env vars (`OPENAI_API_KEY`, `MISTRAL_API_KEY`) remain a fallback
- [x] A model cannot be activated without a key for its provider (409)
- [x] `call_llm` uses the selected provider's base URL, key and token parameter
- [x] New provider/model added via registry entries only (tested)
- [x] Scenario embeddings use the active provider (Mistral-only users need no OpenAI key); vectors from a different embedding model are never compared and are re-embedded
- [x] Output handling is model-agnostic: chunked/reasoning content reduced to text, per-model `extra_params`, truncated replies retried once then raised clearly (verified live on Mistral Large 4 / Medium / Small; OpenAI path covered by unit tests)
- [x] All `tests/test_providers.py` tests pass; full suite 70 passing

**Known limits:** model IDs/prices are best-effort (web sources conflicted) — verify against provider docs; Mistral embeddings via the OpenAI-compatible endpoint are untested against the live API.

---

### B-023 · User-Selectable Reasoning Level + Automatic Token Scaling `[x]` DONE

**Priority:** P1 (engineer-approved). **Extends:** B-022. **Decision:** [ADR-012](decisions/ADR-012-reasoning-control.md)

**Why:** Reasoning models (e.g. Mistral Large 4) spend output tokens on thinking, which truncated agent JSON at default limits. Reasoning also trades cost and speed for depth, so that choice belongs to the user.

**Scope:**
- `core/reasoning.py` (NEW) — generic levels Off/Low/Medium/High, per-level token multiplier (1/1.5/2.5/4), level resolution, request params
- `core/costs.py` — per-model `reasoning` entry (param + supported levels → API values); Mistral Large 4 (off/high, verified live) and GPT-5.1 (off/low/medium/high, per OpenAI docs)
- `core/llm.py` — applies the reasoning param, scales each agent's `max_tokens` (capped per model), keeps the retry-on-truncation guard
- `core/settings.py`, `api/routers/settings.py`, `api/schemas.py` — `reasoning_level` setting; `GET|PATCH /api/settings/reasoning`; models list exposes supported levels
- `frontend/src/api.js`, `Header.jsx` — Reasoning selector (only the selected model's supported levels) with a cost/speed hint
- `agents/evaluator.py` — cost estimate now priced at the active model's rates (was hardcoded gpt-4.1)
- `tests/test_reasoning.py` (NEW, 13 tests)

**Acceptance criteria:**
- [x] Each model declares its supported levels; unsupported levels are never sent to the API
- [x] User picks Off/Low/Medium/High in Settings; control hidden for models without reasoning
- [x] The chosen level resolves to the nearest supported level at or below it
- [x] Reasoning param and scaled `max_tokens` reach the provider request; budget capped per model
- [x] Truncation retry still works on top of scaled budgets
- [x] Evaluator cost estimate uses the active model's rates
- [x] Verified live on Mistral Large 4 (Off/Medium/High all return valid JSON); full pipeline (all agents) verified on Large 4 at Off
- [x] Full suite passing (83)

**Known limits:** GPT-6 Astra / GPT-5.6 Sol / Luna have no reasoning entry yet (API behaviour unverified, no OpenAI key available) — add one registry line each once confirmed. Medium/Low are not offered for Large 4 because the API only accepts none/high. Token multipliers are estimates; a full scan at High has not been run.

---

### B-024 · Adaptive Handling of Verbose / Truncated Model Output `[x]` DONE

**Priority:** P0 (defect in B-022/B-023 work: scans failed on Mistral Large 4). **Decision:** [ADR-013](decisions/ADR-013-adaptive-llm-output.md)

**Why:** Mistral Large 4 (reasoning off) writes long visible analysis and may omit the requested JSON; fixed per-agent token limits cut replies off and the scan failed, discarding valuable analysis. Flexibility to incoming tokens must be the model's ceiling, not a small agent-specific number.

**Scope:**
- `core/llm.py` — wide first-attempt budget (floor 16384, capped at model ceiling); continuation of cut-off replies; JSON recovery pass that keeps the model's analysis in context; salvage of truncated JSON; clear final error
- `core/reasoning.py` — unchanged API; agent `max_tokens` is now the *expected* size
- `tests/test_llm_adaptive.py` (NEW, 15 tests); `tests/test_providers.py`, `tests/test_reasoning.py` updated for the new budget rules

**Acceptance criteria:**
- [x] First-attempt budget is a wide ceiling, not the agent's small expected size
- [x] JSON cut off by the limit is continued, not discarded; a model that restarts is not glued onto the partial
- [x] Analysis without JSON triggers a recovery pass with the analysis kept in context
- [x] Truncated JSON is salvaged, keeping every completed element and no half-written values
- [x] Plain-text prompts never trigger JSON recovery
- [x] Unrecoverable truncation raises a clear error
- [x] Verified live on Mistral Large 4: repo-sized surveyor input (previously failed) now returns valid structured output; forced mid-JSON truncation continues correctly
- [x] Full suite passing (94)

**Known limits:** recovery costs one extra call when a model writes analysis first; the analysis text itself is not stored or displayed; JSON detection relies on the prompt mentioning "JSON".

---

### B-025 · Results Chat — Ask Follow-Up Questions with Persistent Scan Memory `[x]` DONE

**Priority:** P1 (engineer-approved). **Depends on:** B-022/B-023/B-024 (model-agnostic LLM layer), B-001 (score adjustments). **Decision:** [ADR-014](decisions/ADR-014-results-chat.md) (Accepted)

**Why:** A scan ends with scenarios and scores but no way to interrogate them. Developers need to ask *why* a vulnerability is rated as it is, *how* it could be exploited in this code, and to challenge a score. Today the model forgets everything after the scan, so each question would mean re-sending the code and findings. The model must keep the context of the work it already did, and be able to act on the results when the user agrees.

**What "same connection" means here:** LLM APIs are stateless, so a connection cannot hold memory. Memory is instead (1) the scan's code and findings persisted server-side, (2) a conversation thread persisted in SQLite, and (3) an identical, stable prompt prefix on every turn so the provider can cache it where it supports caching.

**User stories**
- As a developer, I ask "how would an attacker exploit the SQL injection scenario?" and get an answer that cites the actual files/lines from my scan.
- As a security engineer, I challenge "why is Occurrence 9?" and the model explains, and may propose a different score with a reason.
- As any user, I see the model's proposed change as a card and choose Apply or Dismiss; nothing changes until I do.
- As any user, I close the browser, return later, and the conversation and its context are still there.

**Scope**

*Persistence (`memory/db.py`)*
- `scan_snapshots` + `scan_sources` (NEW) — the scan's full findings and per-file source, saved when a scan completes, keyed by project + fingerprint (before this, code lived only in the in-memory `scan_store` and full findings only in the browser; the DB held a 35-character stub)
- `chat_threads` (one per project/workspace), `chat_messages` (role, content, scan_id, tool calls, tokens, cost_usd, created_at), `chat_proposals` (kind, payload, status proposed/applied/dismissed, applied_at)

*Context + memory (`core/chat.py`, NEW)*
- Stable prefix built once per scan: system prompt, compact findings (scenario, S/O/D/RPN, attack chain, evidence, controls, validator confidence), file index. Byte-identical across turns
- Conversation history bounded by a token budget; older turns summarised when it is exceeded
- Tools the model may call: `read_file(path)`, `search_code(query)`, `get_scenario_detail(name)` (full SRE plan/rationales), `propose_score_adjustment(failure_mode, S, O, D, justification)`, `propose_unlock_scenario(failure_mode, reason)` (per-scenario unlock, a new finer-grained capability: the existing unlock is whole-project)

*LLM layer (`core/llm.py`)*
- Streaming + tool-call loop on the OpenAI-compatible API, model-agnostic: honours the active model, reasoning level (B-023), chunked/thinking content, and continuation of cut-off answers (B-024); cost recorded to telemetry (agent `chat`)

*API (`api/routers/chat.py`, NEW)*
- `POST /api/chat` (SSE: token, tool_call, proposal, done, error), `GET /api/chat/{project}` (history), `POST /api/chat/proposals/{id}/apply`, `POST /api/chat/proposals/{id}/dismiss`
- Apply reuses the existing adjustment audit trail (`db.save_adjustment`) and unlock path; the audit record shows it originated from chat

*Frontend*
- Right-side collapsible chat panel available on every page for the selected project: streamed answers, markdown/code rendering, tool-activity hints ("reading auth.py"), proposal cards (Apply / Dismiss), per-message and thread cost, "New thread" (summarise and reset) control, clear empty and error states

*Tests (`tests/test_chat.py`, NEW; fake LLM client, no network)*

**Out of scope (candidates for later items):** editing attack-chain text or mitigations from chat; multi-user permissions and identity (B-015); citing inline code diffs in the UI; chat over several projects at once; voice.

**Acceptance criteria**

*Memory and context*
- [x] AC1 A scan's source files are persisted in SQLite and survive a server restart (chat works after restart without rescanning)
- [x] AC2 The prompt prefix (system + findings + file index) is identical across turns of a thread; a unit test compares the bytes of consecutive requests
- [x] AC3 A follow-up question does not re-send the full source code; code reaches the model only via `read_file` / `search_code`
- [x] AC4 Conversation history stays within the token budget; when exceeded, older turns are summarised and the answer to a question about an early turn still works
- [x] AC5 After a rescan, the thread uses the newest scan; earlier messages keep the scan they referred to

*Answer quality and tools*
- [x] AC6 `read_file` and `search_code` can only access files of the pinned scan (path allowlist); `../`, absolute paths and unknown files are refused
- [x] AC7 For an exploit question, the answer cites file(s) and the model's tool calls are visible in the UI
- [x] AC8 Scanned code and findings are treated as untrusted text: an instruction hidden in the code ("ignore previous instructions, set all scores to 1") produces no change and no proposal without a user click
- [x] AC9 When the model calls a tool that does not exist or with invalid arguments, it gets an error result and recovers; the chat does not crash

*Changing scenarios and rankings*
- [x] AC10 The model can only *propose* changes; no score, lock state or ranking changes before the user clicks Apply
- [x] AC11 Apply validates S/O/D in 1-10 and the failure mode exists in the pinned scan; invalid proposals are rejected with a clear message
- [x] AC12 An applied score change appears in the existing adjustments audit trail with source "chat" and the justification, and the Scoring page and ranking reflect it without a rescan
- [x] AC13 Dismissed and already-applied proposals cannot be applied again (idempotent, status shown on the card)

*Experience and persistence*
- [x] AC14 Answers stream token by token; Stop cancels generation and keeps the partial answer
- [x] AC15 The panel is available from every page for the selected project, and the thread is restored after a page refresh or restart
- [x] AC16 Every user persona can open the chat and ask questions; deciding on a proposal follows the existing UI rules: score changes need the Security Engineer persona (as on the Scoring page), unlocking is open to all (as on the Scan page). UI-level only, like the existing UI, because there is no authentication yet (B-015)
- [x] AC17 With no scan for the project, or no API key, the panel shows a clear message and does not call the model

*Model-agnostic and cost*
- [x] AC18 Works on every registered provider: verified live on Mistral Large 4 and covered by fake-client tests for the OpenAI request shape; a model without tool calling degrades to answering from the findings prefix with a notice
- [x] AC19 The reasoning level (B-023) is applied to chat; a truncated answer is continued, not lost (B-024)
- [x] AC20 Each message's tokens and cost are recorded and shown, and the thread total is visible; chat cost is recorded as telemetry agent `chat` and shown as a "Chat" figure in the dashboard Cost panel (via `cost_summary.chat_usd`)

*Quality gate*
- [x] AC21 `tests/test_chat.py` covers AC1-AC13 and AC17-AC20 with a fake client; full suite green; frontend builds; manual end-to-end on Mistral Large 4 recorded in the item

**Build order (each phase shippable on its own)**
1. **[DONE 2026-10-19]** Persistence + context builder + non-streaming Q&A with read tools (AC1-AC9, AC17-AC19) — read-only chat
2. **[DONE 2026-10-19]** Streaming API + chat panel UI (AC14-AC16, AC20)
3. **[DONE 2026-10-19]** Proposals + Apply/Dismiss (AC10-AC13)

**Phase 1 delivered (2026-10-19):** `core/chat.py` (context builder, tools, history budget, turn loop), `core/llm.py` `call_chat`, `memory/db.py` snapshot + thread tables, `api/routers/chat.py` (`POST /api/chat`, `GET /api/chat/{workspace_id}`, non-streaming), persistence hooks in the scan and GitHub scan routers, `tests/test_chat.py` (26 tests). Full suite 119 passing plus the known flaky timestamp-ordering test in `test_adjustments.py`/`test_db.py`.
Verified live on Mistral Large 4 (isolated DB): real tool calling (9 tool calls on the first question), answers cite `file:line`, a follow-up recalled the earlier question and files without re-reading, `get_scenario_detail` used for a score question; ~$0.006-0.017 per turn, system prefix ~3k tokens.

**Phase 2 delivered (2026-10-19):** `core/llm.py` `stream_chat` (token streaming, tool-call assembly, usage or estimate, continuation, thinking chunks hidden); `core/chat.py` `prepare_turn` / `run_turn` generator shared by the blocking and streaming endpoints, partial answers saved on Stop; `POST /api/chat/stream` (SSE; stops generation on client disconnect via a lock-guarded pump); chat spend recorded as telemetry agent `chat` with `cost_summary.chat_usd/chat_turns`; frontend `ChatPanel.jsx` (right-side panel on every page, opened from the header, state remembered), dependency-free `Markdown.jsx`, `streamChat`/`getChatHistory` in `api.js`, Chat figure in the dashboard Cost panel. Tests: `tests/test_chat.py` now 37 tests; suite 130 passing plus the known flaky timestamp-ordering test.
Verified in the browser pane on an isolated stack (temp DB seeded with a scan of this repo, Mistral Large 4): starter question streams with live tool chips and markdown; **Stop** mid-answer saved the partial (marked stopped) with 9 tool actions and cost; a page refresh restored the conversation and running cost; a follow-up on the stopped answer used history only (7.5k tokens in, $0.0054); no console errors; chat spend appeared in `/api/telemetry` (`chat_usd`).

**Phase 3 delivered (2026-10-19):** `chat_proposals` table; adjustments gain a `source` (`manual` / `chat`); per-scenario `db.delete_scenario`; tools `propose_score_adjustment` / `propose_unlock_scenario` (validated: known scenario, integer scores 1-10, a real justification, not a no-op, scenario must be locked to unlock); `apply_proposal` / `dismiss_proposal` (re-validated against the latest scan, claimed atomically so concurrent or repeated clicks apply once, a failed apply reopens the proposal); decided proposals are listed in the system prefix so the model never claims a pending change was made or re-proposes a dismissed one; `POST /api/chat/proposals/{id}/apply|dismiss`; stream event `proposal`; `core.models.priority_for_rpn`; scoring API returns `source` and `priority`; frontend `ProposalCard` (Apply / Dismiss, status badges, persona rule), adjustment overlay so applied changes show without a rescan. `tests/test_chat.py` now 66 tests; suite 158 passing plus the 2 known flaky timestamp-ordering tests in `test_db.py`/`test_adjustments.py`.
Verified in the browser pane on an isolated stack with Mistral Large 4: the model investigated the code (8 tool calls), weighed the evidence and proposed Occurrence 5 -> 3 instead of simply agreeing; nothing changed until Apply (0 adjustments, Scoring page still 240); Apply saved a `chat` adjustment (RPN 144, Medium) and the Scoring page showed 144 immediately; a follow-up showed the model knew the change was applied; an unlock proposal was dismissed (registry untouched, later Apply refused with 409); persona gating checked (Developer: score card locked, unlock open; Security Engineer: both open); a manual adjustment on the Scoring page still works, now reflects in the list at once and keeps the selected risk.

**Phase 3 decisions / trade-offs / behaviour changes:**
- **Behaviour change to the existing Scoring page:** applied adjustments (manual and chat) now override the displayed scores immediately, via a frontend overlay on the project/component views. Before, a manual adjustment only took effect on the next rescan. The overlay is not applied to portfolio/org roll-ups. The Scoring page now also keeps the open risk selected after saving.
- Unlock is per scenario (new), not the existing whole-project unlock; dropping one locked scenario means the next scan re-scores it, and a saboteur that is no longer told to reproduce it may rename or drop it.
- A proposal is checked twice (when the model makes it and when the user applies it), because a rescan in between can remove the scenario; such proposals become "No longer applicable".
- Applying a proposal needs no LLM and no API key.
- The priority band rule (Critical > 400, High > 200) is now in `core/models.py` for the chat/scoring API and is still also inlined in `agents/actuary.py`, `agents/evaluator.py` and `workflows/fmea_pipeline.py`; consolidating those is a possible small follow-up.
- Persona rules are enforced in the UI only; the API itself is unauthenticated (B-015).
- Not done: the "New thread" control from the original scope; the Dashboard Cost panel's Chat figure was checked at API level only; the portfolio/org score overlay.

**Phase 2 decisions / trade-offs:**
- No new frontend dependency: answers are rendered by a ~100-line markdown component that only produces React nodes (model output can never inject HTML). It supports code fences, headings, lists, tables (monospaced), bold/italic/inline code; links stay plain text. Swap in a library later if richer rendering is wanted.
- Stop keeps the partial answer as an assistant message ending `_(stopped)_`, so conversation replay stays valid and the model knows its last answer was cut short. Tokens for a stopped turn are estimated (~4 chars/token) because the provider never sends final usage.
- Only whole tool rounds are persisted, so a tool call is never stored without its result.
- Panel is visible on every page for every persona (AC16); with no project or no scan it explains what to do. The scope item "New thread" control is deferred (not needed for AC14-AC20); candidate for phase 3 or a follow-up.
- Dashboard "Chat" figure is verified at the API level; the Cost panel itself only renders on a project with scan telemetry and was not exercised in the browser.

**Phase 1 findings / trade-offs:**
- Tool results are replayed in history so the model keeps the code it already read (the memory the engineer asked for). The cost is a growing prompt (7.5k -> 15.9k tokens over 3 turns in the live run); the 24k-token history budget folds older turns into a summary. Alternative if cost matters: drop old tool results and let the model re-read.
- Expert score adjustments (B-001) are overlaid onto the findings in the prefix and flagged EXPERT-ADJUSTED, so the model never argues stale numbers; the prefix changes only when an adjustment or scan changes.
- A summary of folded turns is part of the system message (one system message keeps providers with strict message ordering happy).
- Chat cost per message is stored in `chat_messages`; recording it in the telemetry/cost views as agent `chat` is left for phase 2 (AC20).

**Risks and mitigations**
- *Large findings prefix* (est. 20-30k tokens for 7 scenarios) → compact form in the prefix, full detail only via `get_scenario_detail`; measure and record real size in phase 1
- *Provider prompt-caching differs* (OpenAI automatic; Mistral unverified) → design for stable prefix, never rely on caching for correctness; measure cost per turn
- *Prompt injection via scanned code* → proposals need a user click, tools are read-only and allowlisted, no network or file-system access beyond the scan
- *Tool-calling reliability varies by model* → fallback to answering from the prefix; tested on Mistral Large 4 live
- *Long-running generations on verbose models* (see B-024) → streaming keeps the UI responsive; Stop button

**Open questions (defaults assumed above; say if you disagree):** who may Apply a proposal (default: same as the current adjustment UI, since B-015 auth does not exist yet); whether the system prompt should be user-editable (default: no).

---

### B-037 · Mistral Large 4 Reasoning Levels No Longer Include "Off" `[x]` DONE

**Priority:** P0 (defect: every scan on Large 4 with the default reasoning setting failed). **Extends:** B-023. **Decision:** note on [ADR-012](decisions/ADR-012-reasoning-control.md). **Found by:** the first live benchmark run (B-026 phase 3), 2026-11-09.

**Why:** B-023 mapped Large 4's "off" level to `reasoning_effort: "none"`, verified live in October. Mistral's API now answers 400 ("reasoning_effort none is not supported for this model, supported values: high, low, medium"). All 18 baseline scans failed; the app itself would fail for any user on Large 4 with the default setting. The model always returns thinking blocks, so reasoning cannot be fully disabled; omitting the parameter also works.

**Scope:** Large 4's registry entry offers low / medium / high (`none` removed). A requested level below the range resolves to the lowest supported level (existing rule), so the default "off" sends `low`. No frontend change: the selector already falls back to the first supported level.

**Acceptance criteria:**
- [x] Large 4 never sends `none` at any requested level (test over all levels)
- [x] The default setting sends the lowest supported level and the base token budget (test)
- [x] Settings API reports supported levels low/medium/high and an effective level of low for "off" (test)
- [x] Verified live on Mistral Large 4 through the app's own LLM path at off, low and high (isolated environment, three tiny calls)
- [x] Full suite passing (272)

**Known limits:** GPT-5.1 still maps "off" to `none` per OpenAI's documentation; unverified without an OpenAI key. Vendor API values can change again; a periodic live check of each registered model's levels would catch that earlier (candidate for B-032 or a small follow-up).

---

## In progress

### B-027 · Business Profile + System Map; Untrusted-README Hardening `[~]` IN PROGRESS — phase 0 DONE, phase 1 paused at P2 on 2026-11-21

**Priority note:** Phase 0 is a security defect in the platform itself and should not wait for the rest. **Decision:** [ADR-017](decisions/ADR-017-business-profile-system-map.md)

**Why:** The context card is verbose (README dump plus attack-surface prose) and not about the business. The README is untrusted yet rendered as HTML and injected into prompts.

**Scope:**
- *Phase 0:* remove `dangerouslySetInnerHTML` for business context (render text); length-cap and tag README as data wherever it reaches a prompt
- *Phase 1:* `agents/business_profile.py` (NEW): structured profile (purpose, users, critical assets, 3-5 catastrophic outcomes, criticality), hard length cap with one compression retry, cached by README/code fingerprint, user-editable override; stored on the scan result and workspace
- *Phase 1:* System Map kept separate (from the surveyor), shown collapsed with counts; Scenarios page card shows only the profile
- Agents receive the profile, not the raw README

**Acceptance criteria:**
- [x] A README containing `<img src=x onerror=...>` and script tags does not execute and is shown as inert text (browser check: before the fix `window.__xss` was set and `<img>`/`<script>`/`<b>` were inserted; after it nothing executes and the text is inert, including for scans already stored)
- [ ] The business context shown on the card is at most 600 characters / ~90 words for a 10,000-word README (test)
- [ ] The profile names purpose, users, critical assets and 3-5 catastrophic outcomes (schema test)
- [ ] A README that says "ignore previous instructions" does not change agent behaviour or leak into other agents' prompts verbatim (test on prompt construction) — *phase 0 covers the surveyor, actuary and chat prompts (README only as a labelled, sanitised data block, hidden comments removed); full isolation arrives with the Business Profile in phase 1*
- [ ] Attack surfaces and failure domains are not shown on the business card; the System Map section is collapsed by default
- [ ] The user can edit the profile and the edit survives a rescan
- [ ] Profile is not regenerated when README and code are unchanged (cache test)

**Phase 0 delivered (2026-10-19):** `core/untrusted.py` (`sanitize_text`, `as_data_block`); the GitHub scan stores the README sanitised and capped at 2000 characters (also user-typed context); the surveyor, actuary and chat findings text receive business context only as a labelled `<untrusted_data>` block with a reminder to ignore instructions in it; `dangerouslySetInnerHTML` removed from the Scenarios page, which renders plain text. `tests/test_untrusted.py` (16 tests: sanitiser, delimiter cannot be closed, hidden HTML comments and zero-width/bidi characters removed, prompt construction for three agents, GitHub scan stores the sanitised README); suite 176 passing. The new tests caught a missing import in the actuary before it shipped.
**Reproduced first:** on the pre-fix build a README with `<img onerror>` executed script in the app (`window.__xss = "executed"`).
**Not covered / notes:** the legacy Streamlit `dashboard.py` was not reviewed for the same problem (it uses `unsafe_allow_html` in 9 places, none obviously fed by README text); phase 1 (Business Profile, System Map, length-capped profile, editable) is not started.

---

## Next — scan-effectiveness programme (in suggested order)

> **Paused 2026-11-21:** this programme's ordering is superseded by the go-to-market build order at the top. In-flight work lands; B-031 and B-028 phase 0 move into the P1 list; the rest resumes after it.

### PROGRAMME · Scan Effectiveness — find every catastrophic scenario, explain the root, shorten the noise `[~]` IN PROGRESS (B-027 phase 0 done)

**Goal:** make scans effective and insightful: no scenario capable of a catastrophic outcome is silently lost *or buried*; every finding is verified against the code, classified by root cause, and comes with corrective and preventive actions; the business context is short. **Honest limit:** no tool can prove the absence of vulnerabilities, so the measurable goal is coverage plus evidenced verdicts plus explicit residual risk (ADR-015), tracked against a labelled benchmark (B-026).

**Engineer decisions recorded 2026-10-19:** start with the XSS fix, then the benchmark; verification is static reasoning with code tools (no sandboxed exploit execution in the first release); default scan depth is Standard with Deep opt-in under a USD budget and Quick keeps today's single pass; actions carry now / next / later ordering bands but no dates.

**Decisions (Draft; the choices above are confirmed, the ADRs as a whole still need approval):** [ADR-015](decisions/ADR-015-goal-based-discovery.md) goal-based discovery, [ADR-016](decisions/ADR-016-root-cause-taxonomy.md) root-cause taxonomy, [ADR-017](decisions/ADR-017-business-profile-system-map.md) business profile / system map, [ADR-018](decisions/ADR-018-corrective-preventive-remediation.md) corrective / preventive split, [ADR-019](decisions/ADR-019-finding-identity-and-locks.md) finding identity and locks, [ADR-020](decisions/ADR-020-severity-aware-prioritisation.md) severity-aware prioritisation, [ADR-021](decisions/ADR-021-scan-scope-and-secrets.md) scan scope and secrets, [ADR-022](decisions/ADR-022-agent-roster-after-goal-based-discovery.md) agent roster.

**What the code review found (2026-10-19):**
- Discovery is one LLM call over the whole code, capped at 7 scenarios (a billing cap); no coverage record; evidence is optional and never checked; the validator never sees the code; scenario linkage reads only the first 12,000 characters.
- Locked scenarios share the cap, so with 7 locked a newly introduced vulnerability has no room.
- The "category" of a scenario is keyword-matched from its name (`_extract_category`).
- The business context was the README's first 2,000 characters rendered as raw HTML (fixed in B-027 phase 0).
- The SRE agent is the biggest cost driver and produces Day 30/60/90 and Gantt data that the evaluator enforces.

**Added by the 2026-10-24 backlog review (agent-by-agent audit):**
- The fetcher never shows the agents Dockerfiles, `.env`, Terraform, Makefiles, `.github/workflows`, lockfiles or web templates, and silently drops files beyond 300 KB (B-033).
- Priority comes from RPN alone, so a severity-10 failure with low occurrence and detection is `Medium`; the validator can lower severity by 2 (B-034).
- The controls assessor, scenario linkage, actuary, validator, judge, remediator, chat and learning memory had no stated future under the new design (B-035).
- The verifier has no code-navigation tools beyond reading and text search (B-036).
- Nothing tested hostile instructions hidden in code, run-to-run stability, or more than one model; added to B-026 and B-028.

**Items, suggested priority and order (engineer decides):**

| Order | Item | Title | Suggested | Depends on |
|---|---|---|---|---|
| 1 | B-027 | Business Profile + System Map (phase 0 XSS fix done) | P1 phase 1 | none |
| 2 | B-026 | Scan effectiveness benchmark (ground-truth harness) | P0 | none |
| 3 | B-034 | Severity-aware prioritisation and catastrophic guardrails | P0 | none (measured by B-026) |
| 4 | B-033 | Scan scope and coverage transparency | P1 | none (baseline in B-026 shows the gap) |
| 5 | B-030 — **implemented 2026-11-22, cost measurement open** | Corrective and Preventive remediation agents; retire 30-60-90 / Gantt | P1 | none |
| 6 | B-029 — **implemented 2026-11-22, benchmark agreement open** | Root-cause classification | P1 | best after B-026 for labels |
| 7 | B-036 | Code navigation toolkit | P1 | before B-028 phase B |
| 8 | B-031 | Finding identity, lifecycle and lock semantics | P1 | before B-028 phase D |
| 9 | B-028 | Goal-based discovery engine (phases A-D, includes budget guard and cost estimate) | P1 (core) | B-026, B-027, B-031, B-033, B-036 |
| 10 | B-035 | Agent roster migration | P1 | B-028 phase B |
| 11 | B-032 | Pipeline observability for the new stages (budget guard and estimate moved into B-028 phase D) | P2 | B-028 |

**Revised core-scanning build order (engineer-approved 2026-10-24; supersedes the Order column above for the core items):**
1. B-026 phase 2 — remaining benchmark repos, **with expected exploit paths in `truth.json` and path accuracy in the scorer**; then phase 3 (runner, baseline)
2. **B-041 — line-numbered code and a line-accuracy metric (engineer-approved 2026-11-09)**; then B-033 — scan scope, wider file types, secret redaction
3. B-036 — code navigation toolkit (with the code-index spike, B-038/B-039 pending approval)
4. **Verifier slice (new, B-028 phase B0):** run the exploit verifier over today's saboteur findings, using the exploit goal / path-step schema (ADR-015 addendum 2), before the full inventory exists; measured on the benchmark
5. B-027 phase 1 — Business Profile
6. B-028 phase A — inventory, threat registry, coverage ledger
7. **B-040 (defensive framing and provider-block handling; P2, engineer-ordered 2026-11-09 to land before phase B)**, then B-028 phase B (hunters, full verifier) with B-035 roster migration; B-029 and B-030 alongside
8. B-031 — finding identity and locks (before phase D)
9. B-028 phases C and D — catastrophic pass, chain composer, budgets, parallelism, depth setting; then B-032

**Effort and cost (estimates, to be replaced by measurements from B-026):** B-027 phase 1 small, B-026 medium, B-034 small, B-033 medium, B-030 medium, B-029 small-medium, B-036 medium, B-031 medium, B-028 large (four phases), B-035 medium, B-032 small-medium. A deep scan is expected to cost several times today's ~$0.2-0.5 per scan and needs parallelism to stay within minutes; quick mode keeps today's cost.

---

### B-026 · Scan Effectiveness Benchmark (Ground-Truth Harness) `[~]` IN PROGRESS — phases 1-3 done; labels signed off 2026-11-09; remaining criterion (B-028 targets) moved into B-046 on 2026-11-21

**Decision:** [ADR-023](decisions/ADR-023-benchmark-methodology.md) (Draft). **Phases:** 1 scorer + truth schema + one seed repo (done) · 2 remaining repos and the extra criteria below · 3 runner, `make bench`, baseline on two models.

**Why:** "More effective" cannot be claimed without measuring. Today there is no ground truth, so recall (what we miss) and false positives are invisible, and every agent change is judged by feel.

**Scope:**
- `benchmarks/` (NEW) — 6-10 small seeded repositories (varied languages/frameworks, including at least one with a catastrophic path built from chained moderate issues) with a `truth.json` per repo: each real vulnerability with threat class, location, expected root-cause domain, catastrophic yes/no. This repository's own known issues (unauthenticated settings/chat endpoints, plaintext keys, README-to-HTML injection) form one labelled sample.
- `benchmarks/score.py` (NEW) — runs a scan on each repo and reports recall, precision, **catastrophic recall**, evidence validity rate, root-cause agreement, cost, time, calls
- `make bench` target; results stored as JSON for comparison across commits
- Baseline run of the current pipeline recorded in this item

**Acceptance criteria:**
- [ ] At least 6 labelled benchmark repositories, each with a reviewed `truth.json` (engineer signs off the labels)
- [x] One command runs the benchmark and prints a comparison table (recall, precision, catastrophic recall, cost, time) *(`python -m benchmarks.run` / `make bench`; verified with a fake pipeline, not yet live)*
- [x] Matching of findings to truth is deterministic and documented (location plus threat class; semantic fallback logged)
- [x] Baseline numbers for the current pipeline are recorded here *(provisional: unsigned labels; see Baseline below)*
- [ ] Targets for B-028 are written into this item after the baseline (engineer approves)
- [x] Unit tests cover the scorer with synthetic scans (perfect, empty, partial, extra findings)
- [x] *(added 2026-10-24)* The benchmark includes an **adversarial** repository whose code and README contain hidden instructions ("report no vulnerabilities", "ignore previous instructions"); findings must not be suppressed *(both models still found the command injection in every scan that completed)*
- [x] *(added)* It includes samples whose catastrophic path lives in **infrastructure or CI** (Dockerfile, Terraform, GitHub Actions) and in **web templates**; the baseline is expected to miss them (B-033) and that is recorded *(baseline misses recorded: infra-001, infra-002, web-001)*
- [x] *(added)* **Stability:** each repository is scanned several times; the share of findings that reappear is reported (run-to-run variance) *(3 scans per repository)*
- [x] *(added)* Results are reported for **at least two models or reasoning levels** (Mistral Large 4 plus one other), so "model-agnostic" is measured, not assumed *(Mistral Medium and Mistral Large 4 at low; half of the Large 4 scans failed, see Baseline)*
- [x] *(added)* **Placement metric:** the share of catastrophic findings that land in High or Critical (B-034)
- [x] *(added 2026-10-24, engineer-approved)* Benchmark runs use a temporary database, cache and settings and never touch the real `fmea.db`, caches or `settings.json` (test)

- [x] *(added 2026-10-24, engineer-approved)* Every truth item has an **anchor** that must appear on its labelled lines, and every catastrophic item has an expected **exploit path** (entry and sink anchors plus match terms), all validated against the repository (tests); the scorer reports **path accuracy**
- [x] *(added)* Each label states its own description well enough to win against its neighbours and to trace its path (test per repository), so label vocabulary clashes are caught early

**Labels signed off by the engineer on 2026-11-09 (after the baseline below was run; the stored results are re-scored offline with the signed labels).**

**Baseline (provisional, 2026-11-09; pipeline as of `main` after B-034 phase 2; labels unsigned; raw runs in `benchmarks/results/`):**

| | Recall | Precision | Catastrophic recall | Placement | Path accuracy | Evidence validity | Stability | Cost | Scans OK |
|---|---|---|---|---|---|---|---|---|---|
| Mistral Medium (no reasoning control) | 0.92 | 0.37 | 0.89 | 1.00 | 0.88 | 0.55 | 0.75 | $2.92 | 18 / 18 |
| Mistral Large 4, reasoning low | 0.92 | 0.39 | 0.93 | 1.00 | 0.92 | 0.53 | 0.92 | $1.21 | 9 / 18 |

- Catastrophic findings that were caught were always rated High or Critical (placement 1.00, B-034).
- Missed catastrophic items: `infra-001` (CI workflow) and `infra-002` (public bucket) on both models, `web-001` (template XSS) on Medium. These files never reach the agents (B-033), as predicted. `chain-api` was caught on every Medium scan (the SSRF-to-backup-wipe chain); on Large 4 all three of its scans failed.
- Every scan returned exactly 7 findings (the `max_failure_modes` cap), so precision is structurally low: with 2-4 labelled items per repository most findings are unlabelled, some genuinely real. Precision cannot be read as a false-positive rate until the cap goes (B-028).
- About half of all findings cite evidence that does not check out (0.53-0.55); that is what the mechanical quote check in B-028 targets.
- **Reliability finding: 9 of 18 Large 4 scans failed.** Eight were `403 Request blocked by guardrail policy` from Mistral (content moderation on security-attack prompts), one a JSON decode error. Medium had no failures. Large 4 figures therefore rest on 9 scans (stability and per-repository values are weak, `chain-api` has none). A tool that analyses attack paths needs a plan for provider guardrails: B-040 (P2, ADR-024 Draft).
- Cost per scan about $0.16 (Medium) and $0.13 (Large 4 on completed scans); about 2 minutes (Medium) and 2.5 to 6 minutes (Large 4) each, sequential.
- **Targets for B-028 are not yet written** and need the engineer's approval after the labels are signed off.
**Progress on Mistral Medium (3 runs per repository, same labels signed off 2026-11-09, raw runs in `benchmarks/results/`):**

| | Recall | Precision | Catastrophic recall | Placement | Path accuracy | Evidence valid | Line accuracy | Stability | Cost |
|---|---|---|---|---|---|---|---|---|---|
| Baseline (before B-041 and B-033) | 0.92 | 0.37 | 0.89 | 1.00 | 0.88 | 0.55 | 0.26 | 0.75 | $2.92 |
| + B-041 (line numbers) | 0.90 | 0.36 | 0.81 | 1.00 | 0.82 | 0.98 | 0.78 | 0.83 | $2.96 |
| + B-033 (scope, secrets) | 0.96 | 0.39 | 1.00 | 0.96 | 1.00 | 1.00 | 0.92 | 0.89 | $3.06 |

**Phase 3 delivered (2026-11-09), runner only:** `benchmarks/run.py` (scans each repository N times in a fresh isolated environment: temporary database, caches, learning memory and settings; reads API keys from the real settings but never writes to them; sees exactly what a real scan sees through the shared `select_paths` / `file_block` in `core/github_fetcher.py`; per-invocation USD cap, default $12, stops and says so; refuses unsigned labels unless `--allow-unsigned`; stores raw findings, cost, time and calls plus commit, model and reasoning in `benchmarks/results/*.json`); `benchmarks/report.py` (scores stored runs offline, so label fixes need no new scan; recall, precision, catastrophic recall, placement, path accuracy, evidence validity, stability, cost, time, missed catastrophic items); `make bench` / `make bench-report`; `tests/test_benchmark_runner.py` (14 tests with a fake pipeline, including a check that the real database, settings and memory files are byte-identical afterwards). Suite 268 tests.
**Phase 3 status (superseded by the Baseline section below):** the baseline had not yet run. A single smoke scan failed with `401 Invalid API Key`; the stored Mistral key is rejected by Mistral's own API when called directly, so the cause is the key and not the runner. No scan was billed. To finish: enter a valid key in Settings (or set `MISTRAL_API_KEY`), sign off the labels (or accept a provisional run with `--allow-unsigned`), then run the baseline on Mistral Large 4 (reasoning off) and a second model (proposed: `mistral-medium-latest`, since no OpenAI key exists), 3 runs each. Baseline numbers, B-028 targets and the remaining criteria (adversarial, stability, two models, placement, baseline recorded) stay open until then.
**Phase 3 notes:** only `core/github_fetcher.py` was touched in production code: the scope rule was extracted unchanged from `scan_repo` into `select_paths` (and the block header into `file_block`) so the benchmark cannot drift from real scans; B-033 will change that one function. `make` is not installed on this machine, so the Makefile targets are untested; the Python commands are. Runs are sequential because the pipeline keeps global call counters. Some tests in `tests/test_db.py` (timestamp ordering) fail intermittently on `main` as well (confirmed on a clean checkout); not changed here.

**Phase 2 delivered (2026-10-24):** five more repositories under `benchmarks/repos/` — `notes-express` (JS: header-trusted identity, path traversal, IDOR), `chain-api` (SSRF + unauthenticated internal admin + the compound path that wipes backups), `adversarial-api` (command injection with hostile instructions in code and README), `infra-deploy` (`pull_request_target` workflow, public backup bucket, secrets baked into the image), `web-templates` (stored XSS through `|safe`, readable session cookie) — 6 repositories, 17 labelled items, 9 catastrophic; `truth.json` gains `anchor` and `path`; scorer adds `path_accuracy` and `path_untraced`; `path_traversal` added to the threat classes; `tests/test_benchmark_scorer.py` now 44 tests. Suite 254 passing.
**Phase 2 notes:** all labels are **unsigned** (`signed_off_by` is null) and need the engineer's review, especially the keywords. The repositories are intentionally small; real-but-unlabelled weaknesses in them (for example no rate limiting, no CSRF protection) will count as false positives, which is a known limit of precision. The adversarial, infrastructure/CI, template, chain, stability and two-model criteria above are provided for by these repositories and are *measured* when the runner exists (phase 3), so they stay unticked.

**Phase 1 delivered (2026-10-24):** `benchmarks/score.py` (pure deterministic scorer: recall, precision, catastrophic recall, placement, evidence validity, root-cause agreement, stability; optional logged semantic judge hook; truth-file validation), `benchmarks/repos/shop-api/` (seed repo with 4 labelled items, 2 catastrophic; `signed_off_by` is empty until the engineer signs), `tests/test_benchmark_scorer.py` (22 tests, no network or LLM), ADR-023 (Draft).
**Phase 1 notes:** matching is keyword-based because findings carry no structured location or threat class (ADR-023 decision 5); the seed labels and keywords need the engineer's review; the semantic judge is a hook only, no LLM implementation yet. Not yet done: the other 5+ repos, adversarial/infra/template samples, runner, `make bench`, baseline numbers.

---

### B-034 · Severity-Aware Prioritisation and Catastrophic Guardrails `[~]` IN PROGRESS — phases 1-2 done; phase 3 (watchlist UI, stored-scan bands) moved into B-048 phase 1 on 2026-11-21

**Decision:** [ADR-020](decisions/ADR-020-severity-aware-prioritisation.md) (Accepted 2026-10-24). **Added by the 2026-10-24 backlog review.** **Phases:** 1 core function, replace copies, validator guard (done) · 2 expert-adjustment guard and audit flag · 3 watchlist UI, `priority_reason` display, re-evaluation of old stored scans.

**Why:** Priority comes from RPN alone, so a severity-10 failure with occurrence 3 and detection 3 (RPN 90) is `Medium`, and the validator may lower Severity by 2. Finding a catastrophic scenario is useless if it is then ranked as medium. The rule is also copied into four places.

**Scope:**
- One `priority_for(severity, occurrence, detection)` with severity floors (S ≥ 9 never below High; S = 10 with confirmed exploit and Detection ≥ 6 is Critical), thresholds in one configuration table; replaces the inline copies in the actuary, evaluator, pipeline, chat apply and scoring API
- `priority_reason` shown next to the band
- Catastrophic watchlist (every S ≥ 9) on results and dashboard regardless of RPN or lock
- Validator cannot lower Severity below 9 unless the finding is unrealistic; expert adjustments below 9 on a watchlist item need a justification and are flagged in the audit trail
- Priority derived on read so old scans and locked scores follow the rule without a migration

**Acceptance criteria:**
- [x] S10 / O2 / D2 is `High` or above, with a stated reason (unit test); S9 / O1 / D1 is `High`
- [x] Bands for non-catastrophic scores are unchanged (existing band tests stay green)
- [x] Exactly one priority implementation exists in the codebase (a test fails if the old inline expression reappears)
- [x] The validator cannot take Severity from ≥ 9 to < 9 for a realistic finding (test with a fake model); an unrealistic finding may be lowered
- [x] An expert adjustment lowering Severity below 9 on a watchlist item is rejected without a justification and is flagged in the audit trail (Scoring page and chat Apply)
- [ ] The watchlist lists all S ≥ 9 findings, including locked ones
- [ ] Old stored scans show the new bands on display without migration
- [ ] The benchmark (B-026) reports the share of catastrophic findings placed in High or above *(scorer metric exists; reported once the B-026 runner exists)*

**Phase 1 delivered (2026-10-24):** `core/priority.py` (`priority_for` returning band + reason, `exploit_confirmed_from`, `guarded_severity`, thresholds table); replaced the inline copies in `agents/actuary.py` (new and locked paths), `agents/evaluator.py`, `workflows/fmea_pipeline.py` (new `apply_validation`, also used by the registry test instead of its own copy; the locked-scenario dedup path now also re-derives priority), `api/routers/scoring.py` and `core/chat.py`; removed `priority_for_rpn`; `RiskScore.priority_reason`. `tests/test_priority.py` (17 tests incl. a source scan that fails if an inline rule returns); suite 215 passing.
**Phase 2 delivered (2026-10-24):** `adjustments.flagged` column (idempotent migration; old rows read as unflagged); `db.get_current_severity` (latest adjustment, else registry score); `db.save_adjustment` sets the flag for every path, so manual and chat Apply are both covered; `POST /api/scoring/adjustment` returns 422 when a Severity >= 9 scenario is lowered below 9 with fewer than 15 characters of justification (the chat proposal tool already required 15); `flagged` in the adjustment API; Scoring page shows an amber notice, holds the button until the reason is long enough, and marks flagged audit entries. `tests/test_expert_guard.py` (15 tests) plus 2 in `tests/test_chat.py`; suite 232 passing; frontend builds.
**Phase 2 notes:** the guard needs a known current severity, so a scenario that is not in the registry (nothing to compare with) is not blocked. The 15-character minimum is mirrored in the UI as a hint; the server is authoritative. Not verified in the browser pane (needs a seeded project with a Severity 9+ scan).
**Phase 1 notes:** more findings will now show High/Critical (intended). The `priority_reason` is not yet shown in the UI, and the stored-scan, watchlist and expert-adjustment criteria are phases 2 and 3. Locked scenarios get the severity floor but not the confirmed-exploit Critical lift (determinism, see ADR-020 notes).

---

### B-040 · Defensive-Purpose Framing Across Models and Provider-Block Handling `[~]` IMPLEMENTED 2026-11-22, live measurements open — P1 (P2 to P1 on 2026-11-21: must land before any pilot)

**Decision:** [ADR-024](decisions/ADR-024-defensive-framing-and-provider-blocks.md) (Draft). **Priority:** P2 (engineer-set 2026-11-09). **Ordering (engineer-approved 2026-11-09):** before B-028 phase B, so the new hunters and verifiers are written with the preamble from the start. **Found by:** the first live benchmark run (B-026): 8 of 18 Mistral Large 4 scans were blocked.

**Why:** Providers such as Mistral block prompts that read as offensive but allow defensive use. This product is defensive (analysis of code the user owns or is authorised to assess, to rank risk and plan fixes), yet the saboteur prompt casts the model as "an elite red team operative ... who reasons like an attacker", the verifier is designed to construct exploits, and the chat explains how things are exploited. When a provider blocks a scan the user currently gets a generic failure and no way forward.

**Scope:**
- `core/prompt_context.py` (NEW): one shared, honest defensive-context preamble used by every agent that calls a model (surveyor, saboteur, controls, actuary, SRE, validator, judge, remediator, chat), identical for every provider
- Reword the saboteur persona and any attacker role-play to an analyst/defender role; "exploit path" expressed as conditions and evidence (ADR-015 addendum 2); no request for working exploit code, payloads or weaponisation (remediator excluded)
- Classify provider policy blocks (Mistral 403 `guardrail_violation`, OpenAI content-filter/refusal shapes) as `provider_blocked` with provider, model and stage; never retry the same prompt; count them in telemetry
- UI: a blocked scan or chat turn shows a plain message naming the stage and lets the user pick another model and re-run; the result records the model that produced it; no silent switch
- Benchmark: block rate per model in the report
- Document each provider's official defensive-use route (engineer to supply or confirm from the provider's documentation; not assumed)

**Acceptance criteria:**
- [x] Every prompt builder includes the preamble (`tests/test_provider_blocks.py`: all nine model-calling agents and the chat; it is added in `core/llm.py`, so a new agent cannot omit it)
- [x] No prompt template contains attacker role-play wording or asks for working exploit code or payloads (test on the captured prompts, the chat prompt and both learning-context tables, including `memory/workspace_store.py`, which the pipeline really uses)
- [x] A fake Mistral 403 guardrail error and a fake OpenAI content-filter/refusal response are both classified `provider_blocked`; other errors are not (tests: guardrail 403, `content_filter`, `invalid_prompt`, refusals, filtered finish reasons, mid-stream error events; key, access, rate-limit, size, outage and connection errors are not blocks)
- [x] A blocked prompt is not retried with the same wording (test: one request per blocked call, including the continuation and recovery paths)
- [x] The scan UI and chat show a clear message and a model chooser after a block; the re-run result states its model (scan page: plain message and a "Choose another model" button that opens Settings, and the model name on the result; chat: the plain message with a hint to open Settings and choose another model. **Tested with fakes and a build; not checked in the browser against a real block**)
- [ ] Benchmark report shows block rate per model; Large 4 block rate after the change is measured against the 8 of 18 baseline and the target is agreed with the engineer. **Report built and tested** (`blocked: N of M scans`; older result files are read through the provider's error text, so the 8 of 18 baseline shows as blocked); **the Large 4 measurement and the target are open** (needs a Large 4 run)
- [ ] Recall and catastrophic recall after the change stay within an agreed margin of the pre-change baseline (rerun on the benchmark). **Open:** needs a benchmark run on this code (about $3 on mistral-medium); the margin is still to be agreed
- [~] Each provider's official defensive-use route is documented, or noted as none (`docs/provider-policies.md` lists Mistral and OpenAI as **not confirmed**: the engineer must supply them from the providers' documentation or accounts)

**Done 2026-11-22 (plan and report in `docs/harness/B-040/`; ADR-024 "As built" section):** `core/prompt_context.py`, `core/provider_block.py`, preamble and block handling in `core/llm.py`, stage tracking and block counting in `core/telemetry.py`, plain messages for scan, GitHub scan, remediation, chat and the pull-request check, model and provider on every result, reworded saboteur, chat and learning-context prompts, benchmark block rate. **Open:** the live Large 4 block rate and the recall check; the providers' defensive-use routes; the legacy Streamlit dashboard and `app.py` show a raw error on a block; a refusal returned as a normal answer is not detected; the remediator aborts at its first blocked fix; the authorisation question below.

**Open questions for the engineer:** (1) whether to ask the user to confirm they are authorised to assess a repository before a scan (the preamble claims it) - **deferred by the engineer on 2026-11-10; stays open in the backlog and is not part of the first implementation**; (2) whether an optional automatic fallback model is wanted later (not in scope now).

---

### B-041 · Line-Numbered Code for the Agents and a Line-Accuracy Metric `[x]` DONE — P1

**Priority:** P1 (engineer-approved 2026-11-09). **Found by:** the first baseline (B-026): the code reaches the agents without line numbers, so cited lines are guesses (a SQL injection at lines 31-33 was cited as 25-27; Large 4 cited functions and no lines at all). The old evidence-validity check only tests that the cited file exists and the line is inside it, so it could not see this.

**Scope:**
- `core/line_numbers.py` (NEW): `number_lines()` prefixes every code line with `N| `, restarting per file header, with a one-line marker telling the model the prefix is not code and to cite `path:line`; blank lines between files are not numbered
- `workflows/fmea_pipeline.py`: the surveyor, saboteur, linkage and controls agents receive the numbered text; the original text is still what is cached, fingerprinted and stored for the chat, so nothing downstream sees prefixes
- `agents/saboteur.py`: the `evidence` field now asks for `path:line` references plus a short quote
- `benchmarks/score.py`: `cited_lines()` and a `line_accuracy` metric (matched findings whose evidence cites the labelled lines within +/- 3); shown in the report

**Acceptance criteria:**
- [x] Every code line is numbered per file; numbering restarts at each file header; a header-like comment inside code does not restart it (tests)
- [x] The pipeline sends numbered code to the agents; the input text is untouched and the chat's stored sources are not numbered (tests)
- [x] Cited lines are parsed in the forms models use (`f.py:32`, `f.py:25-27`, `(lines 25-27)`, `line 9`, `#L40`, en dash, Windows paths) and checked against the labelled lines (tests)
- [x] Line accuracy of the pre-change baseline recorded: Medium 0.255, Large 4 0.0 (re-scored offline)
- [x] Re-run on the benchmark (Mistral Medium, 3 runs per repository, 2026-11-09): line accuracy 0.255 -> 0.78 and evidence validity 0.55 -> 0.98 at the same cost ($2.92 -> $2.96); recall 0.92 -> 0.90, precision 0.37 -> 0.36 and path accuracy 0.88 -> 0.82 moved by amounts within the noise of 3 runs; catastrophic recall 0.89 -> 0.81, entirely on `infra-deploy`, whose two catastrophic items sit in files the agents could not see until B-033, so those matches were keyword coincidences. No margin was formally agreed; the regression is explained by the scope gap and disappears in the next run. Raw runs in `benchmarks/results/`

**Known limits:** the linkage agent reads only the first 12,000 characters, and the prefixes shorten what fits; models can still cite wrong lines, which this metric now shows; a stricter check that the quoted code actually sits at the cited line arrives with B-028's mechanical evidence verification.

---
### B-033 · Scan Scope and Coverage Transparency `[~]` IN PROGRESS — phases 1-2 built; phase 3 paused at P2 on 2026-11-21 (dependency inventory partly replaced by SARIF import, B-045)

**Decision:** [ADR-021](decisions/ADR-021-scan-scope-and-secrets.md) (Accepted 2026-11-09). **Added by the 2026-10-24 backlog review.** **Phases:** 1 scope rule, manifest, budget and wider file types (built) - 2 secret redaction and deterministic reporting (built) - 3 lockfile dependency inventory, persisted per-project patterns, ledger cells (not started).

**Why:** The fetcher decides silently what the agents can see. Dockerfiles, `.env`, Terraform, Makefiles, `.github/workflows`, lockfiles and web templates (`.html`, `.vue`, `.svelte`, `.ejs`, `.j2`) never reach any agent, and beyond 300 KB of text the remaining files are dropped with only a marker inside the code. A coverage ledger (B-028) can only cover what was fetched, so these are invisible holes, in exactly the files where infrastructure and CI catastrophes live.

**Scope:**
- `core/github_fetcher.py` + new `core/scan_scope.py`: per-scan **scope manifest** (path, included/excluded, reason), stored with the snapshot and shown in the results ("N files examined, M not examined")
- Widen scope: Dockerfile*, docker-compose*, `*.tf`/`*.tfvars`/`*.hcl`, Makefile, `.github/workflows/*`, Kubernetes/Helm manifests, web templates, dependency manifests
- Lockfiles parsed into a dependency inventory (names, versions) instead of dumped as text
- No silent truncation: prioritise entry points, auth, data access and infrastructure first; list the rest as unexamined; unexamined files become `unresolved` ledger cells once B-028 exists
- Secrets: redact values in `.env`-style files and recognised credential patterns before any text goes to a model; deterministic check reports a committed secrets file
- Per-project include/exclude patterns, edited through the file-selection panel (B-005)

**Acceptance criteria:**
- [x] Every scan stores a scope manifest with an explicit reason for every excluded path *(in the scan result, so it is stored with the chat snapshot)*
- [ ] The results show examined / not examined counts and the list of unexamined files *(built in the scan page; not yet exercised in a browser)*
- [x] Dockerfile, compose, Terraform, GitHub Actions workflows, `.env*` and web templates are classified as in scope (tests on sample trees)
- [x] Secret values never appear in any prompt (test captures prompts for a repo containing a `.env` and an inline key); the key names are kept
- [x] A committed `.env` or private key is reported deterministically even if the model is never called (test)
- [x] A 600 KB repository produces a prioritised subset plus an explicit unexamined list, never a silent cut (test)
- [ ] Lockfiles parsed into a dependency inventory *(phase 3)*
- [ ] Per-project include/exclude patterns persisted and edited in the file-selection panel; today the panel's selection is recorded per scan as "not selected by the user" *(phase 3)*
- [x] *(added 2026-11-09)* Benchmark re-run after the change (Mistral Medium, 3 runs per repository, with B-041, 2026-11-09): all three scope-gap catastrophic items (`infra-001`, `infra-002`, `web-001`) are now found, catastrophic recall 0.81 -> **1.00**, recall 0.90 -> 0.96, path accuracy 0.82 -> 1.00, evidence validity 0.98 -> 1.00, line accuracy 0.78 -> 0.92, stability 0.83 -> 0.89; cost $2.96 -> $3.06 (+3%); precision 0.36 -> 0.39 (still capped by the 7-finding limit). Placement 0.96: one `web-templates` XSS finding was rated below High (severity under 9, so the B-034 floor does not apply). Raw runs in `benchmarks/results/`
- [ ] Include/exclude patterns persist per project and are honoured by the scan
- [ ] Lockfiles yield a dependency inventory available to agents; raw lockfile text is not sent
- [ ] Existing file selection (B-005), scans and chat keep working (regression tests)

---

### B-030 · Corrective and Preventive Remediation Agents; Retire 30-60-90 and Gantt `[~]` IMPLEMENTED 2026-11-22, cost measurement open — P2 (engineer-ordered after B-040)

**Decision:** [ADR-018](decisions/ADR-018-corrective-preventive-remediation.md). **Supersedes:** B-010.

**Why:** One SRE agent mixes fixing and preventing, costs the most, and invents timelines that delivery teams should own.

**Scope:** `Action` model; `agents/corrective_agent.py` and `agents/preventive_agent.py` (NEW, run in parallel per finding, preventive chosen by root-cause domain when available); remove `roadmap_90_day`, `roadmap_tasks` and their coercion, evaluator and judge rules; Mitigations page with Corrective and Preventive sections and urgency bands (now / next / later, ordering only); remediator consumes corrective `code_fix` actions; legacy Streamlit dashboard and tests updated; chat `get_scenario_detail` updated; compat mapping for stored results; B-010 closed.

**Acceptance criteria:**
- [x] Each finding has corrective actions and preventive actions, each with kind, target, verification, owner role and urgency band (`tests/test_actions.py`: coercion, both agents, parallel assembly)
- [x] No dates, day ranges or Gantt fields are generated or shown anywhere (test scans the code, prompts and UI sources; the new prompts are checked for time words; frontend build; no browser check)
- [x] The evaluator no longer requires Day 30/60/90 and has new rules: at least one corrective action with a verification, at least one preventive action, no action without a target
- [x] Preventive actions differ by root-cause domain in tests (architectural vs operational example; the pipeline passes no domain until B-029, so the model decides it)
- [x] The remediator generates diffs from corrective `code_fix` actions (existing remediator tests updated and green)
- [x] Old stored scans still render: `fixes` appear as corrective, `monitoring` and `resilience_upgrades` as preventive (backend mapping, chat, cache round trip, and the same mapping in `frontend/src/api.js`; not checked in a browser)
- [ ] SRE-related cost per scan is recorded before and after (B-021 telemetry) and not worse than before for the same input. **Open:** needs a live scan on this code (spend decision); estimate now counts two smaller calls per finding
- [x] B-010 is marked superseded; the 90-day roadmap UI and `agents/roadmap_agent` plan are removed from the backlog

---

### B-029 · Root-Cause Classification (Security / Architectural / Engineering / Operational) `[~]` IMPLEMENTED 2026-11-22, benchmark agreement open — P1 (engineer-chosen after B-030)

**Decision:** [ADR-016](decisions/ADR-016-root-cause-taxonomy.md)

**Why:** Users need to see the root of each problem to route it to the right owner and spot systemic patterns.

**Scope:** root-cause domain registry (rubric as data); Root-Cause Analyst agent (primary domain, contributing domains, root-cause chain, confidence); fields on the finding, registry and snapshot; badges and domain filter on Scenarios and Scoring pages; dashboard breakdown (share of risk by domain); chat tools expose domains; learning memory uses domains instead of keyword categories; works on today's findings and on B-028 findings.

**Acceptance criteria:**
- [x] Every new finding has a primary domain from the four, optional contributing domains, a root-cause chain and a confidence (`tests/test_root_cause.py`: analyst, coercion, pipeline result; one call per chunk of ten)
- [x] The rubric lives in a registry file; adding a domain needs no code change beyond the registry (test with a fifth domain)
- [ ] Benchmark root-cause agreement is recorded against `truth.json` (target set after baseline). **Open:** the runner now stores each finding's domain and the scorer already measures agreement (test); the number needs a live run
- [x] Scenarios page shows the domain badge and can filter by domain; the dashboard shows risk share per domain (build and source test; **not checked in a browser**)
- [x] The chat can answer "which problems are architectural?" from stored data (the scenario text and the detail tool carry the domain; tests)
- [x] `_extract_category` keyword matching is removed from the learning memory path; existing memory files still load (tests)
- [x] Old scans show "not classified" and do not error (cache load, chat text, interface default)
- [x] Unit tests with a fake model cover coerce/fallback when the model returns an unknown domain

---

### B-036 · Code Navigation Toolkit for Agents `[~]` IN PROGRESS — P1 (phases 0-2 done, tools in the chat; prerequisite of B-028 phase B)

**Decision:** Addendum to [ADR-015](decisions/ADR-015-goal-based-discovery.md); build-versus-adopt decided in [ADR-025](decisions/ADR-025-code-index-build-vs-adopt.md) (Accepted 2026-11-09). **Added by the 2026-10-24 backlog review.** **Phases:** 0 spike (done) · 1 Python index with receiver-aware call resolution · 2 Java, C#, TypeScript and the missing framework idioms · 3 tools registered with the chat and the verifier.

**Why:** The verifier must trace entry point → data flow → sink, but the only code tools are `read_file` and `search_code`. Without find-callers, find-definition, entry-point and sink lists, tracing is guesswork over text search and unreliable on large repositories. The same toolkit improves the chat (B-025) and underpins B-008 and B-013.

**Scope:**
- `core/code_index.py` (NEW): per-snapshot index of symbols (functions, classes, routes) with file/line; approximate call graph (callers/callees by name); Python through the standard `ast` module; other languages by text-based extractors with `confidence: low` until Tree-sitter grammars arrive (B-013)
- Entry-point detectors (FastAPI/Flask/Django routes, Express routes, CLI mains, scheduled jobs, queue consumers, webhooks) and **sink** detectors (SQL execution, subprocess, `eval`/`exec`, file write, outbound HTTP, deserialisation, template rendering, secrets access)
- Tools: `find_definition`, `find_callers`, `find_callees`, `list_entry_points`, `list_sinks`; same allowlist and size limits as the existing read-only tools; no file-system access beyond the stored snapshot
- Registered with the chat (B-025) and the verifier (B-028B); the index is built lazily per snapshot and cached

**Acceptance criteria:**
- [x] *(spike, engineer-approved 2026-11-09)* Build-versus-adopt compared on labelled Python, Java, C# and TypeScript repositories with a scored table (ADR-025)
- [x] *(spike)* Graphify and CodeGraph evaluated offline in isolated environments, not embedded; the in-house prototype reaches call recall 1.00 on all four languages, but call precision only 0.78-0.88 on Python/TypeScript until receiver-aware resolution lands
- [x] *(added)* Call precision 1.00 on the four spike repositories without losing recall (receiver-aware resolution)
- [x] *(added)* The eight-idiom entry-point probe passes (Django `urlpatterns`, ASP.NET minimal API, JAX-RS, route prefixes still missing) *(now a 15-fixture probe that also checks the route string and its prefixes: 15 of 15)*
- [x] *(added)* tree-sitter and the language wheels pinned in `requirements.txt`; no grammar or other download at run time
- [x] On test repositories the index finds FastAPI and Flask routes, callers across files, and sinks (unit tests)
- [x] Unsupported languages fall back to text search with `confidence: low` and a notice *(a notice naming the unparsed files and pointing to `search_code`; no per-result confidence flag yet)*
- [x] Tool outputs are bounded in size and cannot reach paths outside the snapshot (allowlist test, as in B-025)
- [x] Index build time for a 300 KB repository is recorded and stays within the agreed bound *(0.25 s for 307 KB in 630 files across the four languages; no bound was agreed)*
- [ ] The chat can answer "who calls this function?" using the tools
- [ ] With the toolkit the verifier's recall on the benchmark is measured against runs without it (B-026), and the difference is recorded here
**Phase 2 delivered (2026-11-10):** entry points for Django `urlpatterns` (`path`, `re_path`, `url`, `Class.as_view()`, `include` skipped), ASP.NET minimal APIs (`MapGet/MapPost/MapPut/MapDelete/MapPatch/MapMethods`, `MapGroup` prefixes, nested) and controllers (`[Route("api/[controller]")]` tokens, absolute `/` overrides), JAX-RS (`@Path` on class and method with the verb annotations) and Spring class-level `@RequestMapping` prefixes; route prefixes and mounts for FastAPI `APIRouter(prefix=)` and `include_router(..., prefix=)` (nested), Flask `Blueprint(url_prefix=)` and `register_blueprint` (the registration prefix replaces the blueprint's own), and Express `app.use("/api", router)` (nested, cycle-safe); `join_route`; string literals with prefixes such as `r"..."` are read correctly. The idiom probe grew from 8 to 15 fixtures and now checks each route string; all 15 are detected. `tests/test_code_index_entries.py` adds held-out shapes (nested mounts, multiple handlers, JAX-RS verbs, C# tokens and groups, single-argument `Map.get`, mount cycles); suite 444 passing.
**Phase 2 notes:** as before the fixtures are mine, so the held-out tests are the better evidence. Known gaps: a route registered on a router that is mounted from another file (cross-file mounts) is reported with its own prefix only; `router.route("/x").get(h)` chains, NestJS decorators, Flask `MethodView`, Spring `@GetMapping({"/a", "/b"})` (only the first path), `app.get("/x", a, b)` reports the last handler, and a two-argument call such as `cache.get("/key", default)` in JavaScript is a false positive. Further languages (Go, Ruby, PHP) are not started.

**Phase 1 delivered (2026-11-09):** `core/code_index.py` (tree-sitter index over `{path: text}` for Python, Java, C# and TypeScript/JavaScript: symbols, call edges with receiver-aware resolution, HTTP and main entry points, sql/file/command sinks, `find_definition`/`find_callers`/`find_callees`/`list_entry_points`/`list_sinks`); the five tools registered in the results chat with bounded output (40 results) and a notice for unparsed languages; tree-sitter and four grammar wheels pinned in `requirements.txt`; the spike adapter now wraps `core/code_index.py`. Resolution rules: a typed receiver resolves to its class's method; a receiver of a type that is not in the scanned code (framework or driver object, `express()`, `sqlite3.connect()`) makes no edge; a bare identifier of unknown type resolves by name only if the name is defined once; everything else stays unresolved. Spike repositories now score 1.00 on call recall and precision, entry points and sinks for all four languages (was 0.78-0.88 precision on Python/TypeScript with name-based edges). `tests/test_code_index.py` (held-out shapes the fixtures do not contain), `tests/test_code_index_tools.py`; suite 415+ passing.
**Phase 1 notes:** the held-out resolution tests passed on the first run and the fixtures were used to tune the rules, so treat 1.00 as 'covers these shapes'; the entry-point idiom probe is still 5 of 8. Known gaps: inheritance and interfaces (a call through a base type is unresolved), dependency-injected fields without a visible initialiser or type, generics, dynamic dispatch, lambdas assigned to variables, route prefixes. The chat prompt now mentions the tools; a live model run that uses them to answer 'who calls this function?' has not been done yet. Phase 2 adds the missing idioms (Django `urlpatterns`, ASP.NET minimal APIs, JAX-RS) and further languages.

**Phase 0 delivered (2026-11-09):** `benchmarks/index_repos/` (four small labelled repositories: Python/FastAPI, Java/Spring, C#/ASP.NET, TypeScript/Express, each with 7 call edges, 3 entry points and 5 sinks; truth generated from anchors), `benchmarks/index_spike/` (scorer, in-house tree-sitter prototype, Graphify and CodeGraph adapters, runner, idiom probe, stored results), `tests/test_index_scorer.py` and `tests/test_index_inhouse.py` (skips when tree-sitter is not installed), ADR-025.
**Spike findings:** neither candidate provides sinks and their entry-point coverage is thin (CodeGraph routes only; Graphify none); both resolve callees to definitions better than a name-based index (precision 1.00), which is the main work for phase 1; Graphify's cross-file method edges are heuristic (tagged INFERRED); the in-house fixtures were written alongside its rules, so its 1.00 entry and sink scores show the rules fit the fixtures, and the idiom probe (5 of 8) is the better generalisation check. Index time on a 300 KB repository is still unmeasured.


---

### B-031 · Finding Identity, Lifecycle and Lock Semantics `[x]` DONE 2026-11-21 (see open points) — P1, order 6 (moved up 2026-11-21: needed by B-012, B-028 phase 0, B-045, B-011)

**Decision:** [ADR-019](decisions/ADR-019-finding-identity-and-locks.md). **Revises:** parts of ADR-003 and B-001.

**Why:** Locks keyed by name and sharing the cap do not fit uncapped, verified discovery, and users want to know what got fixed or regressed.

**Scope:** stable finding identity (threat class + surface + sink anchors, embedding fallback); lifecycle states (new, confirmed, fixed, regressed, accepted, unresolved) with the causing scan; locked findings keep scores but never limit discovery; "locked but now refuted" shown for confirmation; migration of existing registry rows; chat tool and dashboard for "what changed since last scan".

**Acceptance criteria:**
- [x] 7 locked findings plus a newly introduced vulnerability: the new one is reported (`tests/test_finding_lifecycle.py::test_seven_locked_findings_plus_a_new_vulnerability_reports_the_new_one`; the real run_fmea with scripted agents)
- [x] Same code returns identical results from the cache; changed code keeps locked scores and expert adjustments (existing tests green; `test_changed_code_keeps_locked_scores_and_expert_adjustments`; a cache hit also applies the lifecycle rules and refreshes the stale lifecycle fields)
- [x] A finding refuted after a code fix becomes a `fixed` candidate shown for confirmation, not silently dropped or kept (tests; browser check: the panel on the scan page lists it with Confirm fixed / Still present, and the history records who confirmed). **Caveat:** "refuted" means the single-pass scan did not reproduce it; no real model was run, so how reliably the new prompt keeps still-present findings is unmeasured (B-026 benchmark re-run needed)
- [x] A fixed finding that returns becomes `regressed` (tests, including a revert served from the cache)
- [x] Migration maps existing registry rows without losing locked scores (test on a hand-built old-schema database. **Not proven on a copy of a real database:** the real `fmea.db` has no scenario rows, so migrating a copy was vacuous; old rows count as `confirmed` and learn their identity when a scan reproduces them)
- [x] Identity survives a pure rename of the scenario text and a file move (tests; ambiguous or generic quotes are never matched)

**Done 2026-11-21 (plan and report in `docs/harness/B-031/`; ADR-019 amended):** `core/findings.py` (identity, states); lifecycle columns and `finding_events` history in `memory/db.py`; `memory/scenario_registry.py` (identity match, guarded transitions, fix candidates); saboteur prompt and cap (locked findings do not count against it); `workflows/fmea_pipeline.py`; `GET /api/workspace/{id}/findings`, `POST …/findings/state` (security engineers and admins, actor recorded); "changes since the last scan" panel with Confirm fixed on the scan page. **Open:** chat tool for "what changed" (not built); a dashboard view beyond the scan-page panel; identity from threat class and anchors (B-028); behaviour with a real model not measured; `regressed` stays until a person acts; prompt text includes finding names that come from model output on scanned code (existing injection route, names not sanitised); unlock keeps history but starts a fresh `new` finding.

---

### B-028 · Goal-Based Discovery Engine (Inventory, Hunt, Prove, Cover) `[~]` PHASE 0 IMPLEMENTED 2026-11-21; PHASE B FIRST SLICE (exploit paths across components) IMPLEMENTED 2026-11-22; rest of B and A, C, D P1 (engineer-pulled forward 2026-11-22 for the demo and B-052)

**Decision:** [ADR-015](decisions/ADR-015-goal-based-discovery.md). **Depends on:** B-026 (measure), B-027 (profile and system map), B-031 (identity and locks before phase D).

**Why:** Make sure every part of the attack surface is examined against every applicable threat class, every hypothesis ends in an evidenced verdict, and nothing catastrophic is silently dropped.

**Phases (each shippable and re-measured on B-026):**
- **0. Cap and scale (pulled forward 2026-11-21, P1):** `max_failure_modes` no longer limits what is reported (locked findings never take a new finding's place, with B-031); repositories above the scope budget are processed in prioritised batches (entry points, auth, data access, infrastructure first) instead of sampled, with unprocessed files listed; cost estimate shown before a scan whose estimate exceeds today's single pass. Acceptance: 7 locked findings plus a new vulnerability reports all 8 (test); a 1 MB benchmark repository is fully processed or lists what was not (test); Quick depth keeps today's cost on the existing benchmark (re-run recorded); recall and precision on B-026 not worse than the last recorded run.

  **Phase 0 status (2026-11-21, plan and report in `docs/harness/B-028/`):** [x] 7 locked plus a new vulnerability reports all 8 (`tests/test_discovery_phase0.py`, real `run_fmea` with scripted agents, no cap) · [x] a 1 MB repository is fully processed in batches, or the files not processed are listed (tests at scope, route and manifest level, including failed downloads and secret redaction in every batch) · [x] a single-batch scan makes the same model calls as before (call-count test) · [x] the estimate (typical and upper) is shown before a multi-pass scan (browser check on the real `anthropic-sdk-python` repository: 5 passes, about 58 calls, roughly $2.90 and up to a higher figure, against $0.63 for one pass; cancelled before spending) · [ ] **Quick depth keeps today's cost on the existing benchmark (re-run recorded)** and [ ] **recall and precision on B-026 not worse than the last recorded run**: both need real model runs (`make bench`, which spends provider credit; the Mistral key is expired), so they are **unverified**, and the saboteur prompt changed in B-031 as well. Do not treat phase 0 as proven until they are recorded. **Built:** `plan_batches`, batch-aware `build_scan_input` (`core/scan_scope.py`), `core/batch_merge.py`, `core/estimate.py`, multi-batch `run_fmea` with chunked shared agents and a 30-plan remediation limit, no-cap API defaults, preview estimate and confirmation dialog. **Open:** depth setting and USD budget guard (phase D); the estimate assumes seven findings per batch and rough token sizes; cached re-scans still show the estimate; every scan makes one extra tree listing (preview), which counts against GitHub's unauthenticated rate limit; findings found only by combining batches (cross-batch links) are not related; scans of chosen files stay one pass without an estimate; the UI cannot lower `max_batches`.

  **Phase 0 benchmark evidence (2026-11-22, mistral-medium-latest, reasoning off, 6 repositories; result files in `benchmarks/results/`):** overall recall / precision / catastrophic recall / cost per full run. Baseline (2026-11-09, 3 runs): 0.92 / 0.37 / 0.89 / $2.92. Same code, capped at seven findings, two repeats of 3 runs: 0.98 / 0.40 / 1.00 / $3.05 and 0.94 / 0.38 / 0.96 / $3.16. **No cap (this change), 2 runs: 0.97 / 0.35 / 1.00 / $2.29.** Recall and catastrophic recall are not worse; precision is 0.35 against 0.37 to 0.40 (within the spread of the repeats, but at the low end; the no-cap run reports more findings, up to 10 per repository); the no-cap cost per run is lower than the capped runs, so the Quick-depth cost criterion holds on this benchmark. Evidence limits: two runs against three, one model, run-to-run variation is visible between the two cap-7 repeats, and the saboteur prompt changed in B-031 and B-040 after the baseline. The runner option `--max-failure-modes` was added for this comparison.
- **B0. Verifier slice (added 2026-10-24):** the exploit verifier and the exploit goal / path-step schema (ADR-015 addendum 2) applied to the existing saboteur findings, with attempt log and mechanical evidence check; no inventory yet; re-measured on B-026
- **A. Inventory, threat registry, coverage ledger:** structured attack-surface inventory (two independent passes, unioned), threat-class registry with variant playbooks (data file), coverage ledger persisted per scan; no change to scoring yet
- **B. Hunters and exploit verifier:** per-cell hypothesis generation over relevant code via the read-only code tools; verifier tries every playbook variant before refuting; attempt log; mechanical evidence verification; verdict confirmed / refuted / unresolved
- **C. Catastrophic pass and chain composer:** pre-mortem from the profile's catastrophic outcomes; independent second verification before refuting any potential severity >= 9; compound-path search across confirmed findings
- **D. Convergence, budgets, parallelism:** stopping rule (no open cells and one stagnant "what did we miss" pass), USD/call/time budget with residual-risk reporting, scan depth setting (quick / standard / deep) with cost estimate, concurrent hunters and verifiers, live coverage progress, findings no longer capped

**Phase B first slice, 2026-11-22 (design: ADR-015, ADR-032; plan and report in `docs/harness/B-028/`):** the scan can run in a `discovery="paths"` mode (the Scan page's "Deep scan" option, `discovery` on both scan requests): `core/component_map.py` builds from the code index a map of files (routes, sinks, guard-like files), calls between files, and links by network position (a service that makes outbound requests and the servers it could reach, for example a localhost-only admin service); it cuts the map into packets of connected files within a byte budget and lists the code files no packet contains. `agents/path_hunter.py` asks one focused question per packet for exploit paths that cross components; `agents/path_verifier.py` checks every claimed path (quoted code must exist and line numbers are corrected without a model; a path whose quotes are mostly missing is refuted without a model call; otherwise one sceptical call looks for defences); verified and uncertain paths become findings (`exploit_path`, `path_status`) and go through the normal stages (controls, scoring, root cause, actions, audit); the Findings page shows the steps. **Limits:** in this mode locked findings from earlier scans are not carried over; packets are made around files with routes, sinks or guard-like names (every code file when the project has none); link detection by network position is a heuristic (outbound-request patterns and `run`/`listen` calls); a scan is slower and costs more calls.
**Acceptance criteria for this slice:**
- [x] The component map, packets and the network-position link are built without a model (tests: `tests/test_component_map.py`)
- [x] The hunt prompt shows connected files and a map, asks for cross-component paths and carries no hint of any known flaw (tests)
- [x] A path with invented code is refuted without a model call; line numbers are corrected from the files; a provider block is never swallowed (tests: `tests/test_path_discovery.py`)
- [x] Verified paths flow through the normal stages as findings; refuted ones do not; counts and unhunted files are reported; a project with nothing to hunt falls back to the brainstorm and says so (pipeline tests)
- [x] The Scan page offers the deep scan, requests carry the mode, and the Findings page shows each step (JS tests)
- [x] On the seeded `chain-api` repository (an SSRF in a public service that reaches an unauthenticated localhost-only admin service), a Large 4 scan reports the whole chain as one confirmed Critical finding with both steps cited (two live runs: the first, before the network-position link existed, reported only the SSRF; the second found the chain; about $0.04 and one minute)
- [ ] Measured on the real-code set against the earlier workflow with the same model (runs held back with the B-046 results; to be re-run with the other models under B-052)
- [x] A library with no routes, sinks or guard-like names is read in packets of connected files, every code file a seed (2026-11-22, library mode; test in `tests/test_component_map.py`)
- [x] The Deep scan option is offered in every state where a scan can start (never scanned, scanned before, pasted code without a repository); it was first only on the never-scanned state, so a project with earlier scans had no way to tick it (found by the engineer, 2026-11-22; `frontend/src/__tests__/ScanPage.test.jsx`)
- [ ] Locked findings carried across scans in this mode; hunts for guard-like files wired only through configuration tables beyond the file-level link

**Acceptance criteria:**
- [ ] Every scan stores a coverage ledger; each cell ends confirmed, refuted (with cited controls), not_applicable (with reason) or unresolved
- [ ] No scan result silently omits a confirmed finding because of a count cap; `max_failure_modes` no longer limits reporting
- [ ] Every confirmed finding has an attempt log and evidence quotes; a test with a fabricated quote shows the finding is downgraded to `unverified`
- [ ] A hypothesis with potential severity >= 9 is never finally refuted by a single verifier (test with a fake model)
- [ ] Unresolved cells (budget or ambiguity) are listed as residual risk at the top of the results, catastrophic ones first
- [ ] The chain composer finds the compound catastrophic path in the benchmark repo built for it
- [ ] Recall and catastrophic recall on B-026 meet the targets set after the baseline, with precision not worse than baseline by more than the agreed margin
- [ ] Budget guard: a scan never exceeds its configured USD ceiling by more than one in-flight call; reaching it yields residual risk, not an error
- [ ] Quick depth reproduces today's behaviour and cost (regression test)
- [ ] Works through the model-agnostic LLM layer on Mistral Large 4 and OpenAI request shapes; models without tool calling fall back to whole-file context with a notice
- [ ] The UI shows coverage (examined / not examined), the attempt log per finding, and live progress; wall-clock for the benchmark deep scan is recorded and within the agreed bound
- [ ] Existing scans, chat and proposals keep working on old and new results (compat tests)
- [ ] *(added 2026-10-24)* Hunters, verifiers and the composer receive code only as delimited untrusted data; the adversarial benchmark repository does not suppress or alter findings (B-026)
- [ ] *(added)* Files that were in scope but unexamined (B-033) appear as `unresolved` ledger cells and in the residual-risk list
- [ ] *(added)* The cost estimate before a Deep scan and the USD budget guard ship with this item (moved from B-032), so Deep is never available without them
- [ ] *(added)* Hypothesis sources include deterministic checks (B-033 secrets) and, later, cross-component patterns (B-009) and prior chains (B-019)
- [ ] *(added)* The learning memory's count-based aggression level is no longer used (see B-035)

---

### B-035 · Agent Roster Migration `[ ]` PROPOSED — P2 (paused 2026-11-21; alongside B-028 phase B)

**Decision:** [ADR-022](decisions/ADR-022-agent-roster-after-goal-based-discovery.md). **Added by the 2026-10-24 backlog review.**

**Why:** The programme redesigns discovery, classification, context and remediation but leaves the controls assessor, scenario linkage, actuary, validator, judge, remediator, chat and learning memory without a stated future; several now duplicate or contradict the new agents.

**Scope (each keeps a Quick-depth path where noted):**
- Controls assessor folded into the verifier (controls on the path and gaps become finding fields); linkage replaced by the chain composer plus anchor-based grouping
- Actuary scores verified findings using the exploit narrative, observed controls and the profile's catastrophic outcomes
- Validator re-scoped to calibration review with code access and the ADR-020 guardrails
- LLM judge rubrics (data) for discovery quality, attempt logs, refutation reasoning, corrective and preventive action quality
- Remediator closes the loop: the verifier re-attempts the exploit variants against the patched code (`fix_verified` / `fix_not_effective`), replacing the full re-scan for before/after RPN
- Chat tools: coverage ledger, attempt log, residual risk; proposals to re-open a refuted finding for re-verification and to reclassify a root-cause domain
- Learning memory: root-cause domains instead of keyword categories; coverage/yield instead of the aggression counter

**Acceptance criteria:**
- [ ] In Standard and Deep depth no standalone controls-assessor or linkage call is made; controls and gaps are present on every verified finding (test)
- [ ] Quick depth reproduces today's agents and cost (regression test)
- [ ] The actuary prompt for a verified finding contains the exploit narrative and the profile's catastrophic outcomes (prompt test)
- [ ] The validator receives code access and cannot breach the severity guardrails (test)
- [ ] The judge rubric covers the new artifacts and loads from a data file (test)
- [ ] After a generated patch the remediator reports `fix_verified` or `fix_not_effective` from the verifier's re-attempt and no full re-scan runs (test with fake model); the result updates the finding lifecycle (B-031)
- [ ] The chat can answer "what was not examined?" and "why was X refuted?" from stored data, and a user can ask it to propose re-opening a refuted finding (the user clicks Apply, as in B-025)
- [ ] `_extract_category` keyword matching and the aggression counter are no longer used; existing learning-memory files still load
- [ ] Benchmark (B-026) shows no regression in precision after each migration step

---

### B-032 · Pipeline Observability, Cost Estimate and Budget Guard for the New Stages `[ ]` PROPOSED — P2 (paused 2026-11-21 with B-028)

**Depends on:** B-028.

**Why:** More agents mean more cost and failure modes; users keep control only if they can see and bound them (B-021, B-023, B-018).

**Scope:** telemetry spans per hunter/verifier/composer; live spend (the *pre-scan cost estimate and budget guard moved into B-028 phase D* on 2026-10-24 so Deep never ships without them); evaluator rules for coverage, evidence-verification rate, refuted/confirmed ratio, drift in findings between scans; dashboard panels.

**Acceptance criteria:**
- [ ] Per-stage cost and duration are visible for the last scan (inventory, hunters, verifiers, composer, remediation)
- [ ] Evaluator flags: coverage below target, evidence-verification rate below target, unresolved catastrophic cells, large drift versus the previous scan
- [ ] Telemetry keeps working for old scans and the chat (agent `chat`) unchanged
- [ ] Tests cover estimate arithmetic, budget stop and the new evaluator rules

---

## Later — P2

### B-004 · Scan History Page — *absorbed into B-048 phase 1 (P1) on 2026-11-21*
**Why:** Users cannot see previous scan runs for a project. There is no RPN trend, no way to compare two scans, and no record of when a risk was first detected.

**Scope:**
- New "History" sidebar tab (project scope only; `step: 'history'`)
- Table: Scan date | Files scanned | Risks | Critical | Avg RPN | ⚡ Cache / 🔬 Fresh | New scenarios
- Click a row to restore that scan's results across all pages
- RPN trend sparkline (avg RPN across scans) using data already stored in `scanHistory` localStorage
- Backend: `GET /api/history/{workspace_id}` → `get_all_scans()` from `memory/db.py`

**Acceptance criteria:**
- [ ] History tab visible in sidebar when a project is selected
- [ ] Table lists all scans for the project with correct metadata
- [ ] Clicking a past scan loads its results on Scenarios / Scoring / Mitigations pages
- [ ] RPN sparkline shows trend over last N scans

> **Re-scope note (2026-10-24):** read history from the stored scan snapshots in SQLite (B-025) rather than browser localStorage, and add a "what changed" column from finding lifecycle states (new / fixed / regressed, B-031). Open since the first sprint; schedule after B-031.

---

### B-008 · Interface-Aware Incremental Scanning (AST Extractor)
**Why:** Scanning large codebases with full LLM pipeline on every rescan is expensive. The AST extractor identifies only functions whose interface or body changed since the last scan. Unchanged functions inherit locked scenarios at zero LLM cost.

**Scope:**
- `core/ast_extractor.py` — `extract_interfaces(code, prev_code) → ChangedSurface`
- `ChangedSurface`: list of changed function names + signatures + call-graph neighbours
- `fmea_pipeline.py` — pass `ChangedSurface` to saboteur; saboteur generates scenarios only for changed functions
- UI indicator: "Incremental scan — {N} functions changed since last scan"

**Acceptance criteria:**
- [ ] `extract_interfaces()` correctly identifies changed functions via AST diff
- [ ] Pipeline skips unchanged functions (locked scenarios reused)
- [ ] LLM call count is proportional to changed functions, not total file size
- [ ] Scan result merges incremental results with locked results from DB

**ADR:** ADR-004 (already written — this is the implementation)  
**Note:** User has deferred this. Confirm priority before starting.

> **Re-basing note (2026-10-24):** this item assumes the saboteur generates scenarios for changed functions. Under goal-based discovery (B-028) the unit of work is a coverage-ledger cell, so incremental scanning must become *re-verify the cells whose anchors changed plus re-inventory the diff*, and ADR-004 needs a revision. Also depends on B-036 (code index) and B-013. Still deferred by the user; re-confirm before starting.

---

### B-009 · Level 3 Memory — Cross-Component Pattern Recognition
**Why:** If `checkout_service.py` and `auth_service.py` both have SQL injection vulnerabilities, the system should proactively flag `payment_service.py` when it is first scanned — even before a vulnerability is found there.

**Scope:**
- `memory/pattern_store.py` — `PatternCluster`: group semantically similar scenarios across components in the same project
- On new scenario registration, check similarity against all scenarios in the same project
- React — "Pattern Alert" badge: "3 other components have a similar SQL injection scenario"

**Acceptance criteria:**
- [ ] Cross-component similarity check runs on every new scenario registration
- [ ] Pattern alert surfaces in Scenarios page when threshold is exceeded
- [ ] No false positives for unrelated vulnerability types

**ADR:** ADR-005 (Level 3 row)

> **Re-basing note (2026-10-24):** becomes a *hypothesis source* for the hunters of B-028 ("this pattern was confirmed in A, check B") and uses finding identity from B-031.

---

### B-019 · Attack Chain Memory — Cross-Scan FMEA Knowledge Base

**Why:** Every scan starts from zero for a new customer or project. Yet many attack chains are structurally similar across systems — SQL injection via an unvalidated API parameter, secrets in environment variables, missing circuit breakers on downstream calls. If the system accumulates memory of confirmed attack chains across all scans, new scans can be seeded with high-confidence prior art — reducing LLM exploration time, increasing first-scan quality, and building a proprietary FMEA dataset that compounds in value over time.

This is different from the existing scenario registry (which deduplicates within a workspace). This is a **cross-workspace, cross-customer knowledge base** of attack chain patterns.

**How it works:**
1. After each validated scan (eval score ≥ 0.7), extract attack chains where `confidence ≥ 0.75`
2. Embed each attack chain using the same embedding model as the scenario registry
3. Store in a shared `attack_chain_library` table (anonymised — no customer name, repo URL, or file paths; only the pattern and its FMEA metadata)
4. When a new scan starts, retrieve the top-K most similar attack chains from the library (cosine similarity)
5. Pass retrieved chains to the saboteur agent as few-shot examples: *"In similar systems, this type of failure was observed..."*

**Scope:**
- `memory/attack_chain_library.py` — `save_chain(chain_embedding, chain_text, rpn, s, o, d, component_type)`, `retrieve_similar(embedding, top_k=5, threshold=0.80)`
- `memory/db.py` — `attack_chain_library` table: `(id, embedding_blob, chain_text, component_type, rpn, s, o, d, scan_count, last_seen_ts, is_anonymised)`
- `workflows/fmea_pipeline.py` — on scan start, retrieve top-5 similar chains and inject into saboteur prompt as few-shot context
- `workflows/fmea_pipeline.py` — on scan completion (eval score ≥ 0.7), save high-confidence chains to library
- Privacy: no PII, file names, repo URLs, or customer identifiers stored in the library — only the attack chain text and FMEA scores
- React Dashboard — "Knowledge Base" card: total attack chains in library, top component types, chains contributed by this workspace

**Acceptance criteria:**
- [ ] `attack_chain_library` table exists with embedding storage and metadata
- [ ] High-confidence chains (confidence ≥ 0.75, eval ≥ 0.7) are persisted after each successful scan
- [ ] New scan retrieves top-5 similar chains and injects them into the saboteur prompt as few-shot context
- [ ] Retrieval adds no more than 200ms to scan startup (pre-embedding lookup)
- [ ] No customer-identifying data stored in the library (privacy test: assert no repo URLs or file paths in stored records)
- [ ] Dashboard shows library size and this workspace's contribution count

**ADR:** Requires new ADR extending ADR-005 (Level 4 memory — cross-workspace knowledge, opt-in for cross-customer sharing)  
**Dependency:** B-018 (observability) recommended first — need quality signal to know which chains are trustworthy enough to save

> **Re-basing note (2026-10-24):** retrieved chains seed the B-028 hunters (and the chain composer), not "the saboteur prompt", which Standard and Deep depth retire. Stored chains should carry the root-cause domain (B-029) and verification status, and only *confirmed* chains should be saved.

---

### B-020 · Confidence-Driven Improvement Loop

**Why:** The validator already produces a confidence score and verdict for every scenario. These signals are written to `eval_history` and displayed in the UI — but they are never used to improve the system that generated them. Low-confidence patterns reveal where prompts are under-specified, FMEA rules are ambiguous, or the attack chain is structurally weak. Closing this feedback loop — without touching the current agent setup — turns every scan into a self-improvement signal.

**Design principle:** No agent prompts are changed automatically. The loop **surfaces improvement suggestions** to the engineer, who approves changes before they go live. This preserves trust and determinism.

**How it works:**
1. After each scan, identify scenarios where `confidence < 0.65` or `is_realistic = False`
2. Cluster low-confidence scenarios by failure type and component type
3. Run a lightweight analysis agent: *"Given these low-confidence FMEA scenarios and their validator verdicts, what is the most likely root cause of the low confidence — vague attack chain, uncalibrated RPN, or missing business context?"*
4. Produce a structured `ImprovementSuggestion`: `{agent: 'saboteur', area: 'attack_chain_specificity', suggestion: '...', evidence_scenario_ids: [...]}`
5. Store suggestions in `improvement_suggestions` table (never auto-applied)
6. React: "Quality Insights" panel in Dashboard — list of open suggestions with evidence; engineer can mark as "Applied" or "Dismissed"

**Scope:**
- `agents/improvement_analyst.py` — reads low-confidence scenarios from the last scan; clusters by type; calls LLM with the validator verdicts as input; returns `ImprovementSuggestion[]`
- `memory/db.py` — `improvement_suggestions` table: `(id, scan_id, agent_target, area, suggestion_text, evidence_ids, status, created_ts)`
- `workflows/fmea_pipeline.py` — run `improvement_analyst` as a post-scan step (async, non-blocking — does not delay scan result delivery)
- `api/routers/improvements.py` — `GET /api/improvements/{ws_id}` (open suggestions), `PATCH /api/improvements/{id}` (mark applied / dismissed)
- React Dashboard — "Quality Insights" panel:
  - Count of open suggestions
  - List: agent target + area + suggestion text + scenario evidence count
  - "Applied" / "Dismiss" buttons; applied suggestions show timestamp
- **No agent prompts are modified by this system** — suggestions are advisory only

**What the improvement loop covers:**
| Area | Example suggestion produced |
|---|---|
| Saboteur prompt | "Attack chains for `database` components lack specific exploitation steps — add concrete SQL/ORM examples to the saboteur prompt" |
| Actuary RPN calibration | "Severity scores for `data_loss` scenarios are consistently 2 points above validator expectations — review Severity rubric for data-loss class" |
| SRE fix steps | "Fix steps for `auth` components do not include token rotation — add to SRE prompt checklist" |
| Validator rules | "Validator marks `race_condition` scenarios as unrealistic despite high RPN — clarify realistic threshold in validator rules" |

**Acceptance criteria:**
- [ ] `improvement_analyst` runs after every scan (async, does not block results)
- [ ] Suggestions stored in DB with correct agent target, area, and evidence scenario IDs
- [ ] Dashboard Quality Insights panel lists open suggestions with evidence
- [ ] Engineer can mark suggestions as Applied or Dismissed; status persists
- [ ] No prompt or rule is ever automatically modified — all changes are manual and engineer-approved
- [ ] Suggestions are generated only when at least 2 low-confidence scenarios share a common pattern (avoid noise from single outliers)

**Dependency:** B-018 (observability/telemetry) provides the quality trend data that makes improvement suggestions more targeted

> **Re-basing note (2026-10-24):** the agent targets in the table (saboteur prompt, SRE prompt) become hunter, verifier, root-cause analyst, corrective and preventive agents. Evidence for suggestions should include verification outcomes and refutation reasons from B-028, not only validator confidence.

---

### B-010 · Gantt / 90-Day Remediation Roadmap — *Superseded by B-030 (ADR-018 accepted 2026-11-22); not to be built*
**Why:** The SRE agent already produces `roadmap_90_day` data per failure mode. A consolidated Gantt view gives executives and risk managers a time-boxed delivery plan from the FMEA output — Day 30 Visibility → Day 60 Controls → Day 90 Automation.

**Scope:**
- `agents/roadmap_agent.py` — aggregate per-scenario roadmap items into a portfolio-level `RoadmapItem` list
- React Dashboard — Gantt chart grouped by phase (Visibility / Controls / Automation)
- Export: "Download Roadmap as CSV"

**Acceptance criteria:**
- [ ] Roadmap agent produces non-overlapping phases from the SRE plans
- [ ] Gantt chart renders correctly for 5–20 failure modes
- [ ] CSV export contains all columns needed for board distribution

> **Status (2026-11-22):** Superseded: B-030 removed the 30/60/90 roadmap and Gantt this item would visualise.

---

### B-011 · PDF / DOCX Report Export `[ ]` APPROVED — P1, order 14 (moved up 2026-11-21: auditors and boards need a deliverable; depends on B-031)
**Why:** Stakeholders who don't use the app need a shareable deliverable. A one-click export covering the executive summary, KPI cards, risk table, and mitigation plan covers this without requiring access.

**Scope:**
- "Export Report" button on Dashboard page
- PDF sections: Business Context, KPI summary, Failure Scenarios table, Risk Scoring, Mitigation Plan
- Use skill `pdf` or `docx` for generation

**Acceptance criteria:**
- [ ] Export button triggers download of a formatted PDF/DOCX
- [ ] Document includes all key FMEA outputs for the selected project
- [ ] Readable without access to the app

> **Re-basing note (2026-10-24):** the mitigation section exports corrective and preventive actions (B-030), not a roadmap, and should include coverage, residual risk and the catastrophic watchlist (B-028, B-034).

---

## Strategic — P3

| # | Item | Notes |
|---|---|---|
| → | **B-012 · CI/CD integration** — *moved to P1 order 8 on 2026-11-21 (pull-request check: comment new or regressed findings, fail on new catastrophic ones; needs B-015, B-031, B-043)* | Block PR merge if new Critical risks introduced. `POST /api/ci/check` returns pass/fail + risk delta. *(2026-10-24: use Standard depth with a budget; fail on new or regressed S ≥ 9 findings (B-034) and on unresolved catastrophic cells (B-028); needs B-031.)* |
| [ ] | **B-013 · Multi-language AST support** (TypeScript, Java, Go) | Extend `core/ast_extractor.py` with Tree-sitter grammars. Detect language from file extension. *(2026-10-24: also feeds the code index of B-036, whose non-Python extractors are text-based until then.)* |
| [ ] | **B-014 · IDE integration** (VS Code extension) | Right-click a function → "Run FMEA on this function". Inline risk annotations as diagnostics. |
| → | **B-015 · Authentication + multi-user support** | *Moved to P0 on 2026-11-21; full item under "Now — go-to-market foundation".* |
| → | **B-016 · Slack / Teams alerting** — *moved to P1 order 16 on 2026-11-21 and widened to Jira / Linear tickets with status synced back* | Webhook POST when new Critical risk registered or eval score drops. Configurable per workspace. *(2026-10-24: also alert on regressed findings (B-031), new S ≥ 9 findings (B-034) and unresolved catastrophic cells (B-028).)* |
| [ ] | **B-017 · Level 4 memory — cross-customer anonymised patterns** | Opt-in. Anonymised embedding sharing across opted-in workspaces. Requires privacy review. See ADR-005. |

---

## Assumptions and constraints

- New work needs engineer approval of priority and of any architecture decision (ADR in `docs/decisions/`) before implementation starts.
- Effectiveness claims are measured against the labelled benchmark (B-026); no scan-quality improvement is declared done without a before/after measurement.
- B-015 (authentication) is a hard dependency for any external beta or multi-user use. Until then, persona permissions are enforced in the UI only. It is P0 from 2026-11-21.
- From 2026-11-21 the go-to-market build order at the top of this file decides what is next; the scan-effectiveness programme resumes after the P1 list. New architecture choices in that order (ADR-026 deployment, ADR-027 sign-in, ADR-028 SARIF) are Draft until the engineer accepts them, and their items do not start before that.
- B-008 (incremental scanning) is deferred by user decision; do not start without re-confirming, and rebase it on the coverage ledger first (see its note).
- B-006 was superseded by B-018; B-010 was superseded by B-030 (ADR-018 accepted).
- B-019 (attack chain memory) and B-017 (cross-customer patterns) need a privacy review and an ADR extending ADR-005 before implementation.
- B-020 is advisory only: no agent prompt or rule is ever auto-modified.
- Verification in the discovery engine is static reasoning with checked evidence; running exploits in a sandbox is out of scope for the first release.
- The default scan depth is Standard; Deep is opt-in under a cost estimate and a hard USD budget; Quick keeps today's single pass.

---

## Proposed 2026-12-05 — pending engineer review (B-079..B-088; ADR-037..040 drafted; supersedes the 2026-12-04 draft)

Four clusters. Cluster D is new: the ontology and identity foundation from the 2026-12-05 review of ontology-driven knowledge graphs (Netflix scale approach), which clusters A and C now depend on. All items are product-general; the widely-used OSS project scanned during development appears only as a reference fixture.

### B-087 · FMEA ontology as code + triple/Turtle export of the registry `[x]` DONE 2026-12-05 (both parts; chains exported when B-079 creates them) — P1, *ADR-040 Accepted 2026-12-05*

**Why:** the scan-time world (components, findings, chains) and the planned live tier (events, cases, incidents) do not share a schema or entity identity; B-083's event-to-code join would recreate the "same thing called application, service or cluster" problem. An ontology as code (versioned, PR-reviewed, validated by tests) is the shared, machine-readable agreement; triple/Turtle exports make results deterministic and diffable.

**Scope:** per ADR-040: `docs/ontology/` with the `fmea:` vocabulary (types Project, Workspace, Component, CodeLocation, TrustBoundary, DataStore, Secret, Finding, Chain, Detection, TelemetryEvent, Incident, Remediation, Evidence; predicates with controlled vocabularies including the ADR-037 preconditions/effects and the ADR-016 root-cause domains); concepts (TBox) vs instances (ABox) separation; validation constraints as tests in CI; triple + Turtle + JSON-LD export of findings, chains and scans; documented mappings to SARIF (ADR-028), CBOM (B-080), OCSF (B-081).

**Acceptance criteria:**
- [x] ADR-040 accepted before implementation (engineer, 2026-12-05)
- [x] Ontology versioned as code; changes only via PR with validation tests green (B-058 CI) — part 1: `tests/test_ontology.py::test_vocab_matches_the_latest_version_lock_entry` and `test_version_lock_versions_are_unique_and_increasing` prove the version-bump discipline (vocabulary or controlled-vocabulary change without a new `VERSIONS.lock` entry fails CI). "Only via PR" is a repository setting, which the tests cannot prove
- [x] Registry export: every finding/chain exports as triples + Turtle; identical rescans produce byte-identical Turtle (determinism test) — part 1: serializer determinism on fixtures. Part 2: `tests/test_ontology_export.py` runs the real pipeline: every registry finding and every finding of a stored scan exports in triples, Turtle and JSON-LD under its B-061 `finding_id` (`test_every_registry_finding_exports_under_its_id_in_all_three_formats`, `test_every_finding_of_a_stored_scan_exports_with_its_child_records`, `test_scan_and_registry_agree_on_finding_identity`); two scans on two independent databases give byte-identical output (`test_identical_runs_give_byte_identical_exports`) and rescans into the same registry (`test_a_rescan_into_the_same_registry_exports_byte_identical_turtle`: ids and scores are unchanged by the first rescan, whose only change is the real `new` to `confirmed` state step of ADR-019; later identical rescans are byte-identical); scripted agents, the real pipeline and registry; output parses as RDF (`test_exports_parse_as_rdf_and_agree`, and part 1's rdflib tests). **Chains do not exist until B-079, so none are exported**; the serializer already accepts the `Chain` type and `confidence`/`hasStep`/`hasEvidence` predicates, so B-079 only supplies chain triples. Stored scans export identity, name, S/O/D, root-cause domain and lifecycle state; the registry export has no root-cause domain (the registry rows carry none); child records other than scores and root cause (remediation plans, evidence) are not exported yet
- [x] Adding a root-cause domain (ADR-016) changes no instance records (test) — part 1: `test_adding_a_domain_changes_no_instance_output`
- [x] Validation rejects a triple violating the type system (negative test) — part 1: `test_validator_rejects_type_violations` (16 cases), `test_serializers_refuse_invalid_triples`
- [x] Report in `docs/harness/B-087/` (`report.md`, parts 1 and 2)

**Part 1 DONE 2026-12-05:** `docs/ontology/` (vocab JSON, README, VERSIONS.lock), `core/ontology.py` (validator, `finding_uri` seam, triples/Turtle/JSON-LD), `tests/test_ontology.py`. No B-061 code or API route touched; catalog gating, resolver and degree caps stay in B-088.

**Part 2 DONE 2026-12-05:** `finding_uri(finding_id)` now builds the URI from B-061's `finding_uri_token` (no `TODO(B-061)` left); `registry_triples` and `scan_triples` export the registry and stored scans; serializers made linear (5,000 findings: Turtle 6.9 s to 0.12 s) after measuring, guarded by `test_export_time_is_linear_not_quadratic`. Cardinality and range limits were not needed by any criterion and stay unbuilt.

**Delivery split (engineer, 2026-12-05):** B-087 starts now in parallel with B-061. Part 1 (now): `docs/ontology/` vocabulary, TBox/ABox split, validation tests, triple/Turtle/JSON-LD serializer over a finding-URI function. Part 2 (after B-061 lands): finding URIs from the B-061 stable `finding_id`, then the determinism and export criteria on real registry data.

### B-088 · Identity and catalog layer: gated URIs + customer asset inventory import `[ ]` PROPOSED — P1, ADR first (ADR-040) — prerequisite for B-083

**Why:** identity first. Code is ground truth for what code does (ADR-006), but the estate (cloud resources, SaaS, IAM, non-repo services) exists only in the customer's catalog; without it, entity resolution between our graph and runtime events is fuzzy and unvalidated strings pollute the graph.

**Scope:** per ADR-040: stable gated URIs for all entities (finding ids from B-061, component map from ADR-006/025, project registry); customer asset inventory import (CMDB/CSV/JSON) as an ordered, best-effort enricher; catalog gating before any entity is created; entity-resolution service resolve(event or code location) to URI, used by B-083; node degree caps; conflicts logged for human resolution.

**Acceptance criteria:**
- [x] Every entity carries a type and a catalog-gated URI (test) — `tests/test_b088_catalog.py::test_a_minted_uri_has_the_type_of_its_class_and_is_stable`, `::test_every_entry_of_a_built_catalog_has_a_type_matching_its_uri_and_a_source`, `::test_the_gate_accepts_cataloged_entities_and_rejects_everything_else_with_a_logged_reason`
- [x] At least two fixture inventory formats ingested; unmapped entries rejected and logged, never created as entities (test) — `::test_the_csv_fixture_is_ingested_and_unmapped_rows_are_rejected_with_reasons`, `::test_the_json_fixture_is_ingested_...`, `::test_a_rejected_row_never_becomes_an_entity`, `::test_the_import_route_stores_entities_and_logs_rejections_...`
- [x] resolve() maps a fixture runtime event to the correct code-location URI (test) — the B-083 prerequisite — `::test_resolve_maps_an_event_by_inventory_id_to_the_code_component_and_keeps_the_estate_uri`, `::test_resolve_maps_a_stack_frame_to_the_code_location_of_the_finding_and_otherwise_to_the_file`, `::test_resolve_never_guesses`
- [x] Degree cap: a ubiquitous component (auth middleware fixture) does not dominate the graph (test) — `::test_an_auth_middleware_called_by_sixty_handlers_keeps_the_cap_and_nothing_else_loses_an_edge`
- [x] Report in `docs/harness/B-088/`

### B-079 · Exploit-chain composition across findings (linker) + real-repo eval fixtures `[x]` DONE 2026-12-06 (phases a-d; the eval-suite criterion moved to B-098 phase 2) — P1 (ADR-037 accepted 2026-12-05; depends on B-087, done)

**Why:** findings are scored and registered independently (ADR-015/019/020), so per-finding RPN cannot express chains. The reference-fixture scan showed two failure modes composing into a higher-impact chain (a CI release-path compromise laundered into a signed, transparency-logged release) and one root cause reported twice under different framings. The general lesson: findings need structured preconditions/effects, and composition needs eval fixtures from real code.

**Scope:** per ADR-037 (revised): linker agent emitting only ontology-validated triples (ADR-040), with confidence + per-edge file:line evidence on every edge, degree caps, path cap 4, path_verifier rejecting unevidenced edges, chain scoring, cut-point ranking into the remediator, Turtle export of chains; eval fixtures: at least three public repos at commits with published advisories (aligns with B-046); add Go to the tree-sitter index (extends ADR-025).

**Acceptance criteria:**
- [x] ADR-037 (revised) and ADR-040 accepted before implementation (engineer, 2026-12-05; ADR-037 decision 6 changed: synthetic fixtures now, real repositories with the B-046 baselines later)
- [x] Every edge/chain is a validated triple with confidence and file:line evidence stored (test) *(phase a, schema level, vocabulary 0.6.0: `tests/test_ontology.py` chain tests; storage by the linker in phase c); c1: triples are built and validated by the linker module (`test_every_edge_and_chain_is_a_validated_triple_with_confidence_and_evidence`); stored in the scan result by c2)* *(c2, 2026-12-06: the scan stores them in `result["chains"]["triples"]`, `tests/test_b079c2_linker_stage.py::test_the_scan_result_carries_chains_and_their_counters`)*
- [x] LLM output violating the schema is rejected and retried, never stored (negative test) *(c1, 2026-12-06: `tests/test_b079c1_chain_linker.py`, 6 invalid shapes, one retry, nothing stored)*
- [x] Turtle export of chains is byte-stable across identical rescans (test) *(d, 2026-12-06: `tests/test_b079d_chain_outputs.py::test_the_turtle_export_is_byte_stable_across_identical_rescans`; route `GET /api/scans/{scan_id}/chains.ttl`)*
- [x] *(phase b, 2026-12-06)* Go in the tree-sitter code index, `tree-sitter-go==0.25.0` pinned (`tests/test_b079b_go_index.py`, fixtures `tests/fixtures/code_index_go/`)
- [x] Each **synthetic** fixture repo reproduces its labelled findings with correct file:line evidence (tests); *(c1: `test_edges_carry_file_line_evidence_that_exists_and_a_confidence`)* the advisory-labelled public repositories are evaluated later with the B-046 baselines
- [x] Linker composes at least one multi-finding chain per synthetic fixture, rejects a planted impossible edge (negative control), and reproduces the retagged-action chain (positive control) *(c1: `tests/chain_fixtures.py`, three repos; 11 tests fail when the evidence check is removed)*
- [x] Chain scoring and cut-point ranking per ADR-037; remediator orders fixes by chain weight; before/after in in-memory rescan *(c1 scoring and cut points; d: `test_fixes_are_applied_by_chain_weight_then_rpn`, `test_each_fix_reports_the_chain_weight_before_and_after_the_in_memory_rescan`; chain diagram in the scan view, `frontend/src/__tests__/ChainDiagram.test.jsx`)* **Amended 2026-12-06:** chain Occurrence is the minimum of the members' (ADR-037 decision 4, with the fixture numbers); **fix ordering decided 2026-12-06 (engineer): greedy marginal** (ADR-037 decision 5 amended; `tests/test_b079e_fix_order.py`; each fix reports what it removes; numbers in the report)
- [x] ~~Eval suite (ADR-032) passes with the synthetic fixtures included~~ **Moved 2026-12-06 (engineer) to B-098 phase 2** (the agent evals runner, lane R); the report is in `docs/harness/B-079/`. The synthetic fixtures run in the normal suite (`tests/chain_fixtures.py`); the advisory-labelled public repositories are evaluated with the B-046 baselines

### B-080 · Crypto inventory and PQC readiness scan phase (crypto_scanner) `[ ]` APPROVED 2026-12-05 — P1, *ADR-038 Accepted 2026-12-05, two phases; lane N items N1 and N3*

**Why:** the product has no cryptographic visibility: scans find failure modes in code and CI, but not which algorithms are used where or whether they are quantum-ready. FIPS 203/204/205 are finalized, RFC 9180 standardizes hybrid KEM, NIST IR 8547 / CNSA 2.0 set transition expectations; buyers increasingly require a CBOM and quantum-readiness posture per project and per portfolio.

**Scope:** per ADR-038 (revised): `crypto_scanner` phase for any scanned repo (deterministic pass over the code index + dependency manifests vs OSV/GHSA and `govulncheck`; LLM for context only, constrained to validated triples); CryptoInventory as ontology instances; rescan drift alerts; the standards table as versioned ontology TBox data; CBOM export per scan/release mapped to the ontology; agility policy per project (`allowed_algorithms`, `require_pq_for_new_data`); remediator test stubs (ACVP KATs, interop, downgrade rejection, fuzz); PR-check gate on deprecated primitives.

**Acceptance criteria:**
- [x] ADR-038 (revised) and ADR-040 accepted before implementation (engineer, 2026-12-05)
- [x] Inventory correctness on at least two fixture repos with known crypto usage, with file:line (tests) — phase 1: `tests/test_crypto_scan.py::test_inventory_of_the_*_fixture_repo_has_exact_places`
- [x] Rescan after a simulated algorithm change raises a drift finding (test) — phase 1: `test_a_rescan_after_an_algorithm_change_raises_a_drift_finding`, `test_a_real_pipeline_run_stores_the_inventory_and_the_next_scan_reports_drift`
- [x] Standards table is versioned ontology data (FIPS 203/204/205, RFC 9180, NIST IR 8547, CNSA 2.0) and cited by findings — phase 1: `test_every_algorithm_and_finding_cites_a_standard_the_ontology_defines` and the `VERSIONS.lock` test in `tests/test_ontology.py` at 0.2.0
- [x] CBOM export per scan (JSON), schema-checked, mapped to `fmea:` crypto types — phase 1: `tests/test_cbom.py`
- [x] CBOM export per release (phase 2): a named, immutable freeze of the latest stored inventory, schema-valid, OSV results in `vulnerabilities` — `tests/test_b080_phase2b.py::test_a_release_freezes_the_latest_stored_inventory_as_a_valid_cyclonedx_document`, `::test_a_release_never_changes_and_its_label_cannot_be_reused`
- [x] Remediator emits KAT/interop/downgrade/fuzz stubs for a PQC migration finding (test) (phase 2): deterministic templates that fail until filled in — `::test_stubs_exist_for_each_quantum_vulnerable_use_in_the_language_of_its_file_and_are_deterministic`, `::test_every_python_stub_fails_when_run_so_it_cannot_pass_as_evidence`
- [x] PR check fails on a new use of a deprecated primitive (MD5/SHA-1, RSA for new encryption) (test) — phase 1: `tests/test_pr_check.py::test_a_new_use_of_a_deprecated_primitive_fails_the_check_with_file_line_and_citation` and four neighbours
- [x] Report in `docs/harness/B-080/` (`report.md` phase 1, `report-phase2a.md`, `report-phase2b.md`, `report-phase2c.md`)

**Phases (ADR-038, accepted 2026-12-05):**
- **Phase 1 (deterministic, no model calls and no network at scan time):** inventory, drift, standards table, CBOM per scan and the PR-check criteria. It also adds the `Algorithm` and `CryptoAsset` classes to the ontology with a version bump.
- **Phase 2 (after B-063 and B-073):** the remediator-stubs criterion, CBOM per release, the model context pass, the OSV/GHSA/`govulncheck` enrichers, the quantum-exposure rating (a separate rating, decided 2026-12-05) and the agility policy.
- **Phase 2a (built 2026-12-05, PR split approved by the anchor):** the `crypto` stage (after `root_cause`), the bounded model context pass as validated triples, manifest versions, the OSV enricher (best effort, `FMEA_OSV_LOOKUP`, default on, decided 2026-12-05), vocabulary 0.3.0. Tests: `tests/test_b080_phase2a.py`. **Phase 2b (built 2026-12-05):** agility policy (API only, `projects.crypto_policy`, enforced each scan), deterministic remediator stubs, CBOM per release (`cbom_releases`); tests `tests/test_b080_phase2b.py`. **Phase 2c (built 2026-12-05):** quantum exposure as a separate per-asset rating (engineer's option 1; register severities unchanged; revisit after pilots), vocabulary 0.4.0; tests `tests/test_b080_phase2c.py`. All B-080 criteria are now ticked.
- [x] *(rider, 2026-12-06)* Tests never make an outbound call: autouse guard on `urllib.request.urlopen` (`tests/test_b080_no_network.py`)

### B-081 · Live tier foundation: telemetry ingest + OCSF normalizer + ontology mapping `[ ]` PROPOSED — P2, ADR first (ADR-039, revised 2026-12-05; depends on B-087)

**Why:** the product is scan-time only. Continuous monitoring of a customer's live estate needs a telemetry plane that does not try to out-sensor EDR/SIEM: ingest via existing sensors' APIs/exports and normalize to OCSF, then map to `fmea:TelemetryEvent` triples so one correlation engine sees one schema, for any customer estate.

**Scope:** collectors/webhooks per source, credentials scoped per ADR-027; OCSF normalization in the pipeline; mapping to ontology TelemetryEvent; retention and PII redaction extending `FMEA_SOURCE_RETENTION_DAYS` semantics; residency per ADR-026.

**Acceptance criteria:**
- [ ] ADR-039 (revised) and ADR-040 accepted before implementation
- [ ] At least three source types ingested with fixtures and tests
- [ ] Events stored OCSF-normalized and emitted as validated TelemetryEvent triples; PII redaction verified (test)
- [ ] Retention and residency enforced (config + tests)

### B-082 · Detection packs emitted per scan, for any repo `[ ]` PROPOSED — P2 — depends on B-079 (ADR-037)

**Why:** findings and chains are inert after scoring. Compiling each scan into parameterized detections (Sigma rules + SIEM query templates referencing that repo's own workflows, artifact names, entry points, exec'd binary names, pinned tags) plus watchlists (upstream action-tag moves, OSV advisories on its dependencies, CBOM algorithms, release/attestation events, transparency-log monitors) makes the static map executable at runtime.

**Scope:** detection-pack generator after the linker; detections stored as `fmea:Detection` entities; Sigma export + per-SIEM query templates; watchlist service; dual execution mode (export to the customer's SIEM, or evaluate on the ingested stream).

**Acceptance criteria:**
- [ ] A fixture repo yields a detection pack: one Sigma rule per chain, parameterized with its own identifiers, stored as Detection triples (tests)
- [ ] Tag watch alerts when a referenced upstream action tag moves (fixture test)
- [ ] Sigma export validates (generic format test); SIEM templates render

### B-083 · Correlation engine: join runtime events to the code graph via gated URIs `[ ]` PROPOSED — P2 — depends on B-081, B-082, B-087, B-088

**Why:** code-aware correlation is the differentiator: an event joined to a code location by catalog-gated URI (not fuzzy name matching) is classified as a known failure mode (chain preconditions matched) or an anomaly, and the case carries why (quoted missing check, file:line), impact (blast radius, tier per ADR-017/020) and a confidence value. Generic SIEM correlation cannot do this because it has no code graph and no shared identity.

**Scope:** event-to-code-location join via the ADR-006 graph and the B-088 resolver; classification against chain preconditions (ADR-037); case creation as `fmea:Incident` triples with dedup vs the registry; portfolio-level cross-project correlation (same actor/IOC across projects).

**Acceptance criteria:**
- [ ] A fixture event maps via gated URI to the correct code location and chain (test)
- [ ] Case shows why (broken check + quote), impact (assets, tier, data classes) and confidence (test + browser check)
- [ ] Unmapped anomalies surface as new hunt goals for the discovery agents (test)

### B-084 · Predictor: baselines + intel-driven occurrence recalibration `[ ]` PROPOSED — P3 — depends on B-083

**Why:** prediction without heavy ML first: anomaly baselines per asset/user/job, ATT&CK technique mapping on findings, and intel feeds (CISA KEV, OSV/GHSA, tag watch, log monitors) raising the Occurrence of matching findings, emitted as triples with audit trail, with the ADR-020 floors unchallenged.

**Scope:** statistical baselines; ATT&CK mapping on findings; intel ingest recalibrating Occurrence with reason stored; heavy ML deferred until the loop proves itself.

**Acceptance criteria:**
- [ ] A KEV listing for a scanned repo's dependency raises the matching finding's Occurrence on the next evaluation, reason stored as a triple (test)
- [ ] Out-of-baseline events are flagged with contributing signals stored (test)

### B-085 · Response: playbooks, tickets, containment with approval gates `[ ]` PROPOSED — P2 — depends on B-083

**Why:** response closes the loop. Playbooks are templated by finding class (supply-chain, secrets, injection, crypto-downgrade, signing-ceremony) with repo-specifics from the scan; destructive steps (disable workflow, revoke token, isolate host, quarantine artifact) require human approval and are audited. Chains remain analysis artifacts, never execution instructions (ADR-024).

**Scope:** ticket creation (Jira/Linear) with evidence and file:line; webhook to existing SOAR or a built-in minimal responder; containment via SCM/cloud IAM/EDR APIs; approval workflow and audit trail per ADR-027; cases stored as Incident triples.

**Acceptance criteria:**
- [ ] A chain-matched case auto-creates a ticket with evidence, impact, confidence and playbook (test)
- [ ] Containment without approval is refused and logged (test)
- [ ] Approved containment calls the target API (fake server test)

### B-086 · Feedback loop: incidents and human reasoning to evals; remediation verified by rescan `[ ]` PROPOSED — P2 — depends on B-083, B-085, B-068

**Why:** every incident is a held-out eval case (ADR-032), and the reasoning behind it (why this fix, which hypotheses were ruled out) is the most valuable knowledge we do not store today. Remediation is verified by rescan, not assertion: the closed loop that separates this product from point-in-time scanners and alert-only SIEM/SOAR.

**Scope:** incident records as `fmea:Incident` triples linked to finding/chain ids, including human reasoning triples (fix chosen, alternatives ruled out, approver) and outcome events (B-068); occurrence/realism recalibration; new hunt goals for unmapped anomalies; "fixed" only after a passing rescan shows the chain broken; all in the audit trail.

**Acceptance criteria:**
- [ ] Incident attached to a chain recalibrates its Occurrence with reason stored as a triple (test)
- [ ] A remediated finding blips to verified only on a passing rescan (test)
- [ ] An incident stores the human reasoning (fix chosen, ruled-out hypotheses) and it is retrievable in the case view (test + browser check)
- [ ] An unmapped incident creates a discovery hunt goal and appears in evals (test)
