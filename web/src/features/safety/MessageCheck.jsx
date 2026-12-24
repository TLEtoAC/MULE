import { useState } from 'react';
import { ErrorText, Help, Verdict, button, input, panel } from './ui';
import { call } from './api';

const titles = { likely_scam: 'Likely a scam', suspicious: 'Looks suspicious', no_known_signs: 'No common scam signs found',
  low: 'Mostly fine, small concerns', unknown: 'Could not check this link' };

export default function MessageCheck() {
  const [mode, setMode] = useState('message');
  const [text, setText] = useState('');
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function check(e) {
    e.preventDefault();
    setBusy(true); setError(''); setResult(null);
    try {
      setResult(mode === 'message' ? await call('/check-message', { json: { text } })
        : await call('/check-link', { json: { url: text } }));
    } catch (err) { setError(err.message); }
    setBusy(false);
  }
  const level = result && (result.verdict || result.level);

  return <div className="space-y-6">
    <div className="flex gap-3">
      {[['message', 'SMS, WhatsApp or email'], ['link', 'Website link']].map(([id, label]) =>
        <button key={id} onClick={() => { setMode(id); setResult(null); }}
          className={'px-4 py-2 rounded-full ' + (mode === id ? 'bg-[#6FFAFF] text-black' : 'border border-white/20')}>{label}</button>)}
    </div>
    <form onSubmit={check} className={panel + ' space-y-4'}>
      {mode === 'message'
        ? <textarea className={input} rows="6" maxLength="5000" value={text} onChange={e => setText(e.target.value)}
          placeholder="Paste the message you received" required />
        : <input className={input} value={text} onChange={e => setText(e.target.value)} placeholder="https://…" required />}
      <p className="text-sm text-gray-400">Nothing you paste here is saved.</p>
      <button className={button} disabled={busy}>{busy ? 'Checking…' : 'Check'}</button>
    </form>
    <ErrorText message={error} />
    {result && <>
      <Verdict level={level} title={titles[level]}>
        {result.signs?.length > 0 && <ul className="list-disc ml-5">{result.signs.map(s => <li key={s.id}>{s.label}</li>)}</ul>}
        {result.reasons?.length > 0 && <ul className="list-disc ml-5">{result.reasons.map(r => <li key={r}>{r}</li>)}</ul>}
        {result.links?.map(link => <p key={link.url} className="text-sm"><b className="break-all">{link.host || link.url}</b>:
          {' '}{titles[link.level]}{link.reasons.length ? ' — ' + link.reasons.join(' ') : ''}</p>)}
      </Verdict>
      {result.advice && <div className={panel}><p className="font-semibold mb-2">What to do</p>
        <ul className="list-disc ml-5 space-y-1">{result.advice.map(a => <li key={a}>{a}</li>)}</ul></div>}
      {result.notice && <p className="text-sm text-gray-400">{result.notice}</p>}
      <Help help={result.help} />
    </>}
  </div>;
}
