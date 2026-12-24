import { Fragment, useEffect, useState } from 'react';
import SafetyTeaser from './safety/SafetyTeaser';
import { staffFetch } from './auth/session';

const number = n => n.toLocaleString(undefined, { maximumFractionDigits: 2 });
const percent = n => (100 * n).toFixed(2) + '%';
const panel = 'border border-white/10 bg-white/[.035] rounded-2xl p-5';
const action = 'inline-block bg-[#6FFAFF] text-black font-semibold px-5 py-3 rounded-full';

function Queue({ accounts, run }) {
  const key = 'review:' + run;
  const [states, setStates] = useState(() => JSON.parse(sessionStorage.getItem(key) || '{}'));
  const [query, search] = useState('');
  const [filter, select] = useState('Flagged');
  const [limit, show] = useState(50);
  const [type, pick] = useState('All types');
  const [open, expand] = useState(null);
  const types = ['All types', ...new Set(accounts.map(a => a.mule_type))];
  const status = a => states[a.account_id] || 'New';
  const rows = accounts.filter(a => a.account_id.toLowerCase().includes(query.trim().toLowerCase())
    && (filter === 'All' || (filter === 'Flagged' ? a.bglr_pred : status(a) === filter))
    && (type === 'All types' || a.mule_type === type));
  function update(id, value) {
    const next = { ...states, [id]: value };
    sessionStorage.setItem(key, JSON.stringify(next));
    setStates(next);
  }
  return <section className={panel}>
    <div className="flex flex-wrap items-center gap-4 mb-6">
      <input type="search" aria-label="Account ID" placeholder="Find account ID" value={query}
        onChange={e => search(e.target.value)} className="rounded-lg bg-black px-4 py-2 border border-white/20" />
      <select className="bg-black p-2" aria-label="Review filter" value={filter} onChange={e => select(e.target.value)}>
        {['Flagged', 'All', 'New', 'Investigating', 'Reviewed'].map(v => <option key={v}>{v}</option>)}
      </select>
      <select className="bg-black p-2" aria-label="Mule type filter" value={type} onChange={e => pick(e.target.value)}>
        {types.map(v => <option key={v}>{v}</option>)}
      </select>
      <span className="text-gray-400">{rows.length} accounts · Review status stays in this tab</span>
    </div>
    <div className="overflow-x-auto">
      <table className="text-left w-full text-sm whitespace-nowrap">
        <thead className="text-gray-400"><tr>{['Account', 'Risk score', 'Mule type', 'Entries', 'Partners', 'Inflow', 'Outflow', 'Review status', 'Report'].map(h =>
          <th className="py-3 pr-5" key={h}>{h}</th>)}</tr></thead>
        <tbody>{rows.slice(0, limit).map(a => <Fragment key={a.account_id}><tr className="border-t border-white/10">
          <td className="py-4 pr-5 font-mono">{a.account_id}</td>
          <td className={a.bglr_pred ? 'text-amber-300 pr-5' : 'pr-5'}>{percent(a.risk_score)} {a.bglr_pred && '· Flag'}</td>
          <td className="pr-5">{a.evidence.length ? <button className="text-left underline decoration-dotted"
            aria-expanded={open === a.account_id} onClick={() => expand(open === a.account_id ? null : a.account_id)}>
            {a.mule_type}{a.typologies.length > 1 && ` +${a.typologies.length - 1}`}</button> : <span className="text-gray-500">{a.mule_type}</span>}</td>
          {[a.entries, a.partners, a.inflow, a.outflow].map((v,i) => <td key={i} className="pr-5">{number(v)}</td>)}
          <td><select aria-label={'Status for ' + a.account_id} className="bg-black p-2" value={status(a)} onChange={e => update(a.account_id, e.target.value)}>
            <option>New</option><option>Investigating</option><option>Reviewed</option>
          </select></td>
          <td>{a.in_bfs_chain ? <a className="text-[#6FFAFF]" href="#sar" onClick={() => sessionStorage.setItem('subject', a.account_id)}>Draft SAR →</a> : 'No path'}</td>
        </tr>
        {open === a.account_id && <tr><td colSpan="9" className="pb-4 whitespace-normal">
          <ul className="list-disc ml-5 text-gray-300">{a.evidence.map(e => <li key={e}>{e}</li>)}</ul>
          <p className="text-xs text-gray-500 mt-1">Patterns are leads for review, not proof of wrongdoing.</p>
        </td></tr>}</Fragment>)}</tbody>
      </table>
    </div>
    {!rows.length && <p className="py-6">No accounts match this filter.</p>}
    {rows.length > limit && <button className="mt-4 text-[#6FFAFF]" onClick={() => show(limit + 50)}>Show 50 more</button>}
  </section>;
}

function MuleTypes({ accounts, typologies }) {
  const counts = Object.entries(typologies || {}).map(([key, t]) =>
    [t, accounts.filter(a => a.typologies.includes(key)).length]).filter(([, n]) => n);
  return <section className={panel}>
    <h2 className="text-lg">Mule types found</h2>
    <p className="mt-1 text-sm text-gray-400">Named laundering patterns from the statements. An account can match several.</p>
    {counts.length ? <div className="grid sm:grid-cols-2 gap-4 mt-4">{counts.map(([t, n]) => <div key={t.label}>
      <p><b className="text-[#6FFAFF]">{number(n)}</b> {t.label}</p>
      <p className="text-sm text-gray-400">{t.description}</p></div>)}</div>
      : <p className="mt-3">No typology rules matched this upload.</p>}
  </section>;
}

export default function Workspace({ run, review }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  useEffect(() => {
    if (!run) return;
    const controller = new AbortController();
    staffFetch('/workspace/' + encodeURIComponent(run), { signal: controller.signal })
      .then(response => {
        if (!response.ok) throw Error('Results unavailable. Upload the statement again.');
        return response.json();
      }).then(setData).catch(e => { if (!controller.signal.aborted) setError(e.message); });
    return () => controller.abort();
  }, [run]);
  const metrics = data?.report.evaluation[data.report.selected]?.held_out;
  return <div className="mx-auto max-w-6xl px-5 pt-32 pb-24 space-y-7">
    <p className="text-[#6FFAFF] tracking-widest uppercase text-xs">Transaction intelligence</p>
    <h1 className="text-4xl font-semibold">{review ? 'Review queue' : 'Portfolio overview'}</h1>
    {(!run || error) ? <>
      <p className="text-gray-300">{error || 'Upload a statement to explore payment volume, trace transfers and manage account reviews.'}</p>
      <a href="#analysis" className={action}>Upload statement →</a>
      {!review && <SafetyTeaser />}
    </> : !data ? <p>Reading results…</p> : <>
      <p className="text-gray-400 break-words">{data.filename} · {data.start} — {data.end}</p>
      {review ? <Queue accounts={data.accounts} run={run} /> : <>
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {[['Accounts', data.accounts.length], ['Payments', data.payments], ['Payment volume', data.volume],
            ['Flagged for review', data.accounts.filter(a => a.bglr_pred).length]].map(([label, value]) =>
            <div key={label} className={panel}><p className="text-gray-400">{label}</p>
              <p className="text-2xl font-semibold mt-3 break-words">{number(value)}</p></div>)}
        </div>
        <p className="text-sm text-gray-400">Volume uses statement units and counts matched opposite entries once. Review totals use each owner’s statement entries.</p>
        <section className={panel}>
          <h2 className="text-lg">Account detection · {data.report.selected}</h2>
          {metrics ? <><p className="mt-2 text-gray-400">Held-out evaluation on {metrics.accounts} accounts</p>
            <div className="flex flex-wrap gap-6 mt-4">
              {['accuracy','precision','recall','f2'].map(k => <span key={k} className="capitalize">{k} <b className="text-[#6FFAFF]">{percent(metrics[k])}</b></span>)}
              <span>{metrics.fp} false alarms</span><span>{metrics.fn} missed</span>
            </div></> : <p>Frozen model scoring. No held-out evaluation for this upload.</p>}
        </section>
        <MuleTypes accounts={data.accounts} typologies={data.typologies} />
        <p>Flags are leads for human review. The network shows selected example paths.</p>
        <a href="#review" className={action}>Open queue →</a>
        <a href="#network" className="ml-5 text-[#6FFAFF]">Trace payments →</a>
        <SafetyTeaser />
      </>}
    </>}
  </div>;
}
