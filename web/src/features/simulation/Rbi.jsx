import { useState } from 'react';
import { motion } from 'framer-motion';
import { rupees } from '../safety/api';
import { ErrorText, button, panel } from '../safety/ui';
import Shell from './Shell';
import { post, time, useWorld } from './useWorld';

const MotionCircle = motion.circle;
const spots = { neel: [110, 40], kesar: [490, 40], tara: [110, 180], megh: [490, 180], out: [300, 270] };
const percent = n => n === null ? '–' : Math.round(100 * n) + '%';

function Flow({ flows, banks }) {
  const lines = flows.filter(f => f.source !== f.target), top = Math.max(1, ...lines.map(f => f.amount));
  return <section className={panel}>
    <h2 className="text-lg">How reported stolen money moved between banks</h2>
    {!lines.length ? <p className="mt-3 text-gray-400">No victim has called 1930 yet. Start payments to continue.</p> :
      <svg viewBox="0 0 600 300" className="w-full max-w-3xl mx-auto mt-3" role="img" aria-label="Map of stolen money moving between the four banks and out as cash">
        {lines.map(f => {
          const [x1, y1] = spots[f.source], [x2, y2] = spots[f.target], size = Math.hypot(x2 - x1, y2 - y1);
          // Offset each direction so two-way traffic shows as two lines.
          const dx = -(y2 - y1) / size * 7, dy = (x2 - x1) / size * 7, out = f.target === 'out';
          return <g key={f.source + f.target} stroke={out ? '#f87171' : '#6FFAFF'}>
            <line x1={x1 + dx} y1={y1 + dy} x2={x2 + dx} y2={y2 + dy} strokeOpacity=".45" strokeWidth={1 + 5 * f.amount / top} />
            <MotionCircle r="4" fill={out ? '#f87171' : '#6FFAFF'} stroke="none" initial={{ cx: x1 + dx, cy: y1 + dy }}
              animate={{ cx: x2 + dx, cy: y2 + dy }} transition={{ duration: 1.8, repeat: Infinity, ease: 'linear' }} />
            <title>{rupees(f.amount)}</title></g>;
        })}
        {[...banks.map(b => [b.bank, b.name]), ['out', 'Taken out']].map(([id, name]) => <g key={id}>
          <rect x={spots[id][0] - 62} y={spots[id][1] - 21} width="124" height="42" rx="21" fill="#0b1214" stroke={id === 'out' ? '#f87171' : '#6FFAFF'} />
          <text x={spots[id][0]} y={spots[id][1] + 5} textAnchor="middle" fill="white" fontSize="15">{name}</text></g>)}
      </svg>}
  </section>;
}

function Compare({ seed }) {
  const [data, setData] = useState(null), [busy, setBusy] = useState(false), [error, setError] = useState('');
  async function run() {
    setBusy(true); setError('');
    try { setData(await post('/compare', { seed })); } catch (e) { setError(e.message); } finally { setBusy(false); }
  }
  return <section className={panel + ' space-y-4'}>
    <h2 className="text-lg">Does detection help?</h2>
    <p className="text-gray-300">Runs the same planned scams three ways: 5 simulations of 2 days each, with an autopilot making the decisions.</p>
    <button className={button} disabled={busy} onClick={run}>{busy ? 'Running…' : 'Run comparison'}</button>
    <ErrorText message={error} />
    {data && <div className="overflow-x-auto"><table className="w-full text-left tabular-nums">
      <thead className="text-sm text-gray-400"><tr>{['', 'Stolen', 'Stopped early', 'Held', 'Lost', 'Cases that were right', 'Genuine customers held'].map(h =>
        <th key={h} className="py-2 pr-4 font-normal">{h}</th>)}</tr></thead>
      <tbody>{data.rows.map(r => <tr key={r.label} className="border-t border-white/10">
        <th className="py-3 pr-4 font-semibold">{r.label}</th><td className="pr-4">{rupees(Math.round(r.stolen))}</td>
        <td className="pr-4">{percent(r.stopped / r.stolen)}</td><td className="pr-4">{percent(r.held / r.stolen)}</td>
        <td className="pr-4">{percent(r.taken / r.stolen)}</td><td className="pr-4">{percent(r.correct)}</td><td>{r.genuine_held}</td></tr>)}</tbody></table>
      <p className="mt-3 text-sm text-gray-400">These results describe this simulation only. The rules and the fake criminals were designed together, so a real bank would see far more false alarms.</p></div>}
  </section>;
}

export default function Rbi() {
  const world = useWorld('rbi');
  const { state } = world, view = state?.view.reports && state.view;
  return <Shell title="RBI view" world={world}
    intro="A regulator’s picture across all four banks: how each bank is performing and where stolen money crosses between them. Accounts appear as codes, never as customer details.">
    {view && <>
      <section className={panel}>
        <h2 className="text-lg">Bank by bank</h2>
        <div className="overflow-x-auto"><table className="mt-3 w-full text-left tabular-nums whitespace-nowrap">
          <thead className="text-sm text-gray-400"><tr>{['Bank', 'Payments', 'Cases', 'Waiting', 'No decision in time', 'Cases that were right', 'Genuine customers held', 'Held now', 'Stolen from customers'].map(h =>
            <th key={h} className="py-2 pr-5 font-normal">{h}</th>)}</tr></thead>
          <tbody>{view.banks.map(b => <tr key={b.bank} className="border-t border-white/10">
            <th className="py-3 pr-5 font-semibold">{b.name}</th>
            {[b.payments.toLocaleString('en-IN'), b.cases, b.waiting].map((v, i) => <td key={i} className="pr-5">{v}</td>)}
            <td className={'pr-5 ' + (b.expired ? 'text-red-300' : '')}>{b.expired}</td><td className="pr-5">{percent(b.correct)}</td>
            <td className="pr-5">{b.genuine_held}</td><td className="pr-5">{rupees(Math.round(b.held))}</td><td>{rupees(Math.round(b.stolen))}</td></tr>)}</tbody></table></div>
        <p className="mt-3 text-sm text-gray-400">{view.flagged} accounts are on the shared warning list{!state.sharing && ', but sharing is off, so each bank sees only its own'}.</p>
      </section>
      <Flow flows={view.flows} banks={view.banks} />
      <div className="grid lg:grid-cols-2 gap-6 items-start">
        <section className={panel + ' min-w-0'}>
          <h2 className="text-lg">Calls to 1930</h2>
          {!view.reports.length && <p className="mt-3 text-gray-400">No reports yet.</p>}
          <ul className="mt-3 divide-y divide-white/10">{view.reports.map((r, i) => <li key={r.time + r.victim.token + i} className="py-3"><details>
            <summary className="cursor-pointer">{r.victim.bank} customer lost <b>{rupees(r.lost)}</b>, called after {r.delay} min.{' '}
              <span className={r.held ? 'text-[#6FFAFF]' : 'text-red-300'}>{r.held ? rupees(Math.round(r.held)) + ' saved' : 'Nothing left to hold'}</span></summary>
            <p className="mt-2 text-sm text-gray-400">{time(r.time)}</p>
            <ol className="mt-1 space-y-1 text-sm">{r.trail.map((t, n) => <li key={n}><span className="text-gray-400">Step {t.hop}:</span>{' '}
              <span className="font-mono">{t.token}</span> {t.bank && `at ${t.bank} `}got {rupees(Math.round(t.received))}{t.held > 0 && `, ${rupees(Math.round(t.held))} held`}</li>)}</ol>
          </details></li>)}</ul>
        </section>
        <section className={panel + ' min-w-0'}>
          <h2 className="text-lg">Patterns across banks</h2>
          <p className="text-sm text-gray-400 mt-1">Chains and loops of large payments. One bank alone sees only its own part. These are leads, not proof.</p>
          {!view.patterns.length && <p className="mt-3 text-gray-400">Nothing found yet.</p>}
          <ul className="mt-3 divide-y divide-white/10">{view.patterns.map(p => <li key={p.token} className="py-3">
            <p><span className="font-mono">{p.token}</span> · {p.bank} · <span className="text-amber-300">{p.patterns.join(', ')}</span></p>
            <p className="text-sm text-gray-400">{p.reasons[0]}</p></li>)}</ul>
        </section>
      </div>
      <Compare seed={state.seed} />
      <p className="text-sm text-gray-400">This is not an RBI system. In real life RBI sets rules and supervises banks. It does not watch each payment.
        The 1930 helpline is run by I4C under the Home Ministry, and MuleHunter.ai comes from RBI’s Innovation Hub.</p>
    </>}
  </Shell>;
}
