// B-095: where a scan job stands (queued, running at a stage, cancelling, cancelled, failed) and what a person can do about it.
import { STAGE_LABEL } from './PartialNotice';

const WORDS = {
  queued: 'Queued: waiting for a free scan slot.',
  cancelling: 'Cancelling: no further model call will start.',
  cancelled: 'This scan was cancelled.',
  failed: 'This scan did not finish.',
};

export default function ScanJobStrip({ job, onCancel, onResume, busy }) {
  if (!job) return null;
  const running = job.phase === 'running';
  const text = running ? `Running: ${STAGE_LABEL[job.stage] ?? job.stage ?? 'starting'}` : WORDS[job.phase];
  if (!text) return null;
  const active = job.phase === 'queued' || running;
  return (
    <div role="status" aria-label="Scan job" className="mt-3 p-3 rounded-xl border border-slate-200 bg-white flex flex-wrap items-center gap-3 text-sm">
      <span className="font-semibold">{text}</span>
      {job.message && <span className="text-xs text-red-700">{job.message}</span>}
      {active && onCancel && (
        <button onClick={onCancel} disabled={busy} className="px-3 py-1 rounded-lg border border-red-300 text-red-700 text-xs font-semibold hover:bg-red-50 disabled:opacity-40">
          Cancel scan
        </button>
      )}
      {(job.phase === 'cancelled' || job.phase === 'failed') && job.resumable && onResume && (
        <button onClick={onResume} disabled={busy} className="px-3 py-1 rounded-lg bg-blue-600 text-white text-xs font-semibold hover:bg-blue-700 disabled:opacity-40">
          Resume from the finished stages
        </button>
      )}
    </div>
  );
}
