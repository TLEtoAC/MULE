import React, { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Shield, Menu, X } from 'lucide-react';

const NAV_ITEMS = [
  ['Home', ''],
  ['RBI Brain', 'rbi'],
  ['Banks', 'banks'],
  ['Network', 'network'],
  ['Enforcement', 'enforcement'],
  ['About', 'about'],
];

export default function Navbar() {
  const [currentPage, setCurrentPage] = useState('');
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    const sync = () => setCurrentPage(window.location.hash.slice(1));
    window.addEventListener('hashchange', sync);
    sync();
    return () => window.removeEventListener('hashchange', sync);
  }, []);

  const navigate = (hash) => {
    window.location.hash = hash ? `#${hash}` : '';
    setMobileOpen(false);
  };

  return (
    <nav className="fixed top-6 left-1/2 -translate-x-1/2 w-[90%] max-w-6xl z-50">
      <div className="glass px-5 py-3 rounded-full border border-white/10 flex items-center justify-between shadow-[0_4px_30px_rgba(0,0,0,0.5)]">

        {/* Logo */}
        <div className="flex items-center gap-3 cursor-pointer" onClick={() => navigate('')}>
          <img src="/assets/detectra-logo.png" alt="Detectra Logo" className="h-8 w-auto object-contain" />
          <span className="text-lg font-[Rajdhani] font-bold tracking-[0.15em] text-white">DETECTRA</span>
        </div>

        {/* Desktop Links */}
        <div className="hidden md:flex items-center gap-1 bg-black/20 px-4 py-1.5 rounded-full border border-white/5">
          {NAV_ITEMS.map(([label, hash]) => {
            const active = currentPage === hash;
            return (
              <button
                key={label}
                onClick={() => navigate(hash)}
                className={`relative px-3 py-1.5 text-xs font-[Inter] uppercase tracking-[0.15em] transition-all duration-200 rounded-full bg-transparent border-none cursor-pointer ${
                  active ? 'text-[#6FFAFF]' : 'text-gray-400 hover:text-white'
                }`}
              >
                {active && (
                  <motion.span
                    layoutId="nav-pill"
                    className="absolute inset-0 rounded-full bg-[#6FFAFF]/10 border border-[#6FFAFF]/30"
                    transition={{ type: 'spring', stiffness: 400, damping: 30 }}
                  />
                )}
                <span className="relative z-10">{label}</span>
              </button>
            );
          })}
        </div>

        {/* Action Buttons */}
        <div className="hidden md:flex gap-3">
          <button
            onClick={() => navigate('analysis')}
            className="px-5 py-2 bg-[#6FFAFF]/10 border border-[#6FFAFF]/30 rounded-full text-[#6FFAFF] text-[10px] font-bold uppercase tracking-widest hover:bg-[#6FFAFF] hover:text-black transition-all cursor-pointer"
          >
            Upload & Analyze
          </button>
          <button
            onClick={() => navigate('sar')}
            className="px-5 py-2 bg-[#6FFAFF]/10 border border-[#6FFAFF]/30 rounded-full text-[#6FFAFF] text-[10px] font-bold uppercase tracking-widest hover:bg-[#6FFAFF] hover:text-black transition-all cursor-pointer"
          >
            SAR Intel
          </button>
        </div>

        {/* Mobile Menu Toggle */}
        <button
          className="md:hidden text-white p-2"
          onClick={() => setMobileOpen(o => !o)}
        >
          {mobileOpen ? <X size={20} /> : <Menu size={20} />}
        </button>
      </div>

      {/* Mobile Dropdown */}
      <AnimatePresence>
        {mobileOpen && (
          <motion.div
            initial={{ opacity: 0, y: -10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
            className="mt-2 glass rounded-2xl border border-white/10 p-4 flex flex-col gap-2"
          >
            {NAV_ITEMS.map(([label, hash]) => (
              <button
                key={label}
                onClick={() => navigate(hash)}
                className={`text-left px-4 py-2 rounded-xl text-xs font-[Inter] uppercase tracking-widest transition-colors ${
                  currentPage === hash ? 'text-[#6FFAFF] bg-[#6FFAFF]/10' : 'text-gray-400 hover:text-white'
                }`}
              >
                {label}
              </button>
            ))}
            <div className="border-t border-white/10 pt-2 flex flex-col gap-2">
              <button onClick={() => navigate('analysis')} className="px-4 py-2 bg-[#6FFAFF]/10 border border-[#6FFAFF]/30 rounded-xl text-[#6FFAFF] text-[10px] font-bold uppercase tracking-widest">Upload & Analyze</button>
              <button onClick={() => navigate('sar')} className="px-4 py-2 bg-[#6FFAFF]/10 border border-[#6FFAFF]/30 rounded-xl text-[#6FFAFF] text-[10px] font-bold uppercase tracking-widest">SAR Intel</button>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </nav>
  );
}
