import { useState } from 'react';
import { motion } from 'framer-motion';
import { rupees } from '../safety/api';
import { button, ghost, panel } from '../safety/ui';
import Shell from './Shell';
import { time, useWorld } from './useWorld';

const MotionLi = motion.li;
const MotionArticle = motion.article;
const titles = {
  protect: ['Customer may be getting cheated', 'Call the customer, then stop or allow the payment.'],
  mule: ['Account may be a money mule', 'Hold only this amount, or allow it.'],
  aml: ['Possible money laundering', 'No payment is paused. Decide if this needs a suspicious transaction report (STR).'],
};
const actions = {
  protect: { open: [['stop', 'Stop payment', true], ['allow', 'Allow']] },
  mule: { open: [['hold', 'Hold amount', true], ['allow', 'Allow']], held: [['ask', 'Ask customer to explain', true]] },
  aml: { open: [['str', 'Send for STR', true], ['dismiss', 'Dismiss']] },
};
const outcome = { stopped: 'Payment stopped', allowed: 'Allowed', expired: 'Time ran out, payment went through', released: 'Hold removed',
  referred: 'Reported to police, hold stays', str: 'Sent for STR', dismissed: 'Dismissed' };
const statusTone = { paid: 'text-gray-400', declined: 'text-gray-500', review: 'text-amber-300', held: 'text-[#6FFAFF]', stopped: 'text-emerald-300' };
const statusText = { paid: 'Paid', declined: 'Low balance', review: 'Paused', held: 'Held', stopped: 'Stopped' };

function Case({ item, act }) {
  const [title, help] = titles[item.kind];
  const choices = item.status === 'held' && item.explanation
    ? [['release', 'Remove hold'], ['refer', 'Keep hold, report to police']] : actions[item.kind][item.status] || [];
  const p = item.profile;
  return <MotionArticle layout initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} className={panel}>
    <div className="flex flex-wrap items-baseline gap-x-5 gap-y-1">
      <h3 className="text-xl font-semibold">{title}</h3>
      <span className="text-gray-300">Risk {item.score}/100</span>
      {item.minutes_left !== null && <span className={'ml-auto tabular-nums ' + (item.minutes_left < 20 ? 'text-red-300' : 'text-amber-200')}>
        {item.minutes_left} min left to decide</span>}
      {item.status === 'held' && <span className="ml-auto text-[#6FFAFF]">On hold</span>}
    </div>
    <p className="mt-2"><span className="font-mono">{item.account}</span>
      {item.other && <> {item.direction === 'out' ? 'is sending' : 'received'} <b>{rupees(item.amount)}</b> {item.direction === 'out' ? 'to' : 'from'}{' '}
        <span className="font-mono">{item.other}</span> by {item.channel}</>}</p>
    <p className="text-sm text-gray-400 mt-1"><span className="capitalize">{p.type}</span> · account {p.opened_days.toLocaleString('en-IN')} days old ·
      {' '}declared income {rupees(p.income)} a month · balance {rupees(Math.round(p.balance))} · {p.device_accounts} account{p.device_accounts > 1 && 's'} on this phone</p>
    <ul className="mt-3 space-y-1">{item.reasons.map(r => <li key={r.text} className="flex gap-3">
      <span className="w-10 shrink-0 text-right tabular-nums text-amber-300">+{r.points}</span>{r.text}</li>)}</ul>
    {item.explanation && <p className="mt-3 rounded-xl bg-white/5 px-4 py-3">Customer reply (7 days later in real life): <b>{item.explanation}</b></p>}
    <div className="mt-4 flex flex-wrap items-center gap-3">
      {choices.map(([id, label, main]) => <button key={id} className={main ? button : ghost} onClick={() => act(item.id, id)}>{label}</button>)}
      <span className="text-sm text-gray-400">{item.status === 'held' ? 'RBI’s procedure gives the customer 7 days to explain.' : help}</span>
    </div>
  </MotionArticle>;
}

export default function Bank() {
  const [bank, setBank] = useState(() => sessionStorage.getItem('simulation-bank') || 'neel');
  const [auto, setAuto] = useState(true);
  const world = useWorld('bank:' + bank, auto);
  const { state, act, speed } = world;
  const view = state?.view.stats && state.view;
  const elsewhere = state?.waiting.some(w => w.bank !== bank);
  const pick = id => { sessionStorage.setItem('simulation-bank', id); setBank(id); };
  const s = view?.stats;
  return <Shell title="Bank fraud desk" world={world}
    intro="You are the fraud officer. Payments arrive live, the engine scores each one, and you decide what happens to the risky ones.">
    {view && <>
      <nav className="flex flex-wrap gap-3" aria-label="Choose bank">{state.banks.map(b => {
        const waiting = state.waiting.filter(w => w.bank === b.id).length;
        return <button key={b.id} aria-pressed={bank === b.id} onClick={() => pick(b.id)} className={bank === b.id ? button : ghost}>
          {b.name}{waiting > 0 && ` · ${waiting} waiting`}</button>;
      })}</nav>
      <dl className={panel + ' grid grid-cols-2 md:grid-cols-5 gap-4'}>{[['Payments', s.payments.toLocaleString('en-IN')],
        ['Cases raised', s.cases], ['Customers warned', s.warnings], ['Held now', rupees(Math.round(s.held))],
        ['Genuine customers held', s.genuine_held]].map(([label, value]) => <div key={label}>
        <dt className="text-sm text-gray-400">{label}</dt><dd className="text-2xl font-semibold tabular-nums">{value}</dd></div>)}</dl>
      <div className="grid lg:grid-cols-[1.6fr_1fr] gap-6 items-start">
        <section className="space-y-4 min-w-0">
          <div className="flex flex-wrap items-center justify-between gap-3"><h2 className="text-2xl font-semibold">Needs a decision</h2>
            <label className="flex items-center gap-2 text-sm text-gray-300"><input type="checkbox" className="accent-[#6FFAFF]" checked={auto}
              onChange={e => setAuto(e.target.checked)} /> Pause when a new case arrives</label></div>
          {view.active.map(c => <Case key={c.id} item={c} act={act} />)}
          {!view.active.length && <p className={panel}>{speed ? 'Watching payments. Risky ones will appear here.' : elsewhere ? 'A case is waiting at another bank. Choose it above.' : 'Nothing waiting. Start payments to continue.'}</p>}
          {!!view.closed.length && <section className={panel}>
            <h2 className="text-lg">Finished cases</h2>
            <ul className="mt-3 divide-y divide-white/10">{view.closed.map(c => <li key={c.id} className="py-3 flex flex-wrap gap-x-4 gap-y-1">
              <span className="font-mono text-sm">{c.account}</span><span>{outcome[c.status]}</span>
              <span className={'ml-auto ' + (c.truth === 'fraud' ? 'text-red-300' : 'text-emerald-300')}>
                {c.truth === 'fraud' ? 'It was fraud' : 'It was genuine'}</span>
              {c.note && <span className="w-full text-sm text-gray-400">{c.note}</span>}</li>)}</ul>
          </section>}
        </section>
        <section className={panel + ' min-w-0'} aria-label="Live payments">
          <h2 className="text-lg">Live payments</h2>
          {!view.feed.length && <p className="mt-3 text-gray-400">No payments yet.</p>}
          <ul className="mt-3 space-y-3 text-sm">{view.feed.map(p => <MotionLi key={p.id} initial={{ opacity: 0, x: 20 }} animate={{ opacity: 1, x: 0 }}
            className="border-b border-white/10 pb-3">
            <div className="flex justify-between gap-3"><b className="tabular-nums">{rupees(p.amount)}</b><span className={statusTone[p.status]}>{statusText[p.status]}</span></div>
            <p className="font-mono text-xs text-gray-300 break-words">{p.src} → {p.dst}</p>
            <p className="text-xs text-gray-400">{p.channel} · {time(p.time)}{p.score > 0 && ` · risk ${p.score}`}</p></MotionLi>)}</ul>
        </section>
      </div>
    </>}
  </Shell>;
}
