// B-094: a scan the spend ceiling stopped is a partial result; say so, and say which stages did not run.
export const STAGE_LABEL = {
  paths: 'Exploit-path discovery',
  surveyor: 'System map',
  saboteur: 'Scenario brainstorm',
  controls: 'Controls assessment',
  root_cause: 'Root-cause analysis',
  crypto: 'Cryptography review',
  actuary: 'Risk scoring',
  sre: 'Remediation plans',
  validator: 'Validation',
  llm_judge: 'Quality review',
  linker: 'Exploit chains',
  registry: 'Saving to the project registry',
  eval: 'Evaluation',
};

export const isPartial = (result) => Boolean(result?.budget_reached);

export default function PartialNotice({ result }) {
  if (!isPartial(result)) return null;
  const notRun = result.stages_not_run ?? [];
  return (
    <div role="alert" className="p-3 rounded-xl border border-amber-300 bg-amber-50 text-amber-900 space-y-1">
      <p className="font-bold text-sm">⏹ Stopped at spend ceiling — this scan is partial</p>
      {result.budget_message && <p className="text-xs">{result.budget_message}</p>}
      <p className="text-xs">Findings found so far are shown. Findings that were not scored are marked "Not scored"; nothing was saved to the project registry.</p>
      {notRun.length > 0 && (
        <div className="text-xs">
          <p className="font-semibold">Stages that did not run:</p>
          <ul className="list-disc ml-5">
            {notRun.map(stage => <li key={stage}>{STAGE_LABEL[stage] ?? stage}</li>)}
          </ul>
        </div>
      )}
    </div>
  );
}
