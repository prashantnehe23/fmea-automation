// B-097 (ADR-044): the usage meter, the estimate to confirm, the warning while a scan runs, and continuing a stopped scan.
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';

vi.mock('../api', async (importOriginal) => ({
  ...(await importOriginal()),
  getUsage: vi.fn(),
  getFindingChanges: vi.fn().mockResolvedValue(null),
}));
import * as api from '../api';
import { UsageMeter, EstimateConfirm, BudgetWarning, StageWarnings, level } from '../components/SpendNotices';
import { ScanComplete } from '../pages/ScanPage';

const usage = (day, running = null) => ({
  key_owner: 'customer', warn_at: [70, 80, 90],
  day: { spent_usd: day, ceiling_usd: 10, percent: day * 10 },
  running: running && { job_id: 3, stage: 'saboteur', spent_usd: running, ceiling_usd: 5, percent: running * 20 },
});

describe('The usage meter, B-097', () => {
  beforeEach(() => vi.clearAllMocks());

  it('shows today against the day limit and the running scan against the scan limit', async () => {
    api.getUsage.mockResolvedValue(usage(2, 1));
    render(<UsageMeter projectId={4} />);
    await waitFor(() => expect(screen.getByRole('meter', { name: 'Today' })).toHaveAttribute('aria-valuenow', '20'));
    expect(screen.getByRole('meter', { name: 'Running scan' })).toHaveAttribute('aria-valuenow', '20');
    expect(screen.getByText(/\$2\.00 of \$10\.00/)).toBeInTheDocument();
    expect(screen.queryByText(/Limit approaching/)).not.toBeInTheDocument();
    expect(api.getUsage).toHaveBeenCalledWith(4);
  });

  it('says the limit is approaching from 70 per cent, in words as well as colour', async () => {
    api.getUsage.mockResolvedValue(usage(7.5, 4.6));
    render(<UsageMeter projectId={4} />);
    await waitFor(() => expect(screen.getByRole('meter', { name: 'Today' })).toHaveAttribute('aria-valuenow', '75'));
    expect(screen.getByText('Limit approaching')).toBeInTheDocument();          // today: 75%
    expect(screen.getByText('Limit almost reached')).toBeInTheDocument();       // running scan: 92%
  });

  it('deepens with each threshold: 70, 80, 90', () => {
    expect([69, 70, 80, 90].map(p => level(p).name)).toEqual(['ok', 'warn', 'high', 'critical']);
  });

  it('shows nothing without a project', () => {
    render(<UsageMeter projectId={null} />);
    expect(screen.queryByLabelText('Spend limits')).not.toBeInTheDocument();
    expect(api.getUsage).not.toHaveBeenCalled();
  });
});

describe('Confirming the estimate and the warning while a scan runs, B-097', () => {
  const estimate = { usd: 1.25, raw_usd: 1.0, usd_max: 2.0, calibration: 1.25, ceiling_usd: 2.0, model: 'gpt-5.1' };

  it('shows the prediction and starts only on a click on Start scan', async () => {
    const start = vi.fn(); const cancel = vi.fn();
    render(<EstimateConfirm estimate={estimate} onConfirm={start} onCancel={cancel} />);
    expect(screen.getByRole('alertdialog')).toHaveTextContent('about $1.25');
    expect(screen.getByRole('alertdialog')).toHaveTextContent('limit for one scan is $2.00');
    expect(screen.getByRole('alertdialog')).toHaveTextContent('Adjusted from $1.00');
    expect(start).not.toHaveBeenCalled();
    await userEvent.click(screen.getByText('Start scan'));
    expect(start).toHaveBeenCalledTimes(1);
    await userEvent.click(screen.getByText('Cancel'));
    expect(cancel).toHaveBeenCalledTimes(1);
  });

  it('names the percentage of the scan limit reached', () => {
    render(<BudgetWarning warning={{ percent: 80, spent_usd: 4, limit_usd: 5 }} />);
    expect(screen.getByRole('status')).toHaveTextContent('80% of this scan');
    expect(screen.getByRole('status')).toHaveTextContent('$4.00 of $5.00');
  });
});

describe('Continuing a scan the spend limit stopped, B-097', () => {
  const partial = { risks: [{ failure_mode: 'A', rpn: 120, priority: 'High' }], registry_locked: false, new_scenarios: [],
                    budget_reached: true, budget_message: 'The spend limit of $5.00 was reached.', stages_not_run: ['actuary'] };

  it('offers Continue on a partial result and calls the handler', async () => {
    const onContinue = vi.fn();
    render(<ScanComplete result={partial} onContinue={onContinue} />);
    await userEvent.click(screen.getByText('Continue this scan'));
    expect(onContinue).toHaveBeenCalledTimes(1);
  });

  it('offers nothing to continue on a complete scan', () => {
    render(<ScanComplete result={{ ...partial, budget_reached: false }} onContinue={() => {}} />);
    expect(screen.queryByText('Continue this scan')).not.toBeInTheDocument();
  });
});

describe('Stage notices while a scan runs, B-072', () => {
  it('lists each notice in words, and shows nothing without any', () => {
    const { rerender } = render(<StageWarnings warnings={[]} />);
    expect(screen.queryByLabelText('Scan notices')).not.toBeInTheDocument();
    rerender(<StageWarnings warnings={[{ in_stage: 'saboteur', reason: 'repaired_output', n: 2 }, { in_stage: 'surveyor', reason: 'truncated_reply', n: 1 }]} />);
    expect(screen.getByText('saboteur: the model\'s reply needed repair')).toBeInTheDocument();
    expect(screen.getByText('surveyor: a model reply was cut short')).toBeInTheDocument();
  });
});
