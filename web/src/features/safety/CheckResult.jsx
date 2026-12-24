import { Help, Verdict, panel } from './ui';

// One clear answer, the reasons for it, then what to do next.
export default function CheckResult({ result, compact }) {
  const already = result.stage !== 'before';
  const steps = <section className={panel + (already ? ' border-red-400/40' : '')}>
    <h3 className="text-lg font-semibold mb-3">{already ? 'Do this now' : 'What to do'}</h3>
    <ol className="list-decimal ml-5 space-y-2 text-gray-200">{result.steps.map(s => <li key={s}>{s}</li>)}</ol>
  </section>;
  return <div className="space-y-4">
    {already && !compact && steps}
    <Verdict level={result.decision} title={result.title}>
      {result.reasons.length > 0 && <ul className="list-disc ml-5 space-y-2">{result.reasons.map(r => <li key={r.source + r.label}>
        <b>{r.label}</b>{r.why && <span className="block text-sm text-gray-300">{r.why}</span>}</li>)}</ul>}
      <p className="text-sm text-gray-400">{result.notice}</p>
    </Verdict>
    {(!already || compact) && steps}
    {result.muleRisk && <section className={panel + ' border-amber-400/50'}>
      <h3 className="text-lg font-semibold mb-3">Your account could be used to move stolen money</h3>
      <ul className="list-disc ml-5 space-y-2 text-gray-200">{result.muleSteps.map(s => <li key={s}>{s}</li>)}</ul>
    </section>}
    {!compact && <Help help={result.help} />}
  </div>;
}
