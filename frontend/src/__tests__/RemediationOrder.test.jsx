import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';

vi.mock('../api', async (importOriginal) => ({
  ...(await importOriginal()),
  streamRemediate: vi.fn(async function* () {
    yield { stage: 'complete', results: [
      { failure_mode: 'Alone', after_rpn: 0, rpn_delta: 300, code_diff: '', fix_order: 2, fix_reason: 'removes its own 300' },
      { failure_mode: 'Hub', after_rpn: 0, rpn_delta: 120, code_diff: '', fix_order: 1, fix_reason: 'removes 2 chains worth 580 plus its own 120' },
    ] };
  }),
}));
import RemediationPage from '../pages/RemediationPage';

const risks = [
  { id: 'a', name: 'Alone', comp: 'x', rpn: 300, priority: 'High' },
  { id: 'h', name: 'Hub', comp: 'y', rpn: 120, priority: 'Medium' },
];

describe('Remediation results in fix order, B-079', () => {
  it('shows each fix in the order it was applied with what it removes', async () => {
    render(<RemediationPage persona="engineer" sel={{}} scope="project" liveRisks={risks} liveScanId={7} />);
    fireEvent.click(screen.getByRole('button', { name: /Remediate All/ }));
    await waitFor(() => expect(screen.getByText(/Fix 1: removes 2 chains worth 580 plus its own 120/)).toBeInTheDocument());
    expect(screen.getByText(/Fix 2: removes its own 300/)).toBeInTheDocument();
    const rows = screen.getAllByRole('row').slice(1).map(r => r.textContent);
    expect(rows[0]).toMatch(/^Hub/);
    expect(rows[1]).toMatch(/^Alone/);
  });
});
