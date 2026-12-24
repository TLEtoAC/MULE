import { useEffect, useState } from 'react';
import { ArrowRight } from 'lucide-react';
import { ErrorText, button, ghost, panel } from './ui';
import { call } from './api';
import CheckResult from './CheckResult';
import { StatementResult } from './StatementCheck';

function Case({ item, onBack, onNext }) {
  const [picked, setPicked] = useState(null);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const load = () => { setError(''); call('/demo-cases/' + item.id).then(setResult).catch(e => setError(e.message)); };
  const choose = i => { setPicked(i); load(); };
  const right = picked === item.answer;

  return <article className="space-y-5">
    <button className={ghost} onClick={onBack}>All cases</button>
    <section className={panel + ' space-y-4'}>
      <p className="text-sm text-[#6FFAFF]">{item.who}</p>
      <h2 className="font-[Rajdhani] text-3xl font-bold">{item.title}</h2>
      <p className="text-gray-300">{item.story}</p>
      <figure className="max-w-xl">
        <figcaption className="text-sm text-gray-400 mb-1">{item.sender}</figcaption>
        <blockquote className="rounded-2xl rounded-tl-none bg-emerald-950/70 border border-emerald-400/20 px-4 py-3 break-words">{item.text}</blockquote>
      </figure>
    </section>
    <section className={panel + ' space-y-3'}>
      <h3 className="text-lg font-semibold">{item.question}</h3>
      <div className="flex flex-col gap-2">{item.options.map((option, i) => <button key={option} disabled={picked !== null} onClick={() => choose(i)}
        className={'text-left border rounded-xl px-4 py-3 ' + (picked !== null && i === item.answer ? 'border-emerald-400 bg-emerald-400/10'
          : picked === i ? 'border-red-400 bg-red-500/10' : 'border-white/20 hover:border-[#6FFAFF]/60')}>{option}</button>)}</div>
      {picked !== null && <p role="status"><b className={right ? 'text-emerald-300' : 'text-red-300'}>{right ? 'Right.' : 'Not this time.'}</b> {item.lesson}</p>}
    </section>
    {picked !== null && <>
      <section className={panel}>
        <h3 className="text-lg font-semibold mb-4">Where the money goes</h3>
        <ol className="flex flex-col md:flex-row md:items-stretch gap-3">{item.trail.map((step, i) => <li key={step} className="flex flex-1 items-center gap-3">
          <span className="flex-1 h-full rounded-xl border border-white/15 bg-black/40 px-4 py-3 text-sm">{step}</span>
          {i < item.trail.length - 1 && <ArrowRight size={18} className="hidden md:block shrink-0 text-[#6FFAFF]" aria-hidden />}</li>)}</ol>
      </section>
      <ErrorText message={error} />
      {error && <button className={ghost} onClick={load}>Try again</button>}
      {!result && !error && <p>Running the checks…</p>}
      {result && <>
        <h3 className="text-2xl font-semibold">What our checks say</h3>
        <CheckResult result={result.check} compact />
        {result.statement && <><h3 className="text-2xl font-semibold">What the bank statement shows</h3><StatementResult result={result.statement} /></>}
      </>}
      <div className="flex flex-wrap gap-3">
        <button className={button} onClick={onNext}>Next case</button>
        <a className={ghost + ' self-center'} href="#safety/check">Check my own situation</a>
      </div>
    </>}
  </article>;
}

export default function DemoCases() {
  const [cases, setCases] = useState(null);
  const [open, setOpen] = useState(null);
  const [error, setError] = useState('');
  useEffect(() => { call('/demo-cases').then(setCases).catch(e => setError(e.message)); }, []);
  const go = index => { setOpen(index); window.scrollTo(0, 0); };

  if (error) return <ErrorText message={error} />;
  if (!cases) return <p>Loading cases…</p>;
  if (open !== null) return <Case key={open} item={cases[open]} onBack={() => go(null)} onNext={() => go((open + 1) % cases.length)} />;
  return <div className="space-y-5">
    <p className="text-gray-300">The people, messages and IDs are invented. The results come from the same checks you use on this site.</p>
    <div className="grid md:grid-cols-2 gap-4">{cases.map((c, i) => <button key={c.id} onClick={() => go(i)}
      className={panel + ' text-left hover:border-[#6FFAFF]/60 transition-colors'}>
      <span className="block text-sm text-[#6FFAFF]">{c.who}</span>
      <span className="mt-1 block font-[Rajdhani] text-2xl font-bold">{c.title}</span>
      <span className="mt-2 block text-gray-400">{c.story}</span>
    </button>)}</div>
  </div>;
}
