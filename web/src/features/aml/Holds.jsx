import { useCallback, useEffect, useState } from 'react';
import { ErrorText, button, ghost, input, panel } from '../safety/ui';
import { rupees } from '../safety/api';
import { call } from './api';

const what = c => c.scope === 'account' ? 'Whole account' : rupees(c.amount);

function Proposal({ run, draft, onDone, onCancel }) {
  const [form, setForm] = useState({ scope: 'amount', amount: '', reason: '', customerReason: '', ...draft });
  const [error, setError] = useState('');
  const set = key => e => setForm({ ...form, [key]: e.target.value });
  async function send(e) {
    e.preventDefault(); setError('');
    try { onDone(await call('/cases', { ...form, run, amount: Number(form.amount) })); } catch (err) { setError(err.message); }
  }
  return <form onSubmit={send} className={panel + ' grid md:grid-cols-2 gap-4'}>
    <h3 className="md:col-span-2 text-xl font-semibold">Propose a debit hold on <span className="font-mono">{form.account}</span></h3>
    <label>What to hold<select className={input + ' mt-2'} value={form.scope} onChange={set('scope')}>
      <option value="amount">Only the disputed amount</option><option value="account">Whole account</option></select></label>
    {form.scope === 'amount' && <label>Amount (₹)<input type="number" min="0.01" step="0.01" className={input + ' mt-2'} value={form.amount} onChange={set('amount')} /></label>}
    <label className="md:col-span-2">Internal reason{form.scope === 'account' && ' (explain why holding only the amount is not enough)'}
      <textarea className={input + ' mt-2'} maxLength="2000" value={form.reason} onChange={set('reason')} /></label>
    <label className="md:col-span-2">Reason the customer will see (never mention an STR)
      <textarea className={input + ' mt-2'} maxLength="2000" value={form.customerReason} onChange={set('customerReason')} /></label>
    <div className="md:col-span-2 flex gap-3"><button className={button}>Send for approval</button>
      <button type="button" className={ghost} onClick={onCancel}>Cancel</button></div>
    <div className="md:col-span-2"><ErrorText message={error} /></div>
  </form>;
}

function actions(c, senior) {
  const list = [];
  if (c.status === 'proposed' && senior) list.push(['approve', 'Approve'], ['reject', 'Reject']);
  if (c.status === 'approved') list.push(['place', 'Record placed hold (core banking reference)']);
  if (c.notice_since) list.push(['notify', 'Customer told']);
  if (c.status === 'held' && !c.explained_at) list.push(['explain', 'Explanation received']);
  if (c.status === 'held' && senior) list.push(['refer', 'Continue and report to police']);
  if (c.status === 'referred') list.push(['edd', 'Due diligence satisfactory', 'satisfactory'], ['edd', 'Due diligence unsatisfactory', 'unsatisfactory']);
  if (['held', 'referred'].includes(c.status) && senior) {
    if (!c.direction_at) list.push(['release', 'Remove hold']);
    list.push(['direction', 'Authority: continue', 'continue'], ['direction', 'Authority: release', 'release']);
  }
  if (!c.suspicion_at) list.push(['suspicion', 'Suspicion confirmed (starts STR deadline)']);
  else if (!c.str_at) list.push(['str_filed', 'STR filed']);
  return list;
}

function Case({ id, senior, onBack }) {
  const [item, setItem] = useState(null);
  const [note, setNote] = useState('');
  const [error, setError] = useState('');
  useEffect(() => { call('/cases/' + id).then(setItem).catch(e => setError(e.message)); }, [id]);
  async function act(action, outcome) {
    setError('');
    try { setItem(await call(`/cases/${id}/${action}`, { note, outcome })); setNote(''); } catch (err) { setError(err.message); }
  }
  return <div className="space-y-6">
    <button className={ghost} onClick={onBack}>← All holds</button>
    <ErrorText message={error} />
    {item && <>
      <section className={panel}>
        <h3 className="text-2xl font-semibold"><span className="font-mono">{item.account_id}</span> · {what(item)}</h3>
        <p className="mt-2 capitalize text-[#6FFAFF]">{item.status}</p>
        <p className="mt-3 text-gray-300 break-words">{item.reason}</p>
        {item.retain_until && <p className="mt-2 text-sm text-gray-400">Keep these records until {item.retain_until}.</p>}
      </section>
      <section className={panel}>
        <h3 className="text-lg font-semibold mb-3">What to do next</h3>
        <Tasks tasks={item.tasks} />
        <input className={input + ' mt-5'} aria-label="Note or reference" placeholder="Note or reference (needed for every step)" value={note} maxLength="2000" onChange={e => setNote(e.target.value)} />
        <div className="flex flex-wrap gap-3 mt-4">{actions(item, senior).map(([action, label, outcome]) =>
          <button key={label} className={ghost + ' disabled:opacity-40'} disabled={note.trim().length < 3} onClick={() => act(action, outcome)}>{label}</button>)}</div>
      </section>
      {item.notice && <details className={panel}><summary>Customer notice to send</summary><pre className="whitespace-pre-wrap font-[Inter] mt-4 text-gray-300">{item.notice}</pre></details>}
      <section className={panel}>
        <h3 className="text-lg font-semibold mb-2">Audit trail</h3>
        {item.audit.map((a, i) => <p key={i} className="py-1 text-sm break-words"><span className="text-gray-400">{a.at.slice(0, 16).replace('T', ' ')}</span> · {a.staff} · {a.action.replace('_', ' ')} · {a.detail.outcome && a.detail.outcome + ' · '}{a.detail.note || a.detail.reason}</p>)}
      </section>
    </>}
  </div>;
}

const Tasks = ({ tasks }) => tasks.length ? <ul className="space-y-2">{tasks.map(t =>
  <li key={t.task} className={t.overdue ? 'text-red-300' : ''}>{t.overdue && <b>Overdue. </b>}{t.task}{t.due && ` · by ${t.due}`}
    <span className="text-gray-500 text-sm"> · {t.rule}</span></li>)}</ul> : <p className="text-gray-400">Nothing due.</p>;

export default function Holds({ run, role, draft, clearDraft }) {
  const [cases, setCases] = useState(null);
  const [source, setSource] = useState(null);
  const [open, setOpen] = useState(null);
  const [error, setError] = useState('');
  const load = useCallback(() => call('/cases').then(d => setCases(d.cases)).catch(e => setError(e.message)), []);
  useEffect(() => { load(); call('/source').then(setSource).catch(() => {}); }, [load]);
  if (draft) return <Proposal run={run} draft={draft} onCancel={clearDraft} onDone={c => { clearDraft(); setOpen(c.id); }} />;
  if (open) return <Case id={open} senior={role === 'approver'} onBack={() => { setOpen(null); load(); }} />;
  return <div className="space-y-4">
    {source && <p className="text-gray-300">Steps and deadlines follow <a className="text-[#6FFAFF] underline" href={source.url} target="_blank" rel="noreferrer">{source.title}</a>,
      in force from {source.effective} or earlier if the bank adopts it. This screen records holds. It does not place them in core banking.</p>}
    <ErrorText message={error} />
    {cases?.map(c => <article key={c.id} className={panel}>
      <div className="flex flex-wrap items-center gap-4 mb-3">
        <h3 className="text-lg"><span className="font-mono">{c.account_id}</span> · {what(c)}</h3>
        <span className="capitalize text-[#6FFAFF]">{c.status}</span>
        <button className={ghost + ' ml-auto'} onClick={() => setOpen(c.id)}>Open</button>
      </div>
      <Tasks tasks={c.tasks} />
    </article>)}
    {cases && !cases.length && <p>No holds yet. Start one from an alert or a trace.</p>}
  </div>;
}
