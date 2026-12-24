import PayCheck from './PayCheck';
import MessageCheck from './MessageCheck';
import ReportScam from './ReportScam';
import StatementCheck from './StatementCheck';
import Quiz from './Quiz';
import Recovery from './Recovery';
import { Guides, Privacy } from './Guides';

const TABS = [
  ['pay', 'Check before you pay', 'Look up a UPI ID or number and confirm the payee name.', PayCheck],
  ['message', 'Check a message or link', 'Paste an SMS, WhatsApp message or link to spot scams.', MessageCheck],
  ['report', 'Report a scam', 'Warn others and build an evidence pack.', ReportScam],
  ['account', 'Is my account safe?', 'Check your statement for misuse and see your spending.', StatementCheck],
  ['quiz', 'Daily quiz', 'Learn to spot scams in one minute a day.', Quiz],
  ['recovery', 'Recovery tracker', 'Track every step after losing money.', Recovery],
  ['help', 'Emergency help', 'Digital arrest calls, lost phone, frozen account.', Guides],
  ['privacy', 'Privacy', 'What we store and your rights.', Privacy],
];

export default function SafetyHub({ tab }) {
  const current = TABS.find(t => t[0] === tab) || TABS[0];
  const Page = current[3];
  return <div className="mx-auto max-w-6xl px-5 pt-32 pb-24 space-y-7">
    <p className="text-[#6FFAFF] tracking-widest uppercase text-xs">Everyday safety</p>
    <h1 className="text-4xl font-semibold">Stay safe from payment scams</h1>
    <a href="tel:1930" className="block rounded-2xl bg-red-500/15 border border-red-400/40 p-4">
      <b>Lost money to fraud?</b> Call 1930 now, the national cyber fraud helpline.
    </a>
    <nav aria-label="Safety tools" className="flex gap-2 overflow-x-auto pb-1">
      {TABS.map(([id, title]) => <a key={id} href={'#safety/' + id} aria-current={current[0] === id ? 'page' : undefined}
        className={'whitespace-nowrap rounded-full px-4 py-2 text-sm ' + (current[0] === id ? 'bg-[#6FFAFF] text-black' : 'border border-white/20 text-gray-300')}>
        {title}</a>)}
    </nav>
    <div>
      <h2 className="text-2xl font-semibold">{current[1]}</h2>
      <p className="text-gray-400 mt-1">{current[2]}</p>
    </div>
    <Page />
  </div>;
}
