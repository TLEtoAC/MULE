import React, { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';

const THREAT_SOURCES = ['Telegram Channel', 'Dark Forum', 'Paste Site', 'IRC Channel', 'Onion Market', 'Discord Server'];
const THREAT_TYPES = ['Mule Recruitment', 'Account Sale', 'Credential Leak', 'Phishing Kit', 'SIM Swap Service', 'KYC Bypass'];
const SEVERITY_MAP = { critical: 'bg-red-500/15 text-red-400 border-red-500/30', high: 'bg-orange-500/15 text-orange-400 border-orange-500/30', medium: 'bg-yellow-500/15 text-yellow-400 border-yellow-500/30', low: 'bg-green-500/15 text-green-400 border-green-500/30' };

function generateThreat(id) {
    const severities = ['critical', 'high', 'medium', 'low'];
    const sev = severities[Math.floor(Math.random() * severities.length)];
    const source = THREAT_SOURCES[Math.floor(Math.random() * THREAT_SOURCES.length)];
    const type = THREAT_TYPES[Math.floor(Math.random() * THREAT_TYPES.length)];
    const banks = ['SBI', 'HDFC', 'AXIS', 'PNB', 'BOM', 'ICICI', 'KOTAK'];
    const bank = banks[Math.floor(Math.random() * banks.length)];
    const snippets = {
        'Mule Recruitment': `"Looking for ${bank} account holders. ₹5000/day for letting us use your account. DM for details. No risk."`,
        'Account Sale': `"Fresh ${bank} savings account with ATM card + net banking. KYC done. ₹12000 fixed. Bulk available."`,
        'Credential Leak': `"New dump: ${bank} net banking credentials x${Math.floor(Math.random() * 500 + 100)}. Verified 40%+ valid. Price: $${Math.floor(Math.random() * 50 + 10)}/line"`,
        'Phishing Kit': `"Updated ${bank} phishing page. Bypasses OTP. Includes SMS gateway integration. Setup guide included."`,
        'SIM Swap Service': `"SIM swap service for Indian numbers. Works with ${bank}, Jio, Airtel. 24hr turnaround. ₹8000/swap."`,
        'KYC Bypass': `"Fake Aadhaar + PAN generation for ${bank} account opening. Passes video KYC. Premium service."`,
    };
    const ago = Math.floor(Math.random() * 180) + 1;
    return {
        id, severity: sev, source, type, bank,
        snippet: snippets[type],
        timestamp: `${ago}m ago`,
        agoMinutes: ago,
        mentions: Math.floor(Math.random() * 50 + 1),
        actors: Math.floor(Math.random() * 8 + 1),
    };
}

export default function DarkWebMonitor({ isPremium }) {
    const [threats, setThreats] = useState([]);
    const [filter, setFilter] = useState('all');
    const [scanning, setScanning] = useState(false);
    const [scanProgress, setScanProgress] = useState(0);
    const [selectedThreat, setSelectedThreat] = useState(null);

    useEffect(() => {
        const initial = Array.from({ length: 12 }, (_, i) => generateThreat(i));
        setThreats(initial.sort((a, b) => a.agoMinutes - b.agoMinutes));
    }, []);

    // Live feed simulation
    useEffect(() => {
        const iv = setInterval(() => {
            setThreats(prev => {
                const newThreat = generateThreat(Date.now());
                return [newThreat, ...prev].slice(0, 30);
            });
        }, 15000);
        return () => clearInterval(iv);
    }, []);

    const handleDeepScan = () => {
        setScanning(true);
        setScanProgress(0);
        const iv = setInterval(() => {
            setScanProgress(p => {
                if (p >= 100) { clearInterval(iv); setScanning(false); return 100; }
                return p + Math.random() * 8 + 2;
            });
        }, 300);
    };

    const filtered = filter === 'all' ? threats : threats.filter(t => t.severity === filter);
    const criticalCount = threats.filter(t => t.severity === 'critical').length;
    const highCount = threats.filter(t => t.severity === 'high').length;
    const accent = isPremium ? '#DFBA73' : '#6FFAFF';

    return (
        <div className="space-y-6">
            {/* Header Stats */}
            <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                {[
                    { label: 'Active Threats', value: threats.length, color: '#ef4444', icon: '🌐' },
                    { label: 'Critical', value: criticalCount, color: '#ef4444', icon: '🔴' },
                    { label: 'High Severity', value: highCount, color: '#f97316', icon: '🟠' },
                    { label: 'Sources Monitored', value: '847', color: accent, icon: '📡' },
                ].map((s, i) => (
                    <div key={i} className="rounded-xl border border-white/10 bg-white/[0.02] p-4 relative overflow-hidden">
                        <div className="text-[9px] uppercase tracking-[0.3em] text-gray-500 font-bold">{s.label}</div>
                        <div className="text-2xl font-bold font-mono mt-1" style={{ color: s.color }}>{s.value}</div>
                        <div className="absolute top-3 right-3 text-lg opacity-30">{s.icon}</div>
                    </div>
                ))}
            </div>

            {/* Scan Bar */}
            <div className={`rounded-xl border ${isPremium ? 'border-[#DFBA73]/20' : 'border-white/10'} bg-black/40 p-4 flex flex-col sm:flex-row items-start sm:items-center gap-4`}>
                <div className="flex-1">
                    <h3 className="text-xs font-bold text-white uppercase tracking-wider">Deep Web Crawler</h3>
                    <p className="text-[10px] text-gray-500 mt-0.5">Scan Tor exit nodes, paste sites, and encrypted channels for mentions of tracked accounts.</p>
                </div>
                {scanning ? (
                    <div className="w-48">
                        <div className="w-full h-2 rounded-full bg-white/5 overflow-hidden">
                            <motion.div className="h-full rounded-full bg-gradient-to-r from-red-500 via-orange-500 to-yellow-500"
                                animate={{ width: `${Math.min(scanProgress, 100)}%` }} />
                        </div>
                        <div className="text-[9px] text-gray-500 font-mono mt-1 text-center">{Math.min(Math.round(scanProgress), 100)}% — Scanning dark web...</div>
                    </div>
                ) : (
                    <button onClick={handleDeepScan}
                        className={`px-5 py-2 rounded-xl text-[10px] font-bold uppercase tracking-widest transition-all ${isPremium ? 'bg-[#DFBA73]/10 border border-[#DFBA73]/30 text-[#DFBA73] hover:bg-[#DFBA73] hover:text-black' : 'bg-red-500/10 border border-red-500/30 text-red-400 hover:bg-red-500 hover:text-white'}`}>
                        🕷 Launch Deep Scan
                    </button>
                )}
            </div>

            {/* Filters */}
            <div className="flex gap-2 flex-wrap">
                {['all', 'critical', 'high', 'medium', 'low'].map(f => (
                    <button key={f} onClick={() => setFilter(f)}
                        className={`px-3 py-1.5 rounded-full text-[9px] font-bold uppercase tracking-widest transition-all border ${filter === f ? `bg-white/10 border-white/20 text-white` : 'border-white/5 text-gray-500 hover:text-white'}`}>
                        {f === 'all' ? `All (${threats.length})` : `${f} (${threats.filter(t => t.severity === f).length})`}
                    </button>
                ))}
            </div>

            {/* Threat Feed */}
            <div className="space-y-2">
                <div className="flex items-center gap-2 mb-1">
                    <div className="w-2 h-2 rounded-full bg-red-500 animate-pulse" />
                    <span className="text-[10px] text-gray-500 uppercase tracking-widest font-bold">Live Threat Feed</span>
                </div>
                <AnimatePresence>
                    {filtered.map(threat => (
                        <motion.div key={threat.id}
                            initial={{ opacity: 0, x: -20 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: 20 }}
                            onClick={() => setSelectedThreat(selectedThreat?.id === threat.id ? null : threat)}
                            className={`p-4 rounded-xl border bg-black/30 cursor-pointer transition-all hover:bg-black/50 ${selectedThreat?.id === threat.id ? 'border-white/20' : 'border-white/5'}`}>
                            <div className="flex items-start gap-3">
                                <span className={`text-[8px] font-bold px-2 py-0.5 rounded-full border shrink-0 mt-0.5 ${SEVERITY_MAP[threat.severity]}`}>
                                    {threat.severity.toUpperCase()}
                                </span>
                                <div className="flex-1 min-w-0">
                                    <div className="flex items-center gap-2 flex-wrap">
                                        <span className="text-xs font-bold text-white">{threat.type}</span>
                                        <span className="text-[8px] px-1.5 py-0.5 rounded bg-white/5 text-gray-400 font-mono">{threat.source}</span>
                                        <span className="text-[8px] px-1.5 py-0.5 rounded bg-blue-500/10 text-blue-400 font-mono">{threat.bank}</span>
                                    </div>
                                    <p className="text-[11px] text-gray-400 mt-1 italic leading-relaxed truncate">{threat.snippet}</p>
                                </div>
                                <span className="text-[9px] text-gray-600 font-mono shrink-0">{threat.timestamp}</span>
                            </div>
                            <AnimatePresence>
                                {selectedThreat?.id === threat.id && (
                                    <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: 'auto', opacity: 1 }} exit={{ height: 0, opacity: 0 }}
                                        className="overflow-hidden">
                                        <div className="mt-3 pt-3 border-t border-white/5 grid grid-cols-2 sm:grid-cols-4 gap-3 text-[10px]">
                                            <div><span className="text-gray-500 block">Threat Actors</span><span className="text-white font-bold">{threat.actors} identified</span></div>
                                            <div><span className="text-gray-500 block">Mentions</span><span className="text-white font-bold">{threat.mentions} posts</span></div>
                                            <div><span className="text-gray-500 block">Bank Affected</span><span className="text-white font-bold">{threat.bank}</span></div>
                                            <div><span className="text-gray-500 block">Intel Hash</span><span className="text-gray-400 font-mono break-all">{Math.random().toString(36).slice(2, 14)}</span></div>
                                        </div>
                                        <div className="flex gap-2 mt-3">
                                            <button className="px-3 py-1.5 rounded-lg bg-red-500/10 border border-red-500/30 text-red-400 text-[9px] font-bold uppercase tracking-widest hover:bg-red-500 hover:text-white transition-all">
                                                Escalate to RBI
                                            </button>
                                            <button className="px-3 py-1.5 rounded-lg bg-white/5 border border-white/10 text-gray-400 text-[9px] font-bold uppercase tracking-widest hover:text-white transition-all">
                                                Archive Intel
                                            </button>
                                        </div>
                                    </motion.div>
                                )}
                            </AnimatePresence>
                        </motion.div>
                    ))}
                </AnimatePresence>
            </div>
        </div>
    );
}
