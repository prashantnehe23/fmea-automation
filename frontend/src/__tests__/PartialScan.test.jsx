import { render, screen } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';

vi.mock('../api', async (importOriginal) => ({ ...(await importOriginal()), getFindingChanges: vi.fn().mockResolvedValue(null) }));
import { ScanComplete, LastScanCard } from '../pages/ScanPage';
import { ScanBadge } from '../components/NewEntityForms';

const risk = { failure_mode: 'A', rpn: 120, priority: 'High' };
const complete = { risks: [risk], registry_locked: false, new_scenarios: [] };
const partial = {
  ...complete,
  budget_reached: true,
  budget_message: 'The spend limit of $5.00 was reached.',
  stages_not_run: ['actuary', 'sre', 'validator', 'llm_judge', 'linker', 'registry', 'eval'],
};
const NOTICE = /Stopped at spend ceiling/;

describe('A partial (budget-stopped) scan, B-094', () => {
  it('shows a visible "stopped at spend ceiling" notice in the scan view', () => {
    render(<ScanComplete result={partial} />);
    expect(screen.getByRole('alert')).toHaveTextContent(NOTICE);
    expect(screen.getByText(/The spend limit of \$5\.00 was reached/)).toBeInTheDocument();
    expect(screen.getByText(/identified before the scan stopped/)).toBeInTheDocument();
  });

  it('lists the stages that did not run', () => {
    render(<ScanComplete result={partial} />);
    for (const label of ['Risk scoring', 'Remediation plans', 'Validation', 'Quality review', 'Exploit chains', 'Saving to the project registry', 'Evaluation']) {
      expect(screen.getByText(label)).toBeInTheDocument();
    }
    expect(screen.queryByText('System map')).not.toBeInTheDocument();      // that stage ran
  });

  it('marks partial scans differently from complete ones in the scan list and the last-scan card', () => {
    const { rerender } = render(<ScanBadge history={{ result: partial, risk_count: 1, max_rpn: 120 }} />);
    expect(screen.getByLabelText('Partial scan')).toBeInTheDocument();
    rerender(<ScanBadge history={{ result: complete, risk_count: 1, max_rpn: 120 }} />);
    expect(screen.queryByLabelText('Partial scan')).not.toBeInTheDocument();
    rerender(<LastScanCard history={{ result: partial, risk_count: 1, max_rpn: 120 }} />);
    expect(screen.getByText(/Partial: stopped at spend ceiling/)).toBeInTheDocument();
    rerender(<LastScanCard history={{ result: complete, risk_count: 1, max_rpn: 120 }} />);
    expect(screen.queryByText(/Partial: stopped at spend ceiling/)).not.toBeInTheDocument();
  });

  it('shows no notice for a complete scan', () => {
    render(<ScanComplete result={complete} />);
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    expect(screen.queryByText(NOTICE)).not.toBeInTheDocument();
    expect(screen.queryByText(/before the scan stopped/)).not.toBeInTheDocument();
  });
});
