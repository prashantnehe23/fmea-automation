// B-098 phase 3 (ADR-045) and B-067: how each agent performs, and (for administrators) how the install is running.
import { useEffect, useState } from 'react';
import { getAgentPerformance, getOpsSummary, opsBundleUrl } from '../api';

const pct = v => (v == null ? '–' : `${Math.round(v * 100)}%`);
const num = (v, digits = 2) => (v == null ? '–' : Number(v).toFixed(digits));
const AGENT_LABEL = {
  surveyor: 'Surveyor', saboteur: 'Saboteur', controls_assessor: 'Controls assessor', actuary: 'Actuary', validator: 'Validator',
  sre_agent: 'SRE', linker: 'Linker', root_cause: 'Root cause',
};

export function Regression({ regression }) {
  if (!regression) return null;
  return (
    <p role="alert" className="mt-2 text-xs font-semibold text-red-700 bg-red-50 border border-red-200 rounded-lg px-3 py-2">
      Score dropped {num(regression.drop)} ({regression.score} score {num(regression.from)} to {num(regression.to)}) from{' '}
      {regression.from_version.model} · {regression.from_version.prompt_version} to {regression.to_version.model} · {regression.to_version.prompt_version}.
    </p>
  );
}

export function AgentCard({ agent }) {
  return (
    <section aria-label={`Agent ${agent.agent}`} className="bg-white rounded-2xl border border-gray-200 p-4 mb-3">
      <h3 className="text-sm font-bold text-gray-800">{AGENT_LABEL[agent.agent] ?? agent.agent}</h3>
      <Regression regression={agent.regression} />
      <div className="overflow-x-auto mt-2">
        <table className="text-xs w-full">
          <thead>
            <tr className="text-left text-gray-500">
              <th className="pr-3 py-1">Model</th><th className="pr-3">Prompt version</th><th className="pr-3">Scans</th><th className="pr-3">Time (s)</th>
              <th className="pr-3">Cost ($)</th><th className="pr-3">Repairs</th><th className="pr-3">Notices</th><th className="pr-3">Rule score</th>
              <th className="pr-3">Fixture score</th><th className="pr-3" title="Share of findings people accepted as real, and of fixes accepted (from five decisions)">Accepted by people</th><th title="The judge model's opinion: advisory, never a gate">Judge (advisory)</th>
            </tr>
          </thead>
          <tbody>
            {agent.versions.map(v => (
              <tr key={`${v.model}-${v.prompt_version}`} className="border-t border-gray-100">
                <td className="pr-3 py-1">{v.model}</td><td className="pr-3 font-mono">{v.prompt_version}</td><td className="pr-3">{v.scans}</td>
                <td className="pr-3">{v.duration_ms == null ? '–' : num(v.duration_ms / 1000, 1)}</td><td className="pr-3">{num(v.cost_usd, 3)}</td>
                <td className="pr-3">{pct(v.repair_rate)}</td><td className="pr-3">{v.warnings}</td><td className="pr-3">{num(v.rule_score)}</td>
                <td className="pr-3">{num(v.fixture_score)}</td><td className="pr-3">{accepted(v)}</td><td>{num(v.judge_score)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {agent.trend.length > 1 && (
        <p className="text-xs text-gray-500 mt-2">Rule score by day: {agent.trend.map(t => `${t.day} ${num(t.rule_score)}`).join(' · ')}</p>
      )}
    </section>
  );
}

export function AgentPerformance({ data }) {
  if (!data) return <p className="text-sm text-gray-500">Loading…</p>;
  if (!data.agents.length) return <p className="text-sm text-gray-500">No agent has been scored yet. Run a scan, or the fixture evals.</p>;
  return (
    <div>
      {data.agents.map(a => <AgentCard key={a.agent} agent={a} />)}
      <p className="text-xs text-gray-500">The judge model's score is shown for interest only: it never decides a release or a default model. Flags use the rule and fixture scores.</p>
    </div>
  );
}

export function OpsSummary({ data }) {
  if (!data) return <p className="text-sm text-gray-500">Loading…</p>;
  return (
    <div className="space-y-4 text-xs">
      <p className="text-gray-600">Version {data.version} · {data.queue.running} scan(s) running, {data.queue.queued} waiting ({data.queue.workers} workers, queue of {data.queue.queue_limit})
        {data.retention ? ` · last retention run ${data.retention.at.slice(0, 16).replace('T', ' ')}, ${data.retention.sources_deleted} stored source(s) removed` : ' · no retention run yet'}</p>
      <div>
        <h3 className="font-bold text-gray-700 mb-1">Model providers</h3>
        <ul>{data.providers.map(p => <li key={p.id}>{p.display}: {p.configured ? 'ready' : 'not set up'}{p.status ? ` (key ${p.status})` : ''}</li>)}</ul>
      </div>
      <div>
        <h3 className="font-bold text-gray-700 mb-1">Recent failures</h3>
        {data.failures.length === 0 ? <p className="text-gray-500">None.</p> : (
          <ul className="space-y-1">
            {data.failures.map(f => (
              <li key={f.job_id}>Scan {f.job_id}{f.project ? ` · ${f.project}` : ''} · stopped in {f.stage || 'the queue'} · {f.finished_at?.slice(0, 16).replace('T', ' ')} — {f.message}</li>
            ))}
          </ul>
        )}
      </div>
      <a href={opsBundleUrl} download className="inline-block font-semibold text-blue-700 hover:underline">Download the diagnostic bundle</a>
      <span className="text-gray-400"> (no keys, tokens, code or finding text)</span>
    </div>
  );
}

const rate = m => (!m || m.too_few ? null : `${Math.round(m.rate * 100)}%`);
const accepted = v => [rate(v.triage) && `findings ${rate(v.triage)}`, rate(v.fix) && `fixes ${rate(v.fix)}`].filter(Boolean).join(', ') || '–';

export default function OperationsPage({ currentUser }) {
  const [perf, setPerf] = useState(null);
  const [ops, setOps] = useState(null);
  const [error, setError] = useState('');
  const isAdmin = currentUser?.role === 'admin';
  useEffect(() => {
    getAgentPerformance().then(setPerf).catch(e => setError(e.message));
    if (isAdmin) getOpsSummary().then(setOps).catch(e => setError(e.message));
  }, [isAdmin]);
  return (
    <div className="p-6 max-w-5xl">
      <h1 className="text-lg font-bold text-gray-900 mb-1">Operations</h1>
      <p className="text-xs text-gray-500 mb-4">How each agent is performing over time{isAdmin ? ', and how this install is running' : ''}.</p>
      {error && <p role="alert" className="text-xs text-red-700 mb-3">{error}</p>}
      <h2 className="text-sm font-bold text-gray-700 mb-2">Agent performance</h2>
      <AgentPerformance data={perf} />
      {isAdmin && (
        <>
          <h2 className="text-sm font-bold text-gray-700 mt-6 mb-2">Install</h2>
          <OpsSummary data={ops} />
        </>
      )}
    </div>
  );
}
