import { render, screen, within } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';

vi.mock('../api', async (importOriginal) => ({ ...(await importOriginal()), getFindingChanges: vi.fn().mockResolvedValue(null) }));
import ChainDiagram from '../components/ChainDiagram';
import { ScanComplete } from '../pages/ScanPage';

const ids = ['f_0000000000000001', 'f_0000000000000002', 'f_0000000000000003'];
const failures = [
  { finding_id: ids[0], failure_mode: 'Mutable action tag' },
  { finding_id: ids[1], failure_mode: 'Release assets overwritten' },
  { finding_id: ids[2], failure_mode: 'Signing step signs dist' },
];
const edge = (id, from, to, term, confidence, effect, pre) => ({
  id, from, to, term, confidence,
  evidence: [{ role: 'effect', file: 'release.yml', line: 8, quote: effect }, { role: 'precondition', file: 'release.yml', line: 10, quote: pre }],
});
const chains = {
  status: 'ok',
  edges: [edge('e1', ids[0], ids[1], 'code-exec-with-token', 0.8, 'uses: someorg/setup-tool@v1', 'gh release upload --clobber'),
          edge('e2', ids[1], ids[2], 'artifact-swapped', 0.7, 'gh release upload --clobber', 'cosign sign-blob dist')],
  chains: [{ id: 'c1', findings: ids, edges: ['e1', 'e2'], severity: 9, occurrence: 3, detectability: 7, rpn: 189, confidence: 0.7, cut_point: ids[1] }],
};
const result = { failures, chains, risks: [], new_scenarios: [] };

describe('The exploit chain diagram, B-079', () => {
  it('draws one diagram per chain with every finding named in order', () => {
    render(<ChainDiagram result={result} />);
    const svg = screen.getByRole('img', { name: /Exploit chain: Mutable action tag leads to Release assets overwritten leads to Signing step signs dist/ });
    expect(within(svg).getAllByText(/Mutable|Release assets|Signing/)).toHaveLength(3);
  });

  it('shows the chain score and marks the cut point', () => {
    render(<ChainDiagram result={result} />);
    expect(screen.getByText(/3 findings · chain RPN 189 \(severity 9 × occurrence 3 × detectability 7\) · confidence 70%/)).toBeInTheDocument();
    expect(screen.getAllByText('fix here first')).toHaveLength(1);
  });

  it('lists every link with its term, confidence and file:line evidence', () => {
    render(<ChainDiagram result={result} />);
    expect(screen.getByText(/code-exec-with-token, 80%/)).toBeInTheDocument();
    expect(screen.getByText(/artifact-swapped, 70%/)).toBeInTheDocument();
    expect(screen.getAllByText('release.yml:8').length).toBeGreaterThan(0);
    expect(screen.getByText('cosign sign-blob dist')).toBeInTheDocument();
  });

  it('shows nothing for a scan without chains, and a notice when the analysis did not finish', () => {
    const { container, rerender } = render(<ChainDiagram result={{ failures, chains: { status: 'none', chains: [], edges: [] } }} />);
    expect(container).toBeEmptyDOMElement();
    rerender(<ChainDiagram result={{ failures }} />);
    expect(container).toBeEmptyDOMElement();
    rerender(<ChainDiagram result={{ failures, chains: { status: 'failed', chains: [], edges: [] } }} />);
    expect(screen.getByRole('status')).toHaveTextContent('Chain analysis did not complete');
  });

  it('is part of the scan result view', () => {
    render(<ScanComplete result={result} />);
    expect(screen.getByRole('region', { name: 'Exploit chains' })).toBeInTheDocument();
  });
});
