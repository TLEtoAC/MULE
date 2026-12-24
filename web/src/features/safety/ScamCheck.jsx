import { useEffect, useState } from 'react';
import { ErrorText, button, ghost, input, panel } from './ui';
import { call, rupees } from './api';
import CheckResult from './CheckResult';

const blank = { situations: [], stage: 'before', text: '', payee: { identifier: '', expectedName: '', payeeName: '', amount: '', firstTime: true } };

// Text the user can send to their bank. It is built here and never uploaded.
const complaint = ({ stage, payee, text }) => `Subject: Urgent - ${stage === 'received' ? 'unknown money received in my account' : 'fraud on my account'}

Dear Sir/Madam,

${{ paid: `I was cheated into making a payment${payee.amount ? ' of ' + rupees(payee.amount) : ''}${payee.identifier ? ' to ' + payee.identifier : ''}.
Please try to hold or recall this money and alert the receiving bank.`,
  shared: 'I shared my banking details with a fraudster.\nPlease block UPI, cards and net banking on my account now and tell me about any recent payments.',
  received: `I received money I do not recognise${payee.amount ? ': ' + rupees(payee.amount) : ''}. I have not used it.
Please check where it came from and reverse it through the bank. I will not send it to anyone myself.` }[stage]}

Date and time: ____________
Transaction / UTR number: ____________
1930 / cybercrime.gov.in complaint number: ____________
${text ? '\nMessage I received:\n"' + text.trim() + '"\n' : ''}
Please send me a complaint number in writing.

Name: ____________
Account (last 4 digits): ____________`;

export default function ScamCheck() {
  const [choices, setChoices] = useState(null);
  const [form, setForm] = useState(blank);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState(false);
  useEffect(() => { call('/scam-check').then(setChoices).catch(() => setError('Could not load this check. If you lost money, call 1930 now.')); }, []);

  const change = part => { setForm({ ...form, ...part }); setResult(null); setCopied(false); };
  const payee = key => e => change({ payee: { ...form.payee, [key]: e.target.type === 'checkbox' ? e.target.checked : e.target.value } });
  const toggle = id => change({ situations: form.situations.includes(id) ? form.situations.filter(s => s !== id) : [...form.situations, id] });

  async function check(e) {
    e.preventDefault();
    setBusy(true); setError(''); setResult(null);
    try { setResult(await call('/scam-check', { json: form })); }
    catch (err) { setError(err.message); }
    setBusy(false);
  }
  async function copy() {
    try { await navigator.clipboard.writeText(complaint(form)); setCopied(true); }
    catch { setError('Copying was blocked. Select the text and copy it yourself.'); }
  }

  if (!choices) return error ? <ErrorText message={error} /> : <p>Loading…</p>;
  return <div className="space-y-6">
    <form onSubmit={check} className="space-y-6">
      <fieldset className={panel}>
        <legend className="sr-only">What has happened so far?</legend>
        <h3 className="text-lg font-semibold mb-3" aria-hidden>1. What has happened so far?</h3>
        <div className="grid sm:grid-cols-2 gap-2">{choices.stages.map(s => <label key={s.id}
          className={'flex items-center gap-3 rounded-xl border px-4 py-3 cursor-pointer ' + (form.stage === s.id ? 'border-[#6FFAFF] bg-[#6FFAFF]/10' : 'border-white/15')}>
          <input type="radio" name="stage" className="accent-[#6FFAFF]" checked={form.stage === s.id} onChange={() => change({ stage: s.id })} />{s.label}</label>)}</div>
      </fieldset>
      <fieldset className={panel}>
        <legend className="sr-only">Is any of this happening?</legend>
        <h3 className="text-lg font-semibold mb-3" aria-hidden>2. Is any of this happening? Tick all that fit.</h3>
        <div className="grid sm:grid-cols-2 gap-2">{choices.situations.map(s => <label key={s.id}
          className={'flex items-start gap-3 rounded-xl border px-4 py-3 cursor-pointer text-sm ' + (form.situations.includes(s.id) ? 'border-amber-400 bg-amber-400/10' : 'border-white/15')}>
          <input type="checkbox" className="mt-1 accent-[#6FFAFF]" checked={form.situations.includes(s.id)} onChange={() => toggle(s.id)} />{s.label}</label>)}</div>
      </fieldset>
      <section className={panel + ' space-y-4'}>
        <h3 className="text-lg font-semibold">3. Add what you have (optional)</h3>
        <label className="block">Message they sent
          <textarea className={input + ' mt-2'} rows="4" maxLength="5000" value={form.text} onChange={e => change({ text: e.target.value })} /></label>
        <div className="grid md:grid-cols-2 gap-4">
          <label>Their UPI ID, mobile or account number<input className={input + ' mt-2'} value={form.payee.identifier} onChange={payee('identifier')} /></label>
          <label>Amount (₹)<input type="number" min="0" className={input + ' mt-2'} value={form.payee.amount} onChange={payee('amount')} /></label>
          <label>Who they say they are<input className={input + ' mt-2'} value={form.payee.expectedName} onChange={payee('expectedName')} /></label>
          <label>Name your payment app shows<input className={input + ' mt-2'} value={form.payee.payeeName} onChange={payee('payeeName')} /></label>
          <label className="flex items-center gap-3"><input type="checkbox" className="accent-[#6FFAFF]" checked={form.payee.firstTime} onChange={payee('firstTime')} />
            I have never paid them before</label>
        </div>
        <p className="text-sm text-gray-400">Nothing you enter here is saved.</p>
      </section>
      <button className={button} disabled={busy}>{busy ? 'Checking…' : 'Check now'}</button>
    </form>
    <ErrorText message={error} />
    {result && <>
      <CheckResult result={result} />
      {form.stage !== 'before' && <section className={panel + ' space-y-3'}>
        <h3 className="text-lg font-semibold">Ready-made message for your bank</h3>
        <p className="text-sm text-gray-400">Call first, then send this. Fill in the blanks. Send it only to your bank's official email or branch.</p>
        <pre className="whitespace-pre-wrap break-words rounded-xl bg-black/60 p-4 text-sm font-sans text-gray-200">{complaint(form)}</pre>
        <button className={ghost} onClick={copy}>{copied ? 'Copied' : 'Copy message'}</button>
      </section>}
      <div className="flex flex-wrap gap-3">
        <a className={ghost} href="#safety/report">Report the scammer</a>
        {form.stage === 'paid' && <a className={ghost} href="#safety/recovery">Track my case</a>}
        {result.muleRisk && <a className={ghost} href="#safety/account">Check my statement</a>}
      </div>
    </>}
  </div>;
}
