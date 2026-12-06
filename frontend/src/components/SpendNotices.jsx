// B-097 (ADR-044): what the person sees about spend: the meter, the estimate to confirm, and the warning while a scan runs.
import { useEffect, useState } from 'react';
import { getUsage } from '../api';

// 70 / 80 / 90 per cent are where warnings fire; the colour deepens with them and the words say it too (never colour alone).
export function level(percent) {
  if (percent >= 90) return { name: 'critical', bar: 'bg-red-500', text: 'text-red-700', note: 'Limit almost reached' };
  if (percent >= 80) return { name: 'high', bar: 'bg-amber-600', text: 'text-amber-800', note: 'Limit approaching' };
  if (percent >= 70) return { name: 'warn', bar: 'bg-amber-400', text: 'text-amber-700', note: 'Limit approaching' };
  return { name: 'ok', bar: 'bg-blue-400', text: 'text-gray-600', note: '' };
}

const usd = n => `$${Number(n).toFixed(2)}`;

function Bar({ label, spent, ceiling, percent }) {
  const { bar, text, note } = level(percent);
  return (
    <div className="min-w-[8rem]">
      <div className={`flex justify-between gap-2 text-[10px] font-semibold ${text}`}>
        <span>{label}</span>
        <span>{usd(spent)} of {usd(ceiling)} · {Math.round(percent)}%</span>
      </div>
      <div role="meter" aria-label={label} aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(percent)}
           className="h-1.5 rounded-full bg-gray-100 overflow-hidden">
        <div className={`h-full ${bar}`} style={{ width: `${Math.min(100, percent)}%` }} />
      </div>
      {note && <p className={`text-[10px] font-bold ${text}`}>{note}</p>}
    </div>
  );
}

/** Spend today against the day ceiling, and the running scan against the scan ceiling, for the selected project. */
export function UsageMeter({ projectId, refreshMs = 20000 }) {
  const [usage, setUsage] = useState(null);
  useEffect(() => {
    if (!projectId) { setUsage(null); return undefined; }
    let live = true;
    const load = () => getUsage(projectId).then(u => { if (live) setUsage(u); }).catch(() => {});
    load();
    const timer = setInterval(load, refreshMs);
    return () => { live = false; clearInterval(timer); };
  }, [projectId, refreshMs]);
  if (!usage) return null;
  return (
    <div aria-label="Spend limits" className="flex gap-3 items-end">
      <Bar label="Today" spent={usage.day.spent_usd} ceiling={usage.day.ceiling_usd} percent={usage.day.percent} />
      {usage.running && <Bar label="Running scan" spent={usage.running.spent_usd} ceiling={usage.running.ceiling_usd} percent={usage.running.percent} />}
    </div>
  );
}

/** The prediction the person must confirm before a scan starts (always shown with the platform key). */
export function EstimateConfirm({ estimate, onConfirm, onCancel }) {
  return (
    <div role="alertdialog" aria-label="Confirm scan cost" className="mt-4 rounded-xl border border-blue-200 bg-blue-50 px-4 py-3 text-xs text-blue-900">
      <p className="font-bold mb-1">This scan is expected to cost about {usd(estimate.usd)}</p>
      <p>
        Up to about {usd(estimate.usd_max)} if it finds many issues, with {estimate.model}. The limit for one scan is {usd(estimate.ceiling_usd)}.
        {estimate.calibration !== 1 && ` Adjusted from ${usd(estimate.raw_usd)} by what this project's recent scans actually cost.`}
        {' '}An estimate, not a quote.
      </p>
      <div className="mt-2 flex gap-3">
        <button onClick={onConfirm} className="font-semibold text-blue-700 hover:underline">Start scan</button>
        <button onClick={onCancel} className="font-semibold text-gray-600 hover:underline">Cancel</button>
      </div>
    </div>
  );
}

/** Shown while a scan runs once its spend reaches 70, 80 and 90 per cent of its limit (the latest one). */
export function BudgetWarning({ warning }) {
  if (!warning) return null;
  const { text } = level(warning.percent);
  return (
    <p role="status" className={`mt-3 text-xs font-semibold ${text}`}>
      Spend has reached {warning.percent}% of this scan's limit ({usd(warning.spent_usd)} of {usd(warning.limit_usd)}).
    </p>
  );
}

const WARNING_TEXT = {
  repaired_output: 'the model\'s reply needed repair',
  truncated_reply: 'a model reply was cut short',
  citation_outside_file: 'a finding cites a line beyond the end of its file',
  slower_than_baseline: 'it took far longer than usual',
  more_tokens_than_baseline: 'it used far more tokens than usual',
  count_far_from_history: 'it produced far more or fewer results than this project usually gets',
  score_rejected: 'a quality score could not be stored',
};

/** B-072: notices from the stages of a scan. Never a failure: the scan carries on and completes. */
export function StageWarnings({ warnings }) {
  if (!warnings?.length) return null;
  return (
    <ul aria-label="Scan notices" className="mt-3 text-xs text-amber-800 list-disc ml-5">
      {warnings.map((w, i) => <li key={i}>{w.in_stage}: {WARNING_TEXT[w.reason] ?? w.reason}</li>)}
    </ul>
  );
}
