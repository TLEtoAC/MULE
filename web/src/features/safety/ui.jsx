export const panel = 'border border-white/10 bg-white/[.035] rounded-2xl p-5';
export const input = 'w-full rounded-lg bg-black px-4 py-3 border border-white/20 focus:border-[#6FFAFF] outline-none';
export const button = 'bg-[#6FFAFF] text-black font-semibold px-5 py-3 rounded-full disabled:opacity-50';
export const ghost = 'border border-white/20 px-4 py-2 rounded-full hover:border-[#6FFAFF]';

const tones = {
  no_reports: 'border-emerald-400/40 bg-emerald-400/10', no_known_signs: 'border-emerald-400/40 bg-emerald-400/10',
  low: 'border-yellow-300/40 bg-yellow-300/10', reported: 'border-yellow-300/40 bg-yellow-300/10',
  suspicious: 'border-amber-400/50 bg-amber-400/10', caution: 'border-red-400/50 bg-red-500/10',
  likely_scam: 'border-red-400/50 bg-red-500/10',
};
export const Verdict = ({ level, title, children }) =>
  <div role="status" className={'rounded-2xl border p-5 ' + (tones[level] || 'border-white/20')}>
    <p className="text-xl font-semibold">{title}</p>
    <div className="mt-2 space-y-2 text-gray-200">{children}</div>
  </div>;

export const Help = ({ help }) => help ? <p className="text-sm text-gray-300">
  Lost money? Call <a className="text-[#6FFAFF] font-semibold" href={'tel:' + help.helpline}>{help.helpline}</a> right
  away and report at <a className="text-[#6FFAFF]" href={help.portal} target="_blank" rel="noreferrer">cybercrime.gov.in</a>.
  Report scam calls and messages on <a className="text-[#6FFAFF]" href={help.chakshu} target="_blank" rel="noreferrer">Chakshu</a>.
</p> : null;

export const ErrorText = ({ message }) => message ? <p role="alert" className="text-red-300">{message}</p> : null;

export const Consent = ({ checked, onChange, children }) =>
  <label className="flex gap-3 items-start text-sm text-gray-300">
    <input type="checkbox" className="mt-1" checked={checked} onChange={e => onChange(e.target.checked)} />
    <span>{children} See the <a href="#safety/privacy" className="text-[#6FFAFF]">privacy notice</a>.</span>
  </label>;
