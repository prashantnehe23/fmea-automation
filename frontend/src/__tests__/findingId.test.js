// B-061 (ADR-041): per-finding records pair by finding id, so two findings with one name keep their own details.
import { describe, it, expect } from 'vitest';
import { normalizeScanResult } from '../api';

const risk = (finding_id, rpn) => ({ finding_id, failure_mode: 'Dup', severity: 5, occurrence: 5, detection: 5, rpn, priority: 'High' });

describe('normalizeScanResult with ids', () => {
  it('keeps each same-name finding with its own controls and carries the id', () => {
    const rows = normalizeScanResult({
      failures: [{ finding_id: 'f_a', failure_mode: 'Dup', evidence: 'a.py:1' }, { finding_id: 'f_b', failure_mode: 'Dup', evidence: 'b.py:2' }],
      risks: [risk('f_a', 100), risk('f_b', 50)],
      controls: [{ finding_id: 'f_a', failure_mode: 'Dup', gaps: ['gap a'] }, { finding_id: 'f_b', failure_mode: 'Dup', gaps: ['gap b'] }],
    }, {});
    expect(rows.map(r => r.finding_id)).toEqual(['f_a', 'f_b']);
    expect(rows.map(r => r.gaps)).toEqual([['gap a'], ['gap b']]);
    expect(rows.map(r => r.evidence)).toEqual(['a.py:1', 'b.py:2']);
  });

  it('still pairs by name for a result that has no ids', () => {
    const rows = normalizeScanResult({
      failures: [{ failure_mode: 'One', evidence: 'x.py:1' }],
      risks: [{ failure_mode: 'One', severity: 5, occurrence: 5, detection: 5, rpn: 125, priority: 'High' }],
      controls: [{ failure_mode: 'One', gaps: ['g'] }],
    }, {});
    expect(rows[0].gaps).toEqual(['g']);
  });
});
