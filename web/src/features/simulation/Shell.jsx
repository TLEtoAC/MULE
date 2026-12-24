import { Pause, Play, RotateCcw } from 'lucide-react';
import { motion } from 'framer-motion';
import { rupees } from '../safety/api';
import { ErrorText, button, ghost, panel } from '../safety/ui';
import { time } from './useWorld';

const MotionDiv = motion.div;
const parts = [['stopped', 'Stopped before leaving the victim', 'bg-emerald-400'], ['held', 'Held in mule accounts', 'bg-[#6FFAFF]'],
  ['moving', 'Still moving', 'bg-amber-300'], ['taken', 'Lost', 'bg-red-400']];


function Money({ money }) {
  return <section className={panel}>
    <h2 className="text-lg">Stolen money so far: <b className="tabular-nums">{rupees(Math.round(money.stolen))}</b></h2>
    <div className="mt-4 flex h-3 overflow-hidden rounded-full bg-white/10" aria-hidden>
      {parts.map(([key, , colour]) => <MotionDiv key={key} className={colour}
        animate={{ width: (money.stolen ? 100 * money[key] / money.stolen : 0) + '%' }} transition={{ duration: 0.6 }} />)}
    </div>
    <dl className="mt-4 grid grid-cols-2 lg:grid-cols-4 gap-4">{parts.map(([key, label, colour]) => <div key={key}>
      <dt className="text-sm text-gray-400"><span className={'inline-block h-2 w-2 rounded-full mr-2 ' + colour} aria-hidden />{label}</dt>
      <dd className="text-xl font-semibold tabular-nums">{rupees(Math.round(money[key]))}</dd></div>)}</dl>
  </section>;
}

const speeds = [[1, 'Slow'], [5, 'Normal'], [30, 'Fast']];

export default function Shell({ title, intro, world, children }) {
  const { state, error, speed, setSpeed, step, restart } = world;
  return <div className="mx-auto max-w-6xl px-5 pt-32 pb-24 space-y-6">
    <header>
      <p className="inline-block rounded-full border border-amber-300/50 px-3 py-1 text-sm text-amber-200">Simulation · invented banks, people and money</p>
      <h1 className="text-4xl font-semibold mt-4">{title}</h1>
      <p className="text-gray-300 mt-2 max-w-3xl">{intro}</p>
    </header>
    <ErrorText message={error} />
    {!state ? !error && <p>Opening the banks…</p> : <>
      <section className={panel + ' flex flex-wrap items-center gap-3'}>
        <button className={button + ' inline-flex items-center gap-2'} disabled={state.finished} onClick={() => setSpeed(speed ? 0 : 5)}>
          {speed ? <><Pause size={16} aria-hidden /> Pause</> : <><Play size={16} aria-hidden /> Start payments</>}</button>
        {speeds.map(([n, label]) => <button key={n} aria-pressed={speed === n} disabled={state.finished} onClick={() => setSpeed(n)}
          className={ghost + (speed === n ? ' bg-[#6FFAFF]/20' : '')}>{label}</button>)}
        <time className="font-mono text-lg tabular-nums" dateTime={state.clock}>{time(state.clock)}</time>
        <button className={ghost + ' ml-auto inline-flex items-center gap-2'}
          onClick={() => restart({ sharing: state.sharing, autopilot: state.autopilot })}><RotateCcw size={14} aria-hidden /> New simulation</button>
        <div className="w-full flex flex-wrap gap-x-8 gap-y-2 text-sm text-gray-300">
          <label className="flex items-center gap-2"><input type="checkbox" className="accent-[#6FFAFF]" checked={state.sharing}
            onChange={e => step(0, { sharing: e.target.checked })} /> Banks share warnings about accounts</label>
          <label className="flex items-center gap-2"><input type="checkbox" className="accent-[#6FFAFF]" checked={state.autopilot}
            onChange={e => step(0, { autopilot: e.target.checked })} /> Autopilot officer (demo only: real holds need a person)</label>
        </div>
        {state.finished && <p className="w-full">This simulation reached 14 days. Start a new one to continue.</p>}
      </section>
      <Money money={state.money} />
      {children}
    </>}
  </div>;
}
