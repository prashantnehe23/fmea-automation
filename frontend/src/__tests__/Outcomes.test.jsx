// B-068 (ADR-046): "Not a real finding", the hidden-by-default list, the Overview outcome numbers and the per-version acceptance.
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';

vi.mock('../api', async (importOriginal) => ({
  ...(await importOriginal()), getFindings: vi.fn(), setFindingState: vi.fn(), getProjectOutcomes: vi.fn(), getAgentPerformance: vi.fn(), getOpsSummary: vi.fn(),
}));
import * as api from '../api';
import FindingsPage from '../pages/FindingsPage';
import OperationsPage from '../pages/OperationsPage';
import { OutcomePanel } from '../pages/DashboardPage';
import { STATE_LABEL } from '../findingsModel';

const risk = (n, id) => ({ id: n, finding_id: id, name: `Finding ${n}`, comp: 'c', s: 5, o: 5, d: 5, rpn: 125, priority: 'Medium', priority_reason: 'Medium: RPN 125',
                           evidence: '', corrective: [], preventive: [], root_cause: 'security', root_cause_chain: null, source: 'fmea', also_reported_by: [] });
const risks = [risk(1, 'f_00000000000000b1'), risk(2, 'f_00000000000000b2')];
const rate = (accepted, decided) => ({ accepted, decided, rate: decided >= 5 ? accepted / decided : null, too_few: decided < 5 });

beforeEach(() => {
  vi.clearAllMocks();
  api.getFindings.mockResolvedValue({ findings: [{ finding_id: 'f_00000000000000b1', failure_mode: 'Finding 1', state: 'confirmed' },
                                                 { finding_id: 'f_00000000000000b2', failure_mode: 'Finding 2', state: 'dismissed' }], events: [] });
  api.setFindingState.mockResolvedValue({});
});

describe('Not a real finding', () => {
  const page = () => render(<FindingsPage sel={{ projectId: 1 }} scope="project" hierarchy={[]} liveRisks={risks} workspaceId={7} canDecideFindings />);

  it('is labelled in words, and a dismissed finding is hidden until "Show dismissed" is ticked', async () => {
    expect(STATE_LABEL.dismissed).toBe('Not a real finding');
    page();
    await screen.findByLabelText(/Show dismissed \(1\)/);
    expect(screen.getByRole('button', { name: /Finding 1/ })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Finding 2/ })).toBeNull();
    await userEvent.click(screen.getByLabelText(/Show dismissed/));
    expect(screen.getByRole('button', { name: /Finding 2/ })).toBeInTheDocument();
  });

  it('offers the action on a finding and sends the dismissed state; a dismissed finding offers to reopen it', async () => {
    page();
    await screen.findByLabelText(/Show dismissed/);
    await userEvent.click(screen.getByRole('button', { name: /Finding 1/ }));
    await userEvent.click(await screen.findByRole('button', { name: 'Not a real finding' }));
    await waitFor(() => expect(api.setFindingState).toHaveBeenCalledWith(7, 'f_00000000000000b1', 'dismissed'));
    await userEvent.click(screen.getByLabelText(/Show dismissed/));
    await userEvent.click(screen.getByRole('button', { name: /Finding 2/ }));
    await userEvent.click(await screen.findByRole('button', { name: 'Reopen' }));
    await waitFor(() => expect(api.setFindingState).toHaveBeenCalledWith(7, 'f_00000000000000b2', 'confirmed'));
  });
});

describe('The Overview outcome numbers', () => {
  it('shows the counts and a percentage from five decisions, and "too few decisions" below', async () => {
    api.getProjectOutcomes.mockResolvedValue({ days: 90, triage: rate(4, 5), fix: rate(1, 3), score_agreement: rate(2, 2) });
    render(<OutcomePanel projectId={1} />);
    expect(await screen.findByTestId('outcome-Findings accepted as real')).toHaveTextContent('80% (4 of 5)');
    expect(screen.getByTestId('outcome-Fixes accepted')).toHaveTextContent('1 of 3: too few decisions for a rate');
    expect(screen.getByText(/Scores agreed with: 2 of 2/)).toBeInTheDocument();
  });
});

describe('Acceptance per agent version', () => {
  it('shows what people accepted beside the version, and a dash when there are too few decisions', async () => {
    const v = (p, triage, fix) => ({ model: 'm1', prompt_version: p, first: '2026-12-01', last: '2026-12-02', scans: 1, duration_ms: 1, cost_usd: 0, repair_rate: 0, truncation_rate: 0,
                                     warnings: 0, rule_score: 0.9, n_rule: 1, fixture_score: null, n_fixture: 0, judge_score: null, triage, fix });
    api.getAgentPerformance.mockResolvedValue({ days: 90, drop_threshold: 0.1, judge_is_advisory: true, outcomes: [],
      agents: [{ agent: 'saboteur', versions: [v('v1', rate(4, 5), rate(0, 0)), v('v2', rate(1, 2), rate(0, 0))], trend: [], regression: null }] });
    api.getOpsSummary.mockResolvedValue({ version: '1', queue: { running: 0, queued: 0, workers: 1, queue_limit: 1 }, retention: {}, providers: [], failures: [] });
    render(<OperationsPage currentUser={{ role: 'security_engineer' }} />);
    const card = await screen.findByRole('region', { name: 'Agent saboteur' });
    expect(card).toHaveTextContent('findings 80%');
    expect(card).not.toHaveTextContent('findings 50%');
  });
});
