import { ArrowRight, ShieldCheck } from 'lucide-react';
import { TOOLS } from './tools';

// Overview banner that points everyday users to the Safety hub.
export default function SafetyTeaser() {
  return <section className="relative overflow-hidden rounded-3xl border border-[#6FFAFF]/30 bg-gradient-to-br from-[#6FFAFF]/10 via-black to-[#7c3aed]/10 p-7">
    <div className="pointer-events-none absolute -right-20 -top-20 h-64 w-64 rounded-full bg-[#6FFAFF]/10 blur-3xl" aria-hidden />
    <div className="flex flex-wrap items-center justify-between gap-5">
      <div>
        <p className="inline-flex items-center gap-2 text-[#6FFAFF] text-xs tracking-[0.3em] uppercase">
          <ShieldCheck size={14} aria-hidden /> New · Safety hub</p>
        <h2 className="font-[Rajdhani] text-3xl font-bold uppercase tracking-wide mt-2">Protect yourself from payment scams</h2>
        <p className="text-gray-400 mt-1">Free everyday tools: check a payee, scan a message, report fraud and get help.</p>
      </div>
      <a href="#safety" className="inline-flex items-center gap-2 bg-[#6FFAFF] text-black font-[Rajdhani] font-bold uppercase tracking-widest px-6 py-3 rounded-full shadow-[0_0_24px_rgba(111,250,255,0.35)]">
        Open Safety hub <ArrowRight size={16} aria-hidden /></a>
    </div>
    <div className="mt-6 grid grid-cols-2 md:grid-cols-4 gap-3">
      {TOOLS.slice(0, 4).map(t => <a key={t.id} href={'#safety/' + t.id}
        className="glass rounded-xl px-4 py-3 flex items-center gap-3 text-sm hover:border-[#6FFAFF]/50 transition">
        <t.icon size={18} className="text-[#6FFAFF] shrink-0" aria-hidden /> {t.title}</a>)}
    </div>
  </section>;
}
