import { lazy, useEffect, useState } from 'react';
import { inspect, modelName, number, percent } from './investigation/format';
import Pipeline from './investigation/Pipeline';
const Portfolio = lazy(() => import('./investigation/Portfolio'));
const Explorer = lazy(() => import('./investigation/Explorer'));
const Evaluation = lazy(() => import('./investigation/Evaluation'));
const panel = 'border border-white/10 bg-white/[.035] rounded-2xl p-5';
const action = 'inline-block bg-[#6FFAFF] text-black font-semibold px-5 py-3 rounded-full';

function Queue({ accounts, run }) {
  const key = 'review:' + run;
  const [states, setStates] = useState(() => JSON.parse(sessionStorage.getItem(key) || '{}'));
  const [query, search] = useState('');
  const [filter, select] = useState('Flagged');
  const [limit, show] = useState(50);
  const status = (a) => states[a.account_id] || 'New';
  const rows = accounts.filter(
    (a) =>
      a.account_id.toLowerCase().includes(query.trim().toLowerCase()) &&
      (filter === 'All' || (filter === 'Flagged' ? a.bglr_pred : status(a) === filter)),
  );
  function update(id, value) {
    const next = { ...states, [id]: value };
    sessionStorage.setItem(key, JSON.stringify(next));
    setStates(next);
  }
  return (
    <section className={panel}>
      <div className="flex flex-wrap items-center gap-4 mb-6">
        <input
          type="search"
          aria-label="Account ID"
          placeholder="Find account ID"
          value={query}
          onChange={(e) => search(e.target.value)}
          className="rounded-lg bg-black px-4 py-2 border border-white/20"
        />
        <select
          className="bg-black p-2"
          aria-label="Review filter"
          value={filter}
          onChange={(e) => select(e.target.value)}
        >
          {['Flagged', 'All', 'New', 'Investigating', 'Reviewed'].map((v) => (
            <option key={v}>{v}</option>
          ))}
        </select>
        <span className="text-gray-400">{rows.length} accounts · Review status stays in this tab</span>
      </div>
      <div className="overflow-x-auto">
        <table className="text-left w-full text-sm whitespace-nowrap">
          <thead className="text-gray-400">
            <tr>
              {[
                'Account',
                'Risk score',
                'Entries',
                'Partners',
                'Inflow',
                'Outflow',
                'Review status',
                'Report',
              ].map((h) => (
                <th className="py-3 pr-5" key={h}>
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.slice(0, limit).map((a) => (
              <tr key={a.account_id} className="border-t border-white/10">
                <td className="py-4 pr-5 font-mono">
                  <button className="text-teal-200 hover:underline" onClick={() => inspect(a.account_id)}>
                    {a.account_id} →
                  </button>
                </td>
                <td className={a.bglr_pred ? 'text-amber-300 pr-5' : 'pr-5'}>
                  {percent(a.risk_score)} {a.bglr_pred && '· Flag'}
                </td>
                {[a.entries, a.partners, a.inflow, a.outflow].map((v, i) => (
                  <td key={i} className="pr-5">
                    {number(v)}
                  </td>
                ))}
                <td>
                  <select
                    aria-label={'Status for ' + a.account_id}
                    className="bg-black p-2"
                    value={status(a)}
                    onChange={(e) => update(a.account_id, e.target.value)}
                  >
                    <option>New</option>
                    <option>Investigating</option>
                    <option>Reviewed</option>
                  </select>
                </td>
                <td>
                  {a.in_bfs_chain ? (
                    <a
                      className="text-[#6FFAFF]"
                      href="#sar"
                      onClick={() => sessionStorage.setItem('subject', a.account_id)}
                    >
                      Draft SAR →
                    </a>
                  ) : (
                    'No path'
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {!rows.length && <p className="py-6">No accounts match this filter.</p>}
      {rows.length > limit && (
        <button className="mt-4 text-[#6FFAFF]" onClick={() => show(limit + 50)}>
          Show 50 more
        </button>
      )}
    </section>
  );
}

export default function Workspace({ run, page }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  useEffect(() => {
    if (!run) return;
    const controller = new AbortController();
    fetch('http://localhost:5001/workspace/' + encodeURIComponent(run), { signal: controller.signal })
      .then((response) => {
        if (!response.ok) throw Error('Results unavailable. Upload the statement again.');
        return response.json();
      })
      .then(setData)
      .catch((e) => {
        if (!controller.signal.aborted) setError(e.message);
      });
    return () => controller.abort();
  }, [run]);
  const title =
    { review: 'Review queue', flows: 'Money flow', evaluation: 'Model evaluation' }[page] ||
    'Portfolio overview';
  const evaluation = data?.report.evaluation[data.report.selected];
  const metrics = evaluation?.uploaded ?? evaluation?.held_out;
  return (
    <div className="mx-auto max-w-6xl px-5 pt-32 pb-24 space-y-7">
      <p className="text-[#6FFAFF] tracking-widest uppercase text-xs">Transaction intelligence</p>
      <h1 className="text-4xl font-semibold">{title}</h1>
      {!run || error ? (
        <>
          <p className="text-gray-300">
            {error ||
              'Upload a statement to explore payment volume, trace transfers and manage account reviews.'}
          </p>
          <a href="#analysis" className={action}>
            Upload statement →
          </a>
        </>
      ) : !data ? (
        <p>Reading results…</p>
      ) : (
        <>
          <p className="text-gray-400 break-words">
            {data.filename} · {data.start} — {data.end}
          </p>
          <div className="contents">
            {page === 'review' ? (
              <Queue accounts={data.accounts} run={run} />
            ) : page === 'flows' ? (
              <Explorer data={data} run={run} />
            ) : page === 'evaluation' ? (
              <Evaluation data={data} />
            ) : (
              <>
                <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
                  {[
                    ['Accounts', data.accounts.length],
                    ['Payments', data.payments],
                    ['Payment volume', data.volume],
                    ['Flagged for review', data.accounts.filter((a) => a.bglr_pred).length],
                  ].map(([label, value]) => (
                    <div key={label} className={panel}>
                      <p className="text-gray-400">{label}</p>
                      <p className="text-2xl font-semibold mt-3 break-words">{number(value)}</p>
                    </div>
                  ))}
                </div>
                <p className="text-sm text-gray-400">
                  Volume uses statement units and counts matched opposite entries once. Review totals use each
                  owner’s statement entries.
                </p>
                <Pipeline data={data} />
                <section className={panel}>
                  <div className="flex gap-3 justify-between flex-wrap">
                    <h2 className="text-lg">
                      {modelName(data.report.selected)} · Cutoff {percent(data.accounts[0]?.threshold)}
                    </h2>
                    <a className="text-teal-200" href="#evaluation">
                      Full evaluation and routing →
                    </a>
                  </div>
                  {metrics ? (
                    <div className="flex flex-wrap gap-5 mt-4">
                      {['accuracy', 'precision', 'recall', 'f2'].map((k) => (
                        <span key={k} className="capitalize">
                          {k}{' '}
                          <b className="text-teal-200">{metrics[k] == null ? '—' : percent(metrics[k])}</b>
                        </span>
                      ))}
                      <span>{metrics.fp} false alarms</span>
                      <span>{metrics.fn} missed</span>
                    </div>
                  ) : (
                    <p className="text-slate-400 mt-2">No labels supplied. Accuracy cannot be measured.</p>
                  )}
                </section>
                <div className="flex flex-wrap items-center gap-6">
                  <a href="#flows" className={action}>
                    Inspect payments →
                  </a>
                  <a href="#review" className="text-teal-200">
                    Open queue →
                  </a>
                  <a href="#network" className="text-teal-200">
                    Explore example paths in 3D →
                  </a>
                </div>
                <Portfolio data={data} />
              </>
            )}
          </div>
        </>
      )}
    </div>
  );
}
