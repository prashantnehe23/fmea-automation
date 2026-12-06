# ADR-046: Outcome Signal from Human Decisions and the Triage-Acceptance Metric

**Status:** Accepted (engineer, 2026-12-06; answers under Decided)  **Date:** 2026-12-06  **Backlog:** B-068 (extends [ADR-005](ADR-005-memory-architecture.md); uses [ADR-045](ADR-045-agent-decision-trace-and-fixture-evals.md))  **Builds on:** [ADR-019](ADR-019-finding-identity-and-locks.md) (finding lifecycle), [ADR-041](ADR-041-stable-finding-id.md) (`finding_id`), [ADR-033](ADR-033-fix-proposals-from-stored-scans.md) (fix decisions), [ADR-027](ADR-027-authentication-roles-and-repository-access.md) (who may decide)

## Context
Learning memory counts the system's own output (`memory/learning_memory.py`). People's decisions are recorded but never read back:
- `finding_events` (lifecycle changes with `actor` and `note`): a person sets a finding `fixed`, `confirmed` ("Still present" on a fix candidate) or `accepted` (risk accepted); scans move findings between `new`, `confirmed`, `fix_candidate` and `regressed` by rule.
- `adjustments`: a person changes a finding's S/O/D with a justification (`source` manual or chat, `adjusted_by`).
- `chat_proposals`: the results chat proposes a change and a person applies or dismisses it.
- `audit_events`: fix decisions (`fix_accepted`, `fix_edited`, `fix_rejected`), stored as text.
The pilot's success metric, the share of findings that people accept as real, cannot be computed. ADR-045 now records which agent produced and changed each finding; this ADR records what people then did with it.

**A gap this ADR must name:** there is no way for a person to say "this is not a real finding". The states a person can set are `fixed`, `confirmed` and `accepted` (`core/findings.py::MANUAL_TARGETS`). Every human triage decision therefore reads as the finding being real, so an acceptance rate computed from today's decisions would be 100% by construction.

## Decision (proposed)
1. **An outcome event is written at each decision.** Table `outcome_events(id, workspace_id, finding_id, scan_id, signal, polarity, source, actor, agent, confidence, detail, at)` (a migration). One event per decision, written in the same place the decision is already recorded (the finding state route, the adjustment route, the fix decision route, the chat proposal apply and dismiss routes), in the same transaction as the decision where one exists. `finding_id` is the stable id (ADR-041); `actor` is the signed-in username, as `finding_events.actor` is; `detail` holds numbers only (scores, deltas), no text.
2. **A closed list of signals.** `source` is `human` (a signed-in person), `automated` (a lifecycle rule of a scan) or `self` (the system's own output, not yet decided).

   | signal | polarity | source | when |
   |---|---|---|---|
   | `confirmed_real` | positive | human | a person sets `confirmed` ("Still present") |
   | `risk_accepted` | positive | human | a person sets `accepted` (they acknowledge it is real) |
   | `fixed_by_person` | positive | human | a person sets `fixed` |
   | `dismissed_not_real` | negative | human | a person sets `dismissed` (decision 3) |
   | `score_raised`, `score_lowered`, `score_kept` | positive, negative, positive | human | an adjustment against the actuary's recorded score (ADR-045 `score_set`); `kept` when the person re-enters the same S/O/D |
   | `fix_accepted`, `fix_edited` | positive | human | a fix proposal accepted as proposed or after the person's edits |
   | `fix_rejected` | negative | human | a fix proposal rejected |
   | `proposal_applied`, `proposal_dismissed` | positive, negative | human | a chat proposal decided |
   | `not_reproduced`, `reappeared` | neutral | automated | a scan moved the finding to `fix_candidate`, or back to `confirmed` / `regressed` |

   Automated signals are stored (a later person's decision is read against them) but never counted in the acceptance metrics.
3. **A way to say "not a real finding" (needs the engineer's decision, see Question 1).** A new manual target `dismissed`, shown as "Not a real finding". A dismissed finding keeps its row and identity, is hidden from the default findings list and totals, is not reported as new by later scans or by the pull-request check, is not given to the saboteur as a finding to reproduce, and can be reopened by a person (to `confirmed`). Without it the metric cannot be computed; with it the change is small (one state, one button, the lifecycle tables list it) but it is a behaviour change to the lifecycle of ADR-019, so it is proposed here and not assumed.
4. **Which agent.** Each event carries `agent`: the stage that produced the thing the person judged, from ADR-045's trace (`item_created` for a finding: `saboteur`, `paths` or `import`; the actuary for a score adjustment; `sre` for a fix; `chat` for a chat proposal). So acceptance can be shown per agent and per model and prompt version, and ADR-045's performance view gains its production ground truth. A finding with no trace (created before ADR-045) has `agent` empty.
5. **The metrics, defined once.** Over a window (default 90 days) and per project:
   - **Triage acceptance** = findings whose latest human triage signal is positive (`confirmed_real`, `risk_accepted`, `fixed_by_person`) divided by findings with any human triage signal (those plus `dismissed_not_real`). The latest decision per finding counts, so a changed mind counts once.
   - **Score agreement** = findings whose latest adjustment is `score_kept` or `score_lowered` by at most one step in each of S, O and D, over findings adjusted. (Shown beside, not part of, acceptance.)
   - **Fix acceptance** = `fix_accepted` + `fix_edited` over those plus `fix_rejected`, by decision (each decision counts: a finding can have several proposed actions).
   Below five decided findings the Overview shows the counts and says "too few decisions for a rate" instead of a percentage.
6. **Levels: it measures the agents, not people (engineer's question answered 2026-12-06).** The metric is shown per project (to its members, on the Overview) and aggregated across the organisation by agent, model and prompt version (to administrators and security leads, on the Agent performance page, ADR-045). There is no per-person view and no ranking of people. The username on an event is for audit only and no route returns acceptance by person.
7. **No backfill: count from the day it ships (engineer, 2026-12-06).** Existing decisions in `finding_events`, `adjustments`, `chat_proposals` and `audit_events` are not turned into events. The agent-level numbers will come from labelled benchmark and eval runs across many repositories (B-046, ADR-045), not from triage events; the triage events measure how people respond to findings in their own projects from now on.
8. **Learning memory is not changed here.** The backlog says learning memory is weighted by outcome only after this ADR is accepted. Proposed: this item stores and shows outcomes; weighting the saboteur's learning context, or the actuary's priors, by outcome is a separate item after a pilot has enough decisions, because a few decisions by one person would steer every later scan (a feedback loop with a small, biased sample) and the weighting itself needs an eval (ADR-045) to show it helps.
9. **Retention and access.** Events hold ids, a username, numbers and closed names: kept as long as the project, deleted with it. They follow project membership (ADR-027 / B-064): a member reads their project's metrics; the cross-project view is for administrators and security leads (decision 6).

## Alternatives considered
- **Derive on read from `finding_events`, `adjustments`, `chat_proposals` and `audit_events` instead of a table.** No double write, retroactive for free. Rejected: fix decisions live as text, chat decisions in a third table, and "against the actuary's recorded score" needs the trace; one table with a closed signal list is the one thing B-067, ADR-045's view and a pilot report can query.
- **Treat "accepted risk" as not accepted.** It would make a rate computable without a new state, but a person who accepts a risk is saying the finding is real; counting it against the system would punish a correct finding.
- **Use the score a person lowers a finding to as the false-positive signal** (for example severity 1). A proxy that nobody would recognise as "I disagree that this is real"; an explicit action is clearer and cheaper to explain.
- **Backfill from existing rows.** Proposed in the draft; the engineer chose to count from the day it ships (decision 7).
- **Weight learning memory now.** The signal would exist before we know it is representative; see decision 8.
- **An external analytics tool.** A new service and customer decisions leaving the install (ADR-026).

## Consequences
- A table (migration, no backfill), one write at each of five decision sites, and a read route for the Overview; the dismissed state touches `core/findings.py` (states, manual targets, expected names), the registry reads, the PR check's "known findings" and the findings page.
- Outcomes depend on people using the controls; a project where nobody triages shows "too few decisions", which is true.
- Acceptance by agent is only as good as ADR-045's attribution (older findings have none).
- A person's username is stored on an event (as it already is on `finding_events`), so a deleted user's decisions remain by name; retention is the project's.

## Decided (engineer, 2026-12-06)
1. **The "Not a real finding" action (`dismissed`) is added inside B-068**, as drafted; ADR-019 is amended for the lifecycle change.
2. **The metric definitions are accepted as drafted:** the latest decision per finding counts, accepted risk counts as a real finding, score agreement is shown beside the metric, fix acceptance is accepted plus edited over all decided fixes, no percentage below five decided findings, a 90-day window.
3. **No backfill**: counting starts the day it ships (decision 7 changed).
4. **Accepted:** no learning-memory weighting in this item; members see their own project's numbers; administrators and security leads see the per-agent view; events carry the username.
5. **Levels:** the metric measures the agents, not people: per project for members, aggregated across the organisation by agent, model and prompt version for administrators and security leads, no per-person view or ranking (decision 6).

## As built (B-068, 2026-12-06)
- `outcome_events` (migration 11) is written in the sinks that already record the decision, in the same transaction: `memory/db.py::set_scenario_state` (the finding lifecycle: a person's `confirmed`, `accepted`, `fixed` and `dismissed`, and the scan's automated `not_reproduced` and `reappeared`), `save_adjustment` (the score signal, against the actuary's recorded score from the trace, else the registry's score), the fix decision route (`fix_accepted`, `fix_edited`, `fix_rejected`) and the chat proposal apply and dismiss routes. A chat proposal that changes a score writes the proposal event and, through `save_adjustment`, the score event.
- `agent`, `model` and `prompt_version` come from the trace (ADR-045): the stage of the finding's `item_created` event, with the model and prompt digest of that run's span; score events belong to `actuary`, fixes to `sre`, chat proposals to `chat`.
- The routes: `GET /api/projects/{project_id}/outcomes` (members) and `GET /api/outcomes/by-agent` (administrators and security leads); the Agent performance page shows the per-agent acceptance beside the other numbers.
- `dismissed` is a manual target (`core/findings.py`); the registry keeps its row, a scan that reports it again does not change its state, the saboteur is not asked to reproduce it, and the pull-request check treats it as known. The findings page hides dismissed findings behind a "Show dismissed" toggle. The Overview's findings count and the navigation counts still include them (not changed in this item).
