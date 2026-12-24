import { useState } from 'react';
import { button, ghost } from '../safety/ui';
import { session } from '../auth/session';
import Alerts from './Alerts';
import Trace from './Trace';
import Holds from './Holds';

const tabs = [['alerts', 'Alerts'], ['trace', 'Trace stolen money'], ['holds', 'Holds']];

export default function AmlDesk({ run }) {
  const [tab, setTab] = useState(run ? 'alerts' : 'holds');
  const [draft, setDraft] = useState(null);
  const hold = value => { setDraft(value); setTab('holds'); };
  return <div className="mx-auto max-w-6xl px-5 pt-32 pb-24 space-y-7">
    <h1 className="text-4xl font-semibold">AML desk</h1>
    <div className="flex flex-wrap items-center gap-3">
      {tabs.map(([id, label]) => <button key={id} aria-pressed={tab === id} onClick={() => { setTab(id); setDraft(null); }}
        className={tab === id ? button : ghost}>{label}</button>)}
    </div>
    {tab === 'holds' ? <Holds run={run} role={session()?.role} draft={draft} clearDraft={() => setDraft(null)} />
      : !run ? <p>Upload bank statements first. <a className="text-[#6FFAFF]" href="#analysis">Upload →</a></p>
      : tab === 'alerts' ? <Alerts run={run} onHold={hold} /> : <Trace run={run} onHold={hold} />}
  </div>;
}
