import React from 'react';
import { Shield } from 'lucide-react';

export default function Navbar() {
    return (
        <nav className="fixed top-6 left-1/2 -translate-x-1/2 w-[90%] max-w-6xl z-50">
            <div className="glass px-5 py-3 rounded-full border border-white/10 flex items-center justify-between shadow-[0_4px_30px_rgba(0,0,0,0.5)]">

                {/* Logo */}
                <div className="flex items-center gap-3">
                    <img src="/assets/detectra-logo.png" alt="Detectra Logo" className="h-8 w-auto object-contain" />
                    <span className="text-lg font-[Rajdhani] font-bold tracking-[0.15em] text-white">DETECTRA</span>
                </div>

                {/* Links */}
                <div className="hidden md:flex items-center gap-6 bg-black/20 px-6 py-1.5 rounded-full border border-white/5">
                    {[['Home', ''], ['RBI Brain', ''], ['Banks', ''], ['Network', ''], ['Enforcement', ''], ['About', '']].map(([item, hash], i) => (
                        <button
                            key={item}
                            onClick={() => hash ? (window.location.hash = hash) : (window.location.hash = '')}
                            className={`text-xs font-[Inter] uppercase tracking-[0.15em] transition-colors ${i === 0 ? 'text-[#6FFAFF]' : 'text-gray-400 hover:text-white'} bg-transparent border-none cursor-pointer`}
                        >
                            {item}
                        </button>
                    ))}
                </div>

                {/* Action */}
                <div className="hidden md:flex gap-3">
                    <button
                        onClick={() => window.location.hash = '#spiral'}
                        className="px-5 py-2 bg-[#6FFAFF]/10 border border-[#6FFAFF]/30 rounded-full text-[#6FFAFF] text-[10px] font-bold uppercase tracking-widest hover:bg-[#6FFAFF] hover:text-black transition-all cursor-pointer"
                    >
                        Spiral Verify
                    </button>
                    <button
                        onClick={() => window.location.hash = '#analysis'}
                        className="px-5 py-2 bg-[#6FFAFF]/10 border border-[#6FFAFF]/30 rounded-full text-[#6FFAFF] text-[10px] font-bold uppercase tracking-widest hover:bg-[#6FFAFF] hover:text-black transition-all cursor-pointer"
                    >
                        Upload & Analyze
                    </button>
                    <button
                        onClick={() => window.location.hash = '#sar'}
                        className="px-5 py-2 bg-[#6FFAFF]/10 border border-[#6FFAFF]/30 rounded-full text-[#6FFAFF] text-[10px] font-bold uppercase tracking-widest hover:bg-[#6FFAFF] hover:text-black transition-all cursor-pointer"
                    >
                        SAR Intel
                    </button>
                </div>
            </div>
        </nav>
    );
}
