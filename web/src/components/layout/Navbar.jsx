const links = [['home', 'Overview'], ['analysis', 'Upload'], ['safety', 'Safety hub'], ['review', 'Review queue'], ['network', 'Network'], ['sar', 'SAR drafts']];

export default function Navbar({ page, ready }) {
  return <nav aria-label="Workspace" className="fixed top-4 left-1/2 -translate-x-1/2 w-[95%] max-w-6xl z-50 glass rounded-3xl border border-white/10 px-4 py-3 flex items-center gap-5 overflow-x-auto">
    <a href="#home" className="font-bold tracking-widest hidden sm:block mr-auto">DETECTRA</a>
    {links.slice(0, ready ? links.length : 3).map(([id, title]) =>
      <a key={id} href={'#' + id} aria-current={page === id ? 'page' : undefined}
        className={'whitespace-nowrap rounded-full px-3 py-2 text-sm ' + (page === id ? 'text-black bg-[#6FFAFF]' : 'text-gray-300 hover:text-white')}>
        {title}
      </a>)}
  </nav>;
}
