import { useEffect, useState } from 'react';
import { Consent, ErrorText, Help, Verdict, button, ghost, input, panel } from './ui';
import { call } from './api';

const titles = {
  no_reports: 'No reports found',
  reported: 'Reported by other users',
  caution: 'Caution: reported several times',
};

function Pause({ seconds, questions, onDone }) {
  const [left, setLeft] = useState(seconds);
  const [answers, setAnswers] = useState({});
  useEffect(() => {
    if (left <= 0) return;
    const id = setTimeout(() => setLeft(left - 1), 1000);
    return () => clearTimeout(id);
  }, [left]);
  const worried = Object.values(answers).some(Boolean);
  return <div className={panel + ' space-y-4'}>
    <h3 className="text-lg font-semibold">Take a moment before you pay</h3>
    <p className="text-gray-300">Scammers rush you. Answer honestly:</p>
    {questions.map((q, i) => <div key={q} className="flex flex-wrap items-center gap-3">
      <span className="flex-1 min-w-60">{q}</span>
      {['No', 'Yes'].map((label, value) => <button key={label} className={ghost + (answers[i] === !!value ? ' border-[#6FFAFF]' : '')}
        onClick={() => setAnswers({ ...answers, [i]: !!value })}>{label}</button>)}
    </div>)}
    {worried ? <Verdict level="likely_scam" title="Stop. This looks like a scam.">
      <p>Do not pay. Genuine banks, employers, police and companies never ask for payments like this.</p>
    </Verdict> : <button className={button} disabled={left > 0 || Object.keys(answers).length < questions.length}
      onClick={onDone}>{left > 0 ? `Please wait ${left}s` : 'I have checked, continue'}</button>}
  </div>;
}

export default function PayCheck() {
  const [form, setForm] = useState({ identifier: '', expectedName: '', payeeName: '', amount: '', firstTime: true });
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [cleared, setCleared] = useState(false);
  const [dispute, setDispute] = useState({ open: false, reason: '', consent: false, done: '' });
  const set = key => e => setForm({ ...form, [key]: e.target.type === 'checkbox' ? e.target.checked : e.target.value });

  async function check(e) {
    e.preventDefault();
    setBusy(true); setError(''); setResult(null); setCleared(false);
    try { setResult(await call('/check-payee', { json: form })); }
    catch (err) { setError(err.message); }
    setBusy(false);
  }
  async function sendDispute() {
    try {
      const data = await call('/disputes', { json: { identifier: form.identifier, reason: dispute.reason, consent: dispute.consent } });
      setDispute({ ...dispute, done: data.message });
    } catch (err) { setError(err.message); }
  }

  return <div className="space-y-6">
    <form onSubmit={check} className={panel + ' grid md:grid-cols-2 gap-4'}>
      <label className="md:col-span-2">UPI ID, mobile number or account number
        <input className={input + ' mt-2'} value={form.identifier} onChange={set('identifier')} placeholder="name@bank or 98765 43210" required />
      </label>
      <label>Who do you think you are paying?
        <input className={input + ' mt-2'} value={form.expectedName} onChange={set('expectedName')} placeholder="e.g. Electricity Board" />
      </label>
      <label>Name your payment app shows
        <input className={input + ' mt-2'} value={form.payeeName} onChange={set('payeeName')} placeholder="e.g. Rahul K" />
      </label>
      <label>Amount (₹)
        <input className={input + ' mt-2'} type="number" min="0" value={form.amount} onChange={set('amount')} />
      </label>
      <label className="flex items-center gap-3 mt-8">
        <input type="checkbox" checked={form.firstTime} onChange={set('firstTime')} /> I have never paid this person before
      </label>
      <div className="md:col-span-2"><button className={button} disabled={busy}>{busy ? 'Checking…' : 'Check before I pay'}</button></div>
    </form>
    <ErrorText message={error} />

    {result && <>
      <Verdict level={result.level} title={titles[result.level]}>
        {result.reports > 0 && <p>Reported {result.reports} time(s){result.lastReported && `, most recently in ${result.lastReported}`}:
          {' '}{Object.entries(result.categories).map(([k, n]) => `${k} (${n})`).join(', ')}.</p>}
        {result.disputed && <p>The owner has disputed these reports. They are being reviewed.</p>}
        <p className="text-sm text-gray-400">{result.notice}</p>
      </Verdict>
      {result.nameCheck && <Verdict level={result.nameCheck.result === 'match' ? 'no_reports' : result.nameCheck.result === 'partial' ? 'reported' : 'caution'}
        title={{ match: 'Name matches', partial: 'Name partly matches', mismatch: 'Name does not match' }[result.nameCheck.result]}>
        <p>{result.nameCheck.message}</p>
      </Verdict>}
      <div className={panel}>
        <p className="font-semibold">Receiving money never needs your UPI PIN.</p>
        <p className="text-gray-300 mt-1">If a request says "enter PIN to receive", it will take money from you. Decline it.</p>
      </div>
      {result.coolingOffSeconds > 0 && !cleared
        ? <Pause seconds={result.coolingOffSeconds} questions={result.questions} onDone={() => setCleared(true)} />
        : <p className="text-gray-300">{cleared ? 'Thanks for checking. ' : ''}If anything feels wrong, stop and verify through an official number.</p>}
      <Help help={result.help} />
      <div className="text-sm">
        {!dispute.open ? <button className="text-[#6FFAFF]" onClick={() => setDispute({ ...dispute, open: true })}>
          Is this your UPI ID or number? Dispute these reports</button>
          : dispute.done ? <p>{dispute.done}</p> : <div className={panel + ' space-y-3'}>
            <textarea className={input} rows="3" placeholder="Why are these reports wrong?" value={dispute.reason}
              onChange={e => setDispute({ ...dispute, reason: e.target.value })} />
            <Consent checked={dispute.consent} onChange={v => setDispute({ ...dispute, consent: v })}>
              I own this ID and agree that a hashed copy of it and my reason are stored for review.</Consent>
            <button className={button} disabled={!dispute.consent} onClick={sendDispute}>Send dispute</button>
          </div>}
      </div>
    </>}
  </div>;
}
