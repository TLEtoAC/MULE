import { useState } from 'react';
import { ErrorText, button, ghost, input, panel } from '../safety/ui';
import { rupees } from '../safety/api';
import { call } from './api';

const cell = 'py-3 pr-5';

export default function Trace({ run, onHold }) {
  const [account, setAccount] = useState('');
  const [list, setList] = useState(null);
  const [chosen, setChosen] = useState([]);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const base = `/runs/${encodeURIComponent(run)}`;
  async function find(e) {
    e.preventDefault(); setError(''); setList(null); setChosen([]); setResult(null);
    try { setList({ ...await call(`${base}/payments?account=${encodeURIComponent(account.trim())}`), account: account.trim() }); }
    catch (err) { setError(err.message); }
  }
  async function follow() {
    setError('');
    try { setResult(await call(`${base}/trace`, { account: list.account, events: chosen })); }
    catch (err) { setError(err.message); }
  }
  const toggle = id => { setResult(null); setChosen(chosen.includes(id) ? chosen.filter(c => c !== id) : [...chosen, id]); };
  return <div className="space-y-6">
    <form onSubmit={find} className={panel + ' flex flex-wrap gap-3 items-end'}>
      <label className="flex-1 min-w-60">Victim's account<input className={input + ' mt-2'} value={account} onChange={e => setAccount(e.target.value)} /></label>
      <button className={button} disabled={!account.trim()}>Find payments</button>
    </form>
    <ErrorText message={error} />
    {list && <section className={panel}>
      <h3 className="text-lg font-semibold">Which payments were fraud?</h3>
      {list.total > list.payments.length && <p className="text-sm text-gray-400">Showing the latest {list.payments.length} of {list.total}.</p>}
      <div className="max-h-72 overflow-auto my-4">{list.payments.map(p => <label key={p.event} className="flex gap-4 py-2 border-t border-white/10">
        <input type="checkbox" className="accent-[#6FFAFF]" checked={chosen.includes(p.event)} onChange={() => toggle(p.event)} />
        <span className="text-gray-400">{p.time}</span><span className="font-mono">{p.to}</span><span className="ml-auto pr-3">{rupees(p.amount)}</span>
      </label>)}</div>
      <button className={button} disabled={!chosen.length} onClick={follow}>Trace the money</button>
    </section>}
    {result && <>
      <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {[['Reported loss', result.lost], ['Up to, in this bank', result.in_bank], ['Up to, at other banks', result.other_banks], ['Already returned', result.returned]].map(([label, value]) =>
          <div key={label} className={panel}><p className="text-gray-400">{label}</p><p className="text-2xl font-semibold mt-2">{rupees(value)}</p></div>)}
      </div>
      <section className={panel + ' overflow-x-auto'}>
        <h3 className="text-lg font-semibold">Where the money was last seen</h3>
        <table className="w-full text-left text-sm whitespace-nowrap mt-3">
          <thead className="text-gray-400"><tr>{['Account', 'Step', 'Received', 'Could remain', 'First received', 'Alert', 'Next step'].map(h => <th key={h} className={cell}>{h}</th>)}</tr></thead>
          <tbody>{result.accounts.map(a => <tr key={a.account_id} className="border-t border-white/10">
            <td className={cell + ' font-mono'}>{a.account_id}</td><td className={cell}>{a.hop}</td>
            <td className={cell}>{rupees(a.received)}</td><td className={cell + ' font-semibold'}>{rupees(a.remaining)}</td>
            <td className={cell}>{a.first_received}</td><td className={cell + ' capitalize'}>{a.tier || '–'}</td>
            <td className={cell}>{a.action === 'review_hold'
              ? <button className={ghost} onClick={() => onHold({ account: a.account_id, scope: 'amount', amount: a.remaining })}>Propose hold</button>
              : a.action === 'refer_bank' ? 'Refer to its bank through NCRP-CFCFRMS' : 'Money moved on'}</td>
          </tr>)}</tbody>
        </table>
      </section>
      <p className="text-sm text-gray-400">This assumes fraud money leaves an account first. Statements show no balances, so check the live balance before acting.
        A receiver may be an innocent shop or customer.</p>
    </>}
  </div>;
}
