// B-079 (ADR-037): the exploit chains of a scan, one diagram each, with the evidence and confidence of every link.
const W = 150, H = 44, GAP = 70;

export const shorten = (text, n = 22) => (text.length > n ? `${text.slice(0, n - 1)}…` : text);

function Diagram({ chain, name, edgeOf }) {
  const width = chain.findings.length * W + (chain.findings.length - 1) * GAP + 8;
  const label = chain.findings.map(name).join(' leads to ');
  return (
    <svg role="img" aria-label={`Exploit chain: ${label}`} viewBox={`0 0 ${width} ${H + 36}`} className="w-full max-w-3xl" style={{ height: 'auto' }}>
      <defs>
        <marker id={`arrow-${chain.id}`} viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">
          <path d="M0 0 L10 5 L0 10 z" fill="#64748b" />
        </marker>
      </defs>
      {chain.findings.map((id, i) => {
        const x = 4 + i * (W + GAP);
        const cut = id === chain.cut_point;
        const edge = i > 0 ? edgeOf(chain.findings[i - 1], id) : null;
        return (
          <g key={id}>
            <rect x={x} y={18} width={W} height={H} rx={8} fill={cut ? '#fef3c7' : '#f1f5f9'} stroke={cut ? '#d97706' : '#94a3b8'} strokeWidth={cut ? 2 : 1} />
            <text x={x + W / 2} y={18 + H / 2 + 4} textAnchor="middle" fontSize="11" fill="#0f172a">{shorten(name(id))}</text>
            {cut && <text x={x + W / 2} y={11} textAnchor="middle" fontSize="10" fontWeight="bold" fill="#b45309">fix here first</text>}
            {edge && (
              <g>
                <line x1={x - GAP + 2} y1={18 + H / 2} x2={x - 3} y2={18 + H / 2} stroke="#64748b" strokeWidth="1.5" markerEnd={`url(#arrow-${chain.id})`} />
                <text x={x - GAP / 2} y={18 + H / 2 - 5} textAnchor="middle" fontSize="8" fill="#475569">{shorten(edge.term, 14)}</text>
                <text x={x - GAP / 2} y={18 + H / 2 + 12} textAnchor="middle" fontSize="9" fill="#475569">{Math.round(edge.confidence * 100)}%</text>
              </g>
            )}
          </g>
        );
      })}
    </svg>
  );
}

export default function ChainDiagram({ result }) {
  const chains = result?.chains;
  if (!chains) return null;
  const names = Object.fromEntries((result.failures ?? []).map(f => [f.finding_id, f.failure_mode]));
  const name = id => names[id] ?? id;
  const edges = chains.edges ?? [];
  const edgeOf = (a, b) => edges.find(e => e.from === a && e.to === b);
  const notice = { failed: 'Chain analysis did not complete for this scan.', partial: 'Chain analysis is incomplete: some findings could not be linked.' }[chains.status];
  const list = chains.chains ?? [];
  if (list.length === 0 && !notice) return null;
  return (
    <section aria-label="Exploit chains" className="space-y-3">
      <h3 className="text-sm font-bold">Exploit chains</h3>
      {notice && <p role="status" className="text-xs text-amber-800">{notice}</p>}
      {list.map(chain => (
        <div key={chain.id} className="p-3 rounded-xl border border-slate-200 bg-white space-y-2">
          <p className="text-xs font-semibold">
            {chain.findings.length} findings · chain RPN {chain.rpn} (severity {chain.severity} × occurrence {chain.occurrence} × detectability {chain.detectability}) · confidence {Math.round(chain.confidence * 100)}%
          </p>
          <Diagram chain={chain} name={name} edgeOf={edgeOf} />
          <ul className="text-xs space-y-1">
            {chain.findings.slice(1).map((id, i) => {
              const edge = edgeOf(chain.findings[i], id);
              return edge && (
                <li key={edge.id}>
                  <span className="font-semibold">{shorten(name(chain.findings[i]), 40)} → {shorten(name(id), 40)}</span> ({edge.term}, {Math.round(edge.confidence * 100)}%):{' '}
                  {edge.evidence.map(ev => <span key={ev.role} className="block ml-3"><code>{ev.file}:{ev.line}</code> {ev.role}: <code>{ev.quote}</code></span>)}
                </li>
              );
            })}
          </ul>
        </div>
      ))}
    </section>
  );
}
