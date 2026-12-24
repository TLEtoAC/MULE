import { useState } from 'react';
import { ErrorText, Help, Verdict, button, ghost, panel } from './ui';
import { API, call, rupees } from './api';

const EXAMPLES = [['forward-money-job', 'A misused account'], ['genuine-bank-sms', 'A normal account']];

export default function StatementCheck() {
  const [example, setExample] = useState('');
  const [file, setFile] = useState(null);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function check(e) {
    e.preventDefault();
    setBusy(true); setError(''); setResult(null); setExample('');
    const body = new FormData();
    body.append('file', file);
    try {
      const response = await fetch(API + '/public/statement-check', { method: 'POST', body });
      const data = await response.json();
      if (!response.ok) throw Error(data.error);
      setResult(data);
    } catch (err) { setError(err.message || 'Could not check this file.'); }
    setBusy(false);
  }
  async function show(id, label) {
    setBusy(true); setError(''); setResult(null);
    try { setResult((await call('/demo-cases/' + id)).statement); setExample(label); }
    catch (err) { setError(err.message); }
    setBusy(false);
  }

  return <div className="space-y-6">
    <form onSubmit={check} className={panel + ' space-y-4'}>
      <p className="text-gray-300">Download your statement from net banking as a CSV with date, amount, credit/debit and
        description columns. We check it in memory and do not save it.</p>
      <input type="file" accept=".csv" onChange={e => setFile(e.target.files[0])} required aria-label="Statement CSV" />
      <div><button className={button} disabled={!file || busy}>{busy ? 'Checking…' : 'Check my account'}</button></div>
      <div className="flex flex-wrap items-center gap-3 border-t border-white/10 pt-4 text-sm text-gray-400">No file ready? See an example:
        {EXAMPLES.map(([id, label]) => <button key={id} type="button" className={ghost} disabled={busy} onClick={() => show(id, label)}>{label}</button>)}
      </div>
    </form>
    <ErrorText message={error} />
    {result && example && <p className="text-sm text-amber-300">Example with invented transactions: {example.toLowerCase()}</p>}
    {result && <StatementResult result={result} />}
  </div>;
}

export function StatementResult({ result }) {
  const peak = Math.max(1, ...result.monthly.flatMap(m => [m.inflow, m.outflow]));
  return <div className="space-y-6">
      {result.warnings.length ? <Verdict level="caution" title="Your account shows signs of misuse">
        {result.warnings.map(w => <p key={w.pattern}><b>{w.pattern}.</b> {w.message}
          <span className="block text-sm text-gray-400">{w.evidence}</span></p>)}
        <p>Letting others move money through your account can get it frozen and lead to legal action, even if you
          didn't know the money was stolen.</p>
      </Verdict> : <Verdict level="no_known_signs" title="No signs of account misuse found">
        <p>We didn't find patterns typical of mule accounts in {result.totals.entries} transactions.</p>
      </Verdict>}

      <div className="grid sm:grid-cols-3 gap-4">
        {[['Money in', result.totals.inflow], ['Money out', result.totals.outflow], ['Net', result.totals.inflow - result.totals.outflow]]
          .map(([label, v]) => <div key={label} className={panel}><p className="text-gray-400">{label}</p>
            <p className="text-2xl font-semibold mt-2">{rupees(v)}</p></div>)}
      </div>

      <section className={panel}>
        <h3 className="text-lg font-semibold mb-4">Month by month</h3>
        <div className="space-y-3">{result.monthly.map(m => <div key={m.month} className="grid grid-cols-[5rem_1fr] gap-3 items-center text-sm">
          <span className="text-gray-400">{m.month}</span>
          <div className="space-y-1">
            <div className="h-3 rounded bg-emerald-400/70" style={{ width: (100 * m.inflow / peak) + '%' }} title={'In ' + rupees(m.inflow)} />
            <div className="h-3 rounded bg-amber-400/70" style={{ width: (100 * m.outflow / peak) + '%' }} title={'Out ' + rupees(m.outflow)} />
          </div>
        </div>)}</div>
        <p className="text-xs text-gray-400 mt-3">Green: money in · Amber: money out</p>
      </section>

      <div className="grid md:grid-cols-2 gap-4">
        <section className={panel}>
          <h3 className="text-lg font-semibold mb-3">Where your money went</h3>
          {result.topPayees.map(p => <p key={p.counterparty} className="flex justify-between gap-3 py-1">
            <span className="truncate">{p.counterparty}</span><span>{rupees(p.amount)}</span></p>)}
        </section>
        <section className={panel}>
          <h3 className="text-lg font-semibold mb-3">Subscriptions and auto-debits</h3>
          {result.recurring.length ? result.recurring.map(r => <p key={r.counterparty} className="flex justify-between gap-3 py-1">
            <span className="truncate">{r.counterparty}</span><span>{rupees(r.amount)}/month · {r.months} months</span></p>)
            : <p className="text-gray-400">No regular payments found.</p>}
          <p className="text-xs text-gray-400 mt-3">Don't recognise one? Cancel the mandate in your UPI app or ask your bank.</p>
        </section>
      </div>
      <p className="text-sm text-gray-400">{result.notice}</p>
      <Help help={result.help} />
  </div>;
}
