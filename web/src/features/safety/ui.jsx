import { motion } from 'framer-motion';
import { AlertTriangle, CheckCircle2, Info, OctagonAlert, Phone } from 'lucide-react';

// Shared styles that follow the site theme: void black, cyan glass panels, Rajdhani display type.
export const panel = 'glass rounded-2xl p-6 border-[#6FFAFF]/15';
export const input = 'w-full rounded-xl bg-black/60 px-4 py-3 border border-[#6FFAFF]/20 text-white placeholder:text-gray-500 '
  + 'focus:border-[#6FFAFF] focus:shadow-[0_0_0_3px_rgba(111,250,255,0.15)] outline-none transition';
export const button = 'bg-[#6FFAFF] text-black font-[Rajdhani] font-bold uppercase tracking-widest px-6 py-3 rounded-full '
  + 'shadow-[0_0_24px_rgba(111,250,255,0.35)] hover:shadow-[0_0_36px_rgba(111,250,255,0.55)] transition disabled:opacity-40 disabled:shadow-none';
export const ghost = 'border border-[#6FFAFF]/30 text-[#6FFAFF] font-[Rajdhani] font-semibold uppercase tracking-wider px-4 py-2 rounded-full '
  + 'hover:bg-[#6FFAFF]/10 transition';

const MotionDiv = motion.div;

const tones = {
  good: ['border-emerald-400/40 bg-emerald-400/[.07]', 'text-emerald-300', CheckCircle2],
  mild: ['border-yellow-300/40 bg-yellow-300/[.07]', 'text-yellow-200', Info],
  warn: ['border-amber-400/50 bg-amber-400/[.08]', 'text-amber-300', AlertTriangle],
  bad: ['border-red-400/50 bg-red-500/[.09]', 'text-red-300', OctagonAlert],
};
const levels = { no_reports: 'good', no_known_signs: 'good', low: 'mild', reported: 'mild',
  suspicious: 'warn', caution: 'bad', likely_scam: 'bad', stop: 'bad', verify: 'warn', no_signs: 'good' };

export const Verdict = ({ level, title, children }) => {
  const [box, text, Icon] = tones[levels[level]] || tones.mild;
  return <MotionDiv role="status" initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}
    className={'rounded-2xl border p-5 backdrop-blur ' + box}>
    <p className={'flex items-center gap-3 font-[Rajdhani] text-2xl font-bold uppercase tracking-wide ' + text}>
      <Icon size={26} aria-hidden /> {title}
    </p>
    <div className="mt-3 space-y-2 text-gray-200">{children}</div>
  </MotionDiv>;
};

export const Help = ({ help }) => help ? <p className="text-sm text-gray-300 leading-relaxed">
  <Phone size={16} className="inline -mt-0.5 mr-2 text-[#6FFAFF]" aria-hidden />
  Lost money? Call <a className="text-[#6FFAFF] font-bold" href={'tel:' + help.helpline}>{help.helpline}</a> right away
  and report at <a className="text-[#6FFAFF] underline-offset-4 hover:underline" href={help.portal} target="_blank" rel="noreferrer">cybercrime.gov.in</a>.
  Report scam calls and messages on <a className="text-[#6FFAFF] underline-offset-4 hover:underline" href={help.chakshu}
    target="_blank" rel="noreferrer">Chakshu</a>.
</p> : null;

export const ErrorText = ({ message }) => message
  ? <p role="alert" className="rounded-xl border border-red-500/60 bg-red-500/10 px-4 py-3 text-red-300">{message}</p> : null;

export const Consent = ({ checked, onChange, children }) =>
  <label className="flex gap-3 items-start text-sm text-gray-300">
    <input type="checkbox" className="mt-1 accent-[#6FFAFF]" checked={checked} onChange={e => onChange(e.target.checked)} />
    <span>{children} See the <a href="#safety/privacy" className="text-[#6FFAFF]">privacy notice</a>.</span>
  </label>;
