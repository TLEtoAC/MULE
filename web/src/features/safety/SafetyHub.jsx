import { motion } from 'framer-motion';
import { ArrowLeft, ArrowRight, Phone, ShieldCheck } from 'lucide-react';
import TiltCard from '../../components/ui/TiltCard';
import ScamCheck from './ScamCheck';
import DemoCases from './DemoCases';
import PayCheck from './PayCheck';
import MessageCheck from './MessageCheck';
import ReportScam from './ReportScam';
import StatementCheck from './StatementCheck';
import Quiz from './Quiz';
import Recovery from './Recovery';
import { Guides, Privacy } from './Guides';
import { TOOLS } from './tools';

const MotionHeader = motion.header;
const MotionA = motion.a;
const MotionSection = motion.section;

const PAGES = { check: ScamCheck, cases: DemoCases, pay: PayCheck, message: MessageCheck, report: ReportScam, account: StatementCheck,
  quiz: Quiz, recovery: Recovery, help: Guides, privacy: Privacy };

const Emergency = () => <a href="tel:1930"
  className="flex items-center gap-4 rounded-2xl border border-red-400/40 bg-red-500/10 px-5 py-4 hover:bg-red-500/15 transition">
  <span className="grid place-items-center h-11 w-11 shrink-0 rounded-full bg-red-500/20 text-red-300"><Phone size={20} aria-hidden /></span>
  <span><b className="font-[Rajdhani] text-lg uppercase tracking-wider text-red-200">Lost money to fraud?</b>
    <span className="block text-gray-300 text-sm">Call 1930 now, the national cyber fraud helpline. The first hour matters most.</span></span>
</a>;

function Landing() {
  return <>
    <MotionHeader initial={{ opacity: 0, y: -16 }} animate={{ opacity: 1, y: 0 }} className="text-center space-y-4">
      <p className="inline-flex items-center gap-2 rounded-full border border-[#6FFAFF]/30 bg-[#6FFAFF]/5 px-4 py-1
        text-[#6FFAFF] text-xs tracking-[0.3em] uppercase">
        <ShieldCheck size={14} aria-hidden /> New · Everyday safety
      </p>
      <h1 className="font-[Rajdhani] text-5xl md:text-7xl font-bold uppercase tracking-wider glow-text">Safety hub</h1>
      <p className="mx-auto max-w-2xl text-lg text-gray-400">
        Free tools for everyone to spot payment scams, protect your bank account and get help fast.
      </p>
    </MotionHeader>
    <Emergency />
    <div className="grid md:grid-cols-2 gap-5">
      {TOOLS.slice(0, 2).map(tool => <a key={tool.id} href={'#safety/' + tool.id}
        className="group flex items-start gap-5 rounded-2xl border border-[#6FFAFF]/40 bg-[#6FFAFF]/10 p-6 hover:border-[#6FFAFF] transition-colors">
        <tool.icon size={36} className="shrink-0 text-[#6FFAFF]" aria-hidden />
        <span><h2 className="font-[Rajdhani] text-2xl font-bold uppercase tracking-wide">{tool.title}</h2>
          <span className="mt-1 block text-gray-300">{tool.blurb}</span>
          <span className="mt-3 inline-flex items-center gap-2 text-sm text-[#6FFAFF] font-[Rajdhani] font-semibold uppercase tracking-widest">
            Start <ArrowRight size={16} className="group-hover:translate-x-1 transition-transform" aria-hidden /></span></span>
      </a>)}
    </div>
    <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-5" style={{ perspective: 1200 }}>
      {TOOLS.slice(2).map((tool, i) => <MotionA key={tool.id} href={'#safety/' + tool.id}
        initial={{ opacity: 0, y: 24 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.05 * i }} className="block">
        <TiltCard className="group relative h-full glass rounded-2xl border-[#6FFAFF]/15 p-6 hover:border-[#6FFAFF]/50 transition-colors">
          <span className="grid place-items-center h-12 w-12 rounded-xl bg-[#6FFAFF]/10 text-[#6FFAFF]
            shadow-[0_0_24px_rgba(111,250,255,0.2)] mb-5"><tool.icon size={24} aria-hidden /></span>
          <h2 className="font-[Rajdhani] text-xl font-bold uppercase tracking-wide">{tool.title}</h2>
          <p className="mt-2 text-sm text-gray-400 min-h-10">{tool.blurb}</p>
          <span className="mt-5 inline-flex items-center gap-2 text-sm text-[#6FFAFF] font-[Rajdhani] font-semibold uppercase tracking-widest">
            Open <ArrowRight size={16} className="group-hover:translate-x-1 transition-transform" aria-hidden /></span>
        </TiltCard>
      </MotionA>)}
    </div>
    <p className="text-center text-sm text-gray-500">
      Messages, links and statements you check are never stored. <a href="#safety/privacy" className="text-[#6FFAFF]">How we protect your data</a>
    </p>
  </>;
}

function Tool({ tool }) {
  const Page = PAGES[tool.id];
  return <div className="grid grid-cols-1 lg:grid-cols-[16rem_1fr] gap-8">
    <aside className="lg:sticky lg:top-32 self-start space-y-4 min-w-0">
      <a href="#safety" className="inline-flex items-center gap-2 text-sm text-[#6FFAFF] font-[Rajdhani] font-semibold uppercase tracking-widest">
        <ArrowLeft size={16} aria-hidden /> Safety hub</a>
      <nav aria-label="Safety tools" className="flex lg:flex-col gap-2 overflow-x-auto pb-1">
        {TOOLS.map(t => <a key={t.id} href={'#safety/' + t.id} aria-current={t.id === tool.id ? 'page' : undefined}
          className={'flex items-center gap-3 whitespace-nowrap rounded-xl px-4 py-3 text-sm transition '
            + (t.id === tool.id ? 'bg-[#6FFAFF] text-black font-semibold shadow-[0_0_20px_rgba(111,250,255,0.35)]'
              : 'glass text-gray-300 hover:text-white hover:border-[#6FFAFF]/40')}>
          <t.icon size={18} aria-hidden /> {t.title}</a>)}
      </nav>
    </aside>
    <MotionSection key={tool.id} initial={{ opacity: 0, x: 16 }} animate={{ opacity: 1, x: 0 }} className="safety space-y-6 min-w-0">
      <header className="flex items-start gap-4">
        <span className="grid place-items-center h-14 w-14 shrink-0 rounded-2xl bg-[#6FFAFF]/10 text-[#6FFAFF]
          shadow-[0_0_30px_rgba(111,250,255,0.25)]"><tool.icon size={28} aria-hidden /></span>
        <div>
          <p className="text-[#6FFAFF] tracking-[0.3em] uppercase text-xs">Safety hub</p>
          <h1 className="font-[Rajdhani] text-4xl font-bold uppercase tracking-wide">{tool.title}</h1>
          <p className="text-gray-400 mt-1">{tool.blurb}</p>
        </div>
      </header>
      {tool.id !== 'help' && <Emergency />}
      <Page />
    </MotionSection>
  </div>;
}

export default function SafetyHub({ tab }) {
  const tool = TOOLS.find(t => t.id === tab);
  return <div className="mx-auto max-w-6xl px-5 pt-32 pb-24 space-y-10">
    {tool ? <Tool tool={tool} /> : <Landing />}
  </div>;
}
