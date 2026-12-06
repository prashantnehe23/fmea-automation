// B-098 phase 3 (ADR-045) and B-067: the operations page, the agent flag, the finding's chain and who sees the menu entry.
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';

vi.mock('../api', async (importOriginal) => ({
  ...(await importOriginal()), getAgentPerformance: vi.fn(), getOpsSummary: vi.fn(), getFindingChain: vi.fn(),
}));
import * as api from '../api';
import OperationsPage from '../pages/OperationsPage';
import FindingChain from '../components/FindingChain';
import Sidebar from '../components/Sidebar';
import { NAV_GROUPS } from '../data';

const version = (prompt, rule, extra = {}) => ({ model: 'm1', prompt_version: prompt, first: '2026-12-01', last: '2026-12-02', scans: 3, duration_ms: 1500, cost_usd: 0.12,
  repair_rate: 0, truncation_rate: 0, warnings: 0, rule_score: rule, n_rule: 3, fixture_score: null, n_fixture: 0, judge_score: 0.9, ...extra });
const perf = {
  days: 90, drop_threshold: 0.1, judge_is_advisory: true, outcomes: null,
  agents: [
    { agent: 'saboteur', versions: [version('v1', 0.9), version('v2', 0.6)], trend: [{ day: '2026-12-01', rule_score: 0.9, n: 3 }, { day: '2026-12-02', rule_score: 0.6, n: 3 }],
      regression: { score: 'rule', from: 0.9, to: 0.6, drop: 0.3, from_version: { model: 'm1', prompt_version: 'v1' }, to_version: { model: 'm1', prompt_version: 'v2' } } },
    { agent: 'actuary', versions: [version('v1', 0.9)], trend: [], regression: null },
  ],
};
const ops = {
  version: '1.2.3', queue: { running: 1, queued: 2, workers: 2, queue_limit: 20 }, retention: { at: '2026-12-06T03:00:00', sources_deleted: 4 },
  providers: [{ id: 'openai', display: 'OpenAI', configured: true, status: 'valid' }, { id: 'mistral', display: 'Mistral AI', configured: false, status: null }],
  failures: [{ job_id: 7, project: 'Shop / api', stage: 'saboteur', finished_at: '2026-12-06T10:00:00', message: 'The scan failed.' }],
};

describe('The agent performance view, B-098 phase 3', () => {
  beforeEach(() => { vi.clearAllMocks(); api.getAgentPerformance.mockResolvedValue(perf); api.getOpsSummary.mockResolvedValue(ops); });

  it('shows each agent per model and prompt version and flags a drop in words', async () => {
    render(<OperationsPage currentUser={{ role: 'security_engineer' }} />);
    const saboteur = await screen.findByRole('region', { name: 'Agent saboteur' });
    expect(saboteur).toHaveTextContent('v1'); expect(saboteur).toHaveTextContent('v2');
    expect(screen.getByRole('alert')).toHaveTextContent('Score dropped 0.30 (rule score 0.90 to 0.60)');
    expect(screen.getByRole('region', { name: 'Agent actuary' }).querySelector('[role=alert]')).toBeNull();      // no flag on the steady agent
    expect(screen.getAllByText(/Judge \(advisory\)/).length).toBeGreaterThan(0);
  });

  it('shows the install section and the bundle link to an administrator only', async () => {
    const { unmount } = render(<OperationsPage currentUser={{ role: 'security_engineer' }} />);
    await screen.findByRole('region', { name: 'Agent saboteur' });
    expect(screen.queryByText('Recent failures')).not.toBeInTheDocument();
    expect(api.getOpsSummary).not.toHaveBeenCalled();
    unmount();
    render(<OperationsPage currentUser={{ role: 'admin' }} />);
    expect(await screen.findByText('Recent failures')).toBeInTheDocument();
    expect(screen.getByText(/Scan 7 · Shop \/ api · stopped in saboteur/)).toBeInTheDocument();
    expect(screen.getByText('OpenAI: ready (key valid)')).toBeInTheDocument();
    expect(screen.getByText('Download the diagnostic bundle')).toHaveAttribute('href', api.opsBundleUrl);
  });
});

describe('The menu entry', () => {
  const props = { persona: 'security_engineer', step: 'scan', sel: {}, hierarchy: [], scanHistory: {}, onPersona() {}, onStep() {}, onSelect() {}, onOpenSettings() {}, onLogout() {} };
  it('has Operations for administrators and security engineers and for nobody else', () => {
    expect(NAV_GROUPS.find(g => g.id === 'ops').roles).toEqual(['admin', 'security_engineer']);
    for (const [role, shown] of [['admin', true], ['security_engineer', true], ['developer', false], ['risk_manager', false], ['viewer', false]]) {
      const { unmount } = render(<Sidebar {...props} user={{ role, display_name: role }} />);
      expect(screen.queryByRole('button', { name: /Operations/ }) !== null).toBe(shown);
      unmount();
    }
  });
});

describe('How a finding was produced, B-098', () => {
  it('loads when opened and lists what the agents and people did, in order', async () => {
    api.getFindingChain.mockResolvedValue({ chain: [
      { kind: 'item_created', stage: 'saboteur', detail: { locked: 0 }, ts: '2026-12-06T10:00:00' },
      { kind: 'score_set', stage: 'actuary', detail: { severity: 8, occurrence: 5, detection: 5, rpn: 200 }, ts: '2026-12-06T10:01:00' },
      { kind: 'score_adjusted', stage: 'validator', detail: { from_rpn: 200, rpn: 225, from_severity: 8, severity: 9 }, ts: '2026-12-06T10:02:00' },
      { kind: 'human_adjustment', stage: 'human', detail: { severity: 4, occurrence: 4, detection: 4, rpn: 64 }, ts: '2026-12-06T11:00:00' },
    ] });
    render(<FindingChain workspaceId={3} findingId="f_0123456789abcdef" />);
    expect(api.getFindingChain).not.toHaveBeenCalled();                         // nothing is fetched until it is opened
    await userEvent.click(screen.getByText('How this was produced'));
    await waitFor(() => expect(api.getFindingChain).toHaveBeenCalledWith(3, 'f_0123456789abcdef'));
    const items = await screen.findAllByRole('listitem');
    expect(items.map(li => li.textContent.split(' · ')[0])).toEqual([
      'Found by the saboteur', 'Scored by the actuary: severity 8, occurrence 5, detection 5 (RPN 200)',
      'The validator changed the score: RPN 200 to 225 (severity 8 to 9)', 'A person set the score: severity 4, occurrence 4, detection 4 (RPN 64)']);
  });
});
