import { ShieldCheck } from 'lucide-react';

const links = [['home', 'Home'], ['bank', 'Bank'], ['rbi', 'RBI'], ['overview', 'Overview'], ['analysis', 'Upload'], ['aml', 'AML desk'], ['review', 'Review queue'], ['network', 'Network'], ['sar', 'SAR drafts']];

export default function Navbar({ page, ready }) {
  const safety = page === 'safety';
  return <nav aria-label="Workspace" className="fixed top-4 left-1/2 -translate-x-1/2 w-[95%] max-w-6xl z-50 glass rounded-3xl border border-white/10 px-4 py-3 flex items-center gap-5 overflow-x-auto">
    <a href="#home" className="font-bold tracking-widest hidden sm:block mr-auto">DETECTRA</a>
    {links.slice(0, ready ? links.length : 6).map(([id, title]) =>
      <a key={id} href={'#' + id} aria-current={page === id ? 'page' : undefined}
        className={'whitespace-nowrap rounded-full px-3 py-2 text-sm ' + (page === id ? 'text-black bg-[#6FFAFF]' : 'text-gray-300 hover:text-white')}>
        {title}
      </a>)}
    <span className="h-6 w-px shrink-0 bg-white/15" aria-hidden />
    <a href="#safety" aria-current={safety ? 'page' : undefined}
      className={'flex items-center gap-2 whitespace-nowrap rounded-full px-4 py-2 text-sm font-semibold border transition '
        + (safety ? 'text-black bg-[#6FFAFF] border-[#6FFAFF]'
          : 'text-[#6FFAFF] border-[#6FFAFF]/40 bg-[#6FFAFF]/5 hover:bg-[#6FFAFF]/15 shadow-[0_0_18px_rgba(111,250,255,0.2)]')}>
      <ShieldCheck size={16} aria-hidden /> Safety hub
      {!safety && <span className="rounded-full bg-[#6FFAFF] text-black text-[10px] font-bold px-2 py-0.5 tracking-wider">NEW</span>}
    </a>
  </nav>;
}
