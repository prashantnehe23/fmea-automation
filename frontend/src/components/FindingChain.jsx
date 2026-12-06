// B-098 (ADR-045): "how this finding was produced": what the scans and people did to it, oldest first. Loaded when opened.
import { useState } from 'react';
import { getFindingChain } from '../api';

const WHAT = {
  item_created: e => `Found by the ${e.stage}${e.detail?.locked ? ' (already known to the project)' : ''}`,
  score_set: e => `Scored by the actuary: severity ${e.detail.severity}, occurrence ${e.detail.occurrence}, detection ${e.detail.detection} (RPN ${e.detail.rpn})`,
  score_adjusted: e => `The validator changed the score: RPN ${e.detail.from_rpn} to ${e.detail.rpn} (severity ${e.detail.from_severity} to ${e.detail.severity})`,
  human_adjustment: e => `A person set the score: severity ${e.detail.severity}, occurrence ${e.detail.occurrence}, detection ${e.detail.detection} (RPN ${e.detail.rpn})`,
  item_dropped: e => `Dropped in the ${e.stage}`,
  rejected: e => `Rejected in the ${e.stage}`,
  warning: e => `Notice from the ${e.stage}`,
};

export default function FindingChain({ workspaceId, findingId }) {
  const [chain, setChain] = useState(null);
  const [error, setError] = useState('');
  const open = e => {
    if (e.target.open && chain === null && workspaceId && findingId) {
      getFindingChain(workspaceId, findingId).then(r => setChain(r.chain)).catch(err => setError(err.message));
    }
  };
  return (
    <details onToggle={open} className="mt-4 text-xs text-gray-600">
      <summary className="cursor-pointer font-semibold text-gray-500">How this was produced</summary>
      {error && <p role="alert" className="text-red-700 mt-1">{error}</p>}
      {chain && chain.length === 0 && <p className="mt-1 text-gray-500">No trace was recorded for this finding (it may predate the trace).</p>}
      {chain && chain.length > 0 && (
        <ol className="mt-1 list-decimal list-inside space-y-0.5">
          {chain.map((e, i) => <li key={i}>{(WHAT[e.kind] ?? (() => e.kind))(e)} <span className="text-gray-400">· {String(e.ts).slice(0, 16).replace('T', ' ')}</span></li>)}
        </ol>
      )}
    </details>
  );
}
