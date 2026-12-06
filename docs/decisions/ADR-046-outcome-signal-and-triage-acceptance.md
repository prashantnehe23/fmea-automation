# ADR-046: Outcome Signal from Human Decisions and the Triage-Acceptance Metric

**Status:** Draft (awaiting the engineer)  **Date:** 2026-12-06  **Backlog:** B-068 (extends [ADR-005](ADR-005-memory-architecture.md); uses [ADR-045](ADR-045-agent-decision-trace-and-fixture-evals.md))  **Builds on:** [ADR-019](ADR-019-finding-identity-and-locks.md) (finding lifecycle), [ADR-041](ADR-041-stable-finding-id.md) (`finding_id`), [ADR-033](ADR-033-fix-proposals-from-stored-scans.md) (fix decisions), [ADR-027](ADR-027-authentication-roles-and-repository-access.md) (who may decide)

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
6. **Where it is shown.** The project Overview (the dashboard page) shows triage acceptance, fix acceptance and the counts behind them, for members of the project; the same numbers by agent, model and prompt version join ADR-045's Agent performance page (administrators and security leads).
7. **History.** A one-time backfill derives events from existing rows: `finding_events` with a human actor, `adjustments` (the original S/O/D is taken from the registry row's first scores where no trace exists), `chat_proposals` with a decision. Fix decisions in `audit_events` are text and are not parsed: they count from the day this ships. Backfilled events carry `confidence` 0.5 and a `backfilled` flag in `detail`; metrics count them.
8. **Learning memory is not changed here.** The backlog says learning memory is weighted by outcome only after this ADR is accepted. Proposed: this item stores and shows outcomes; weighting the saboteur's learning context, or the actuary's priors, by outcome is a separate item after a pilot has enough decisions, because a few decisions by one person would steer every later scan (a feedback loop with a small, biased sample) and the weighting itself needs an eval (ADR-045) to show it helps.
9. **Retention and access.** Events hold ids, a username, numbers and closed names: kept as long as the project, deleted with it. They follow project membership (ADR-027 / B-064): a member reads their project's events and metrics; the cross-project view is for administrators and security leads.

## Alternatives considered
- **Derive on read from `finding_events`, `adjustments`, `chat_proposals` and `audit_events` instead of a table.** No double write, retroactive for free. Rejected: fix decisions live as text, chat decisions in a third table, and "against the actuary's recorded score" needs the trace; one table with a closed signal list is the one thing B-067, ADR-045's view and a pilot report can query.
- **Treat "accepted risk" as not accepted.** It would make a rate computable without a new state, but a person who accepts a risk is saying the finding is real; counting it against the system would punish a correct finding.
- **Use the score a person lowers a finding to as the false-positive signal** (for example severity 1). A proxy that nobody would recognise as "I disagree that this is real"; an explicit action is clearer and cheaper to explain.
- **Weight learning memory now.** The signal would exist before we know it is representative; see decision 8.
- **An external analytics tool.** A new service and customer decisions leaving the install (ADR-026).

## Consequences
- A table and a backfill (migration), one write at each of five decision sites, and a read route for the Overview; the dismissed state touches `core/findings.py` (states, manual targets, expected names), the registry reads, the PR check's "known findings" and the findings page.
- Outcomes depend on people using the controls; a project where nobody triages shows "too few decisions", which is true.
- Acceptance by agent is only as good as ADR-045's attribution (older findings have none).
- A person's username is stored on an event (as it already is on `finding_events`), so a deleted user's decisions remain by name; retention is the project's.

## Questions for the engineer
1. **Add the "Not a real finding" action (`dismissed`)** as proposed, inside B-068? Without it the triage-acceptance metric cannot be computed (it would be 100%). If you prefer a separate item first, B-068 ships only the events and fix acceptance.
2. **The metric definitions** in decision 5 (latest human decision per finding; accepted risk counts as accepted; five decided findings before a percentage; a 90-day window): OK, or other numbers?
3. **Backfill** history from existing rows (decision 7), with the original scores taken from the registry where no trace exists: yes, or start counting from the day it ships?
4. **Learning memory** weighting left to a later item after a pilot (decision 8): agreed?
5. **Who sees what** (decision 9): project members see their project's acceptance numbers on the Overview; administrators and security leads see the per-agent view. OK?
6. **Actor identity.** The username on each event (as `finding_events` does today), or only a role and a count to keep decisions less personal?
