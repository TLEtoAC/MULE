import { useEffect, useState } from 'react';
import { ErrorText, ghost, input, panel } from '../safety/ui';
import { rupees } from '../safety/api';
import { call } from './api';

const tone = { high: 'text-red-300', medium: 'text-amber-300', watch: 'text-gray-300' };
const meaning = { high: 'Model and a named pattern agree', medium: 'Model flag, or several patterns', watch: 'One pattern only' };

export default function Alerts({ run, onHold }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [tier, setTier] = useState('high');
  const [query, setQuery] = useState('');
  const [limit, setLimit] = useState(25);
  useEffect(() => { call(`/runs/${encodeURIComponent(run)}/alerts`).then(setData).catch(e => setError(e.message)); }, [run]);
  if (error) return <ErrorText message={error} />;
  if (!data) return <p>Analysing accounts…</p>;
  const rows = data.alerts.filter(a => a.tier === tier && a.account_id.toLowerCase().includes(query.trim().toLowerCase()));
  return <div className="space-y-6">
    <div className="grid sm:grid-cols-3 gap-4">{Object.entries(data.counts).map(([key, count]) =>
      <button key={key} aria-pressed={tier === key} onClick={() => { setTier(key); setLimit(25); }}
        className={panel + ' text-left ' + (tier === key ? 'ring-1 ring-[#6FFAFF]' : '')}>
        <span className={'capitalize font-semibold ' + tone[key]}>{key}</span>
        <span className="block text-3xl font-semibold mt-1">{count.toLocaleString('en-IN')}</span>
        <span className="text-sm text-gray-400">{meaning[key]}</span>
      </button>)}</div>
    <input type="search" className={input} aria-label="Find account" placeholder="Find account ID" value={query} onChange={e => setQuery(e.target.value)} />
    {rows.slice(0, limit).map(a => <article key={a.account_id} className={panel}>
      <div className="flex flex-wrap items-center gap-x-6 gap-y-2">
        <h3 className="font-mono text-lg">{a.account_id}</h3>
        <span className={tone[a.tier]}>Risk {(100 * a.risk_score).toFixed(1)}%</span>
        <span className="text-gray-400 text-sm">In {rupees(a.inflow)} · Out {rupees(a.outflow)} · Last active {a.last_activity.slice(0, 16)}</span>
        {a.hold_review && <button className={ghost + ' ml-auto'} onClick={() => onHold({ account: a.account_id })}>Propose hold</button>}
      </div>
      <ul className="list-disc ml-5 mt-3 text-gray-300">
        {a.model_flag && <li>Behaviour model score is above its cutoff</li>}
        {a.reasons.map(r => <li key={r}>{r}</li>)}
      </ul>
    </article>)}
    {!rows.length && <p>No alerts here.</p>}
    {rows.length > limit && <button className={ghost} onClick={() => setLimit(limit + 25)}>Show 25 more</button>}
    <p className="text-sm text-gray-400">Alerts are leads for review, not findings of guilt.</p>
  </div>;
}
