import { useState } from 'react';
import { Consent, ErrorText, Help, button, ghost, input, panel } from './ui';
import { call, rupees } from './api';

const KEY = 'recovery-token';

export default function Recovery() {
  const [token, setToken] = useState(() => localStorage.getItem(KEY) || '');
  const [lookup, setLookup] = useState('');
  const [item, setItem] = useState(null);
  const [form, setForm] = useState({ incidentDate: '', amount: '', channel: 'UPI', bank: '', complaintNumber: '' });
  const [consent, setConsent] = useState(false);
  const [note, setNote] = useState('');
  const [error, setError] = useState('');
  const set = key => e => setForm({ ...form, [key]: e.target.value });

  async function run(task) {
    setError('');
    try { await task(); } catch (err) { setError(err.message); }
  }
  const open = value => run(async () => {
    setItem(await call('/recovery/' + encodeURIComponent(value)));
    setToken(value); localStorage.setItem(KEY, value);
  });
  const create = e => { e.preventDefault(); run(async () => {
    const data = await call('/recovery', { json: { ...form, consent } });
    setItem(data); setToken(data.token); localStorage.setItem(KEY, data.token);
  }); };
  const mark = step => run(async () => {
    setItem(await call(`/recovery/${encodeURIComponent(token)}/events`, { json: { step, note } }));
    setNote('');
  });
  const erase = () => run(async () => {
    await call('/recovery/' + encodeURIComponent(token), { method: 'DELETE' });
    localStorage.removeItem(KEY); setItem(null); setToken('');
  });

  if (!item) return <div className="space-y-6">
    {token && <button className={ghost} onClick={() => open(token)}>Open my saved case</button>}
    <form onSubmit={create} className={panel + ' grid md:grid-cols-2 gap-4'}>
      <p className="md:col-span-2 text-gray-300">Track every step of getting your money back in one place.</p>
      <label>Date of fraud<input type="date" className={input + ' mt-2'} value={form.incidentDate} onChange={set('incidentDate')} /></label>
      <label>Amount lost (₹)<input type="number" min="0" className={input + ' mt-2'} value={form.amount} onChange={set('amount')} /></label>
      <label>How was it paid?
        <select className={input + ' mt-2'} value={form.channel} onChange={set('channel')}>
          {['UPI', 'Card', 'Net banking', 'Wallet', 'Cash deposit', 'Other'].map(c => <option key={c}>{c}</option>)}
        </select></label>
      <label>Your bank<input className={input + ' mt-2'} value={form.bank} onChange={set('bank')} /></label>
      <label className="md:col-span-2">Complaint number (if you have one)
        <input className={input + ' mt-2'} value={form.complaintNumber} onChange={set('complaintNumber')} /></label>
      <div className="md:col-span-2"><Consent checked={consent} onChange={setConsent}>
        I agree these case details are stored for up to 1 year, linked only to a private code on this device.</Consent></div>
      <div className="md:col-span-2"><button className={button} disabled={!consent}>Start tracking</button></div>
    </form>
    <div className={panel + ' flex gap-3 flex-wrap'}>
      <input className={input + ' flex-1'} placeholder="Have a case code? Paste it here" value={lookup} onChange={e => setLookup(e.target.value)} />
      <button className={ghost} onClick={() => open(lookup.trim())}>Open</button>
    </div>
    <ErrorText message={error} />
  </div>;

  const done = item.steps.filter(s => s.done).length;
  return <div className="space-y-6">
    <div className={panel}>
      <p className="text-gray-400">Fraud on {item.incidentDate || 'unknown date'} · {item.channel} · {rupees(item.amount)}</p>
      <p className="text-2xl font-semibold mt-2">{done} of {item.steps.length} steps done</p>
      {item.complaintNumber && <p className="mt-1">Complaint number: <b>{item.complaintNumber}</b></p>}
      <p className="text-sm text-gray-400 mt-2">Your case code (keep it private): <code className="break-all">{token}</code></p>
    </div>
    <div className={panel + ' space-y-3'}>
      <input className={input} placeholder="Optional note for the next step" value={note} onChange={e => setNote(e.target.value)} maxLength="300" />
      {item.steps.map(s => <div key={s.id} className="flex items-center justify-between gap-3 border-t border-white/10 pt-3">
        <span className={s.done ? 'text-emerald-300' : ''}>{s.done ? '✓ ' : ''}{s.label}</span>
        {!s.done && <button className={ghost} onClick={() => mark(s.id)}>Mark done</button>}
      </div>)}
    </div>
    {item.events.length > 0 && <div className={panel}>
      <h3 className="text-lg font-semibold mb-3">Timeline</h3>
      {item.events.map((e, i) => <p key={i} className="py-1"><span className="text-gray-400">{e.date}</span> · {e.step}{e.note && ` — ${e.note}`}</p>)}
    </div>}
    <Help help={item.help} />
    <button className="text-red-300 text-sm" onClick={erase}>Delete this case permanently</button>
    <ErrorText message={error} />
  </div>;
}
