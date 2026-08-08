import React, { useState, useEffect, useRef } from 'react';
import { motion } from 'framer-motion';

// India fraud hotspot data with coordinates mapped to SVG viewBox (0-1000 x 0-1000)
const HOTSPOTS = [
    { id: 1, name: 'Jamtara, Jharkhand', x: 625, y: 430, risk: 97, type: 'Phishing Capital', txns: 4821, color: '#ef4444', desc: 'India\'s phishing capital. Organized mule recruitment rings.' },
    { id: 2, name: 'Mewat, Haryana', x: 440, y: 310, risk: 91, type: 'Sextortion Hub', txns: 3104, color: '#ef4444', desc: 'Sextortion-based fraud with mule layering networks.' },
    { id: 3, name: 'Mumbai, Maharashtra', x: 370, y: 560, risk: 78, type: 'Financial Hub', txns: 8932, color: '#f97316', desc: 'High-volume transaction laundering through shell accounts.' },
    { id: 4, name: 'Bengaluru, Karnataka', x: 415, y: 680, risk: 65, type: 'Tech Fraud', txns: 2845, color: '#f59e0b', desc: 'Tech support scams and crypto off-ramping operations.' },
    { id: 5, name: 'Hyderabad, Telangana', x: 455, y: 610, risk: 72, type: 'Cyber Crime Hub', txns: 3291, color: '#f97316', desc: 'Organized cybercrime syndicates with cross-border ops.' },
    { id: 6, name: 'Delhi NCR', x: 455, y: 290, risk: 82, type: 'Command Center', txns: 7120, color: '#ef4444', desc: 'Central coordination for pan-India mule networks.' },
    { id: 7, name: 'Kolkata, West Bengal', x: 650, y: 430, risk: 68, type: 'Call Center Fraud', txns: 2210, color: '#f59e0b', desc: 'Fake call center operations targeting foreign nationals.' },
    { id: 8, name: 'Ahmedabad, Gujarat', x: 345, y: 430, risk: 58, type: 'Hawala Network', txns: 1890, color: '#f59e0b', desc: 'Informal hawala channels linked to mule accounts.' },
    { id: 9, name: 'Chennai, Tamil Nadu', x: 460, y: 730, risk: 52, type: 'UPI Fraud', txns: 1540, color: '#22c55e', desc: 'UPI payment fraud and QR code scams.' },
    { id: 10, name: 'Lucknow, UP', x: 510, y: 340, risk: 61, type: 'Emerging Hub', txns: 1320, color: '#f59e0b', desc: 'Rapidly growing fraud ecosystem with rural mule recruitment.' },
    { id: 11, name: 'Jaipur, Rajasthan', x: 395, y: 350, risk: 55, type: 'Loan Fraud', txns: 980, color: '#f59e0b', desc: 'Fake loan apps and micro-lending scams.' },
    { id: 12, name: 'Pune, Maharashtra', x: 385, y: 570, risk: 48, type: 'IT Corridor', txns: 1120, color: '#22c55e', desc: 'Tech-savvy fraud including API abuse and scraping.' },
];

const RECENT_ALERTS = [
    { ip: '103.21.XX.XX', location: 'Jamtara', type: 'Bulk UPI Transfer', risk: 95, time: '2m ago' },
    { ip: '49.36.XX.XX', location: 'Mewat', type: 'Account Creation Burst', risk: 88, time: '5m ago' },
    { ip: '122.176.XX.XX', location: 'Delhi NCR', type: 'VPN + Multiple Logins', risk: 79, time: '8m ago' },
    { ip: '117.200.XX.XX', location: 'Mumbai', type: 'Cross-bank NEFT', risk: 72, time: '12m ago' },
    { ip: '59.97.XX.XX', location: 'Bengaluru', type: 'Crypto Exchange Access', risk: 65, time: '15m ago' },
    { ip: '14.139.XX.XX', location: 'Hyderabad', type: 'Suspicious API Call', risk: 58, time: '22m ago' },
];

export default function GeoHeatmap({ isPremium }) {
    const [selectedSpot, setSelectedSpot] = useState(null);
    const [pulsePhase, setPulsePhase] = useState(0);
    const accent = isPremium ? '#DFBA73' : '#6FFAFF';

    useEffect(() => {
        const iv = setInterval(() => setPulsePhase(p => p + 1), 2000);
        return () => clearInterval(iv);
    }, []);

    return (
        <div className="space-y-6">
            {/* Stats Row */}
            <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                {[
                    { label: 'Hotspots Tracked', value: HOTSPOTS.length, color: '#ef4444', icon: '📍' },
                    { label: 'Critical Zones', value: HOTSPOTS.filter(h => h.risk > 80).length, color: '#ef4444', icon: '🔴' },
                    { label: 'Total Flagged Txns', value: '35,273', color: '#f97316', icon: '⚡' },
                    { label: 'Active IP Alerts', value: RECENT_ALERTS.length, color: accent, icon: '🛡' },
                ].map((s, i) => (
                    <div key={i} className="rounded-xl border border-white/10 bg-white/[0.02] p-4 relative overflow-hidden">
                        <div className="text-[9px] uppercase tracking-[0.3em] text-gray-500 font-bold">{s.label}</div>
                        <div className="text-2xl font-bold font-mono mt-1" style={{ color: s.color }}>{s.value}</div>
                        <div className="absolute top-3 right-3 text-lg opacity-30">{s.icon}</div>
                    </div>
                ))}
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                {/* Map Area */}
                <div className="lg:col-span-2 rounded-2xl border border-white/10 bg-black/40 p-4 relative overflow-hidden">
                    <div className="flex items-center justify-between mb-3">
                        <h3 className="text-xs font-bold text-white uppercase tracking-wider">India Fraud Geolocation Map</h3>
                        <div className="flex items-center gap-2">
                            <div className="w-2 h-2 rounded-full bg-red-500 animate-pulse" />
                            <span className="text-[9px] text-gray-500 font-mono">LIVE MONITORING</span>
                        </div>
                    </div>

                    <svg viewBox="250 200 500 650" className="w-full" style={{ maxHeight: '500px' }}>
                        {/* Grid lines for cyber aesthetic */}
                        {Array.from({ length: 20 }, (_, i) => (
                            <React.Fragment key={i}>
                                <line x1={250} y1={200 + i * 32.5} x2={750} y2={200 + i * 32.5} stroke="rgba(255,255,255,0.03)" strokeWidth="0.5" />
                                <line x1={250 + i * 25} y1={200} x2={250 + i * 25} y2={850} stroke="rgba(255,255,255,0.03)" strokeWidth="0.5" />
                            </React.Fragment>
                        ))}

                        {/* Simplified India outline */}
                        <path d="M455,240 L500,235 L530,250 L560,240 L580,260 L600,250 L640,270 L660,310 L680,350 L670,400 L660,430 L650,460 L630,490 L600,510 L580,540 L560,570 L530,600 L510,640 L490,680 L480,720 L460,760 L440,780 L430,800 L420,790 L410,750 L400,720 L380,690 L370,650 L360,610 L350,580 L340,540 L330,500 L320,460 L330,430 L340,400 L350,370 L360,340 L380,310 L400,290 L420,270 L440,255 Z"
                            fill="rgba(111,250,255,0.03)" stroke="rgba(111,250,255,0.15)" strokeWidth="1.5" />

                        {/* Hotspot markers with pulse */}
                        {HOTSPOTS.map(spot => (
                            <g key={spot.id} onClick={() => setSelectedSpot(selectedSpot?.id === spot.id ? null : spot)} className="cursor-pointer">
                                {/* Outer pulse ring */}
                                <circle cx={spot.x} cy={spot.y} r={spot.risk > 80 ? 18 : 12} fill="none" stroke={spot.color} strokeWidth="0.5" opacity={0.3}>
                                    <animate attributeName="r" values={`${spot.risk > 80 ? 14 : 10};${spot.risk > 80 ? 24 : 16};${spot.risk > 80 ? 14 : 10}`} dur="3s" repeatCount="indefinite" />
                                    <animate attributeName="opacity" values="0.4;0.1;0.4" dur="3s" repeatCount="indefinite" />
                                </circle>
                                {/* Glow */}
                                <circle cx={spot.x} cy={spot.y} r={spot.risk > 80 ? 8 : 5} fill={spot.color} opacity={0.2} />
                                {/* Core dot */}
                                <circle cx={spot.x} cy={spot.y} r={spot.risk > 80 ? 5 : 3} fill={spot.color} stroke="white" strokeWidth="0.5" opacity={0.9} />
                                {/* Label */}
                                <text x={spot.x + 10} y={spot.y + 4} fill="white" fontSize="8" fontFamily="monospace" opacity={0.7}>{spot.name.split(',')[0]}</text>
                                {/* Selection ring */}
                                {selectedSpot?.id === spot.id && (
                                    <circle cx={spot.x} cy={spot.y} r={20} fill="none" stroke="white" strokeWidth="1" strokeDasharray="3,3" opacity={0.6}>
                                        <animateTransform attributeName="transform" type="rotate" values={`0 ${spot.x} ${spot.y};360 ${spot.x} ${spot.y}`} dur="4s" repeatCount="indefinite" />
                                    </circle>
                                )}
                            </g>
                        ))}
                    </svg>

                    {/* Legend */}
                    <div className="flex gap-4 mt-2 justify-center">
                        {[{ color: '#ef4444', label: 'Critical (>80)' }, { color: '#f97316', label: 'High (60-80)' }, { color: '#f59e0b', label: 'Medium (40-60)' }, { color: '#22c55e', label: 'Low (<40)' }].map(l => (
                            <div key={l.label} className="flex items-center gap-1.5">
                                <div className="w-2 h-2 rounded-full" style={{ backgroundColor: l.color }} />
                                <span className="text-[8px] text-gray-500">{l.label}</span>
                            </div>
                        ))}
                    </div>
                </div>

                {/* Side Panel */}
                <div className="space-y-4">
                    {/* Selected Hotspot Detail */}
                    {selectedSpot ? (
                        <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }}
                            className="rounded-xl border border-white/10 bg-white/[0.02] p-5 space-y-3">
                            <div className="flex items-center justify-between">
                                <h4 className="text-sm font-bold text-white">{selectedSpot.name}</h4>
                                <span className={`text-[8px] font-bold px-2 py-0.5 rounded-full border ${selectedSpot.risk > 80 ? 'bg-red-500/15 text-red-400 border-red-500/30' : 'bg-orange-500/15 text-orange-400 border-orange-500/30'}`}>
                                    RISK: {selectedSpot.risk}%
                                </span>
                            </div>
                            <p className="text-[11px] text-gray-400 leading-relaxed">{selectedSpot.desc}</p>
                            <div className="grid grid-cols-2 gap-2 text-[10px]">
                                <div><span className="text-gray-500 block">Type</span><span className="text-white font-bold">{selectedSpot.type}</span></div>
                                <div><span className="text-gray-500 block">Flagged Txns</span><span className="text-white font-bold">{selectedSpot.txns.toLocaleString()}</span></div>
                            </div>
                            <div className="w-full h-2 rounded-full bg-white/5 overflow-hidden">
                                <motion.div initial={{ width: 0 }} animate={{ width: `${selectedSpot.risk}%` }}
                                    className="h-full rounded-full" style={{ backgroundColor: selectedSpot.color }} />
                            </div>
                        </motion.div>
                    ) : (
                        <div className="rounded-xl border border-white/5 bg-white/[0.01] p-5 text-center">
                            <p className="text-[11px] text-gray-500">Click a hotspot on the map to view details</p>
                        </div>
                    )}

                    {/* Recent IP Alerts */}
                    <div className="rounded-xl border border-white/10 bg-white/[0.02] p-4 space-y-3">
                        <h4 className="text-xs font-bold text-white uppercase tracking-wider">Recent IP Alerts</h4>
                        <div className="space-y-2">
                            {RECENT_ALERTS.map((a, i) => (
                                <div key={i} className="flex items-center gap-3 p-2 rounded-lg bg-black/30 border border-white/5">
                                    <div className="w-8 h-8 rounded-lg bg-red-500/10 flex items-center justify-center shrink-0">
                                        <span className="text-[9px] font-bold text-red-400">{a.risk}%</span>
                                    </div>
                                    <div className="flex-1 min-w-0">
                                        <div className="text-[10px] font-mono text-white">{a.ip}</div>
                                        <div className="text-[9px] text-gray-500">{a.location} — {a.type}</div>
                                    </div>
                                    <span className="text-[8px] text-gray-600 font-mono shrink-0">{a.time}</span>
                                </div>
                            ))}
                        </div>
                    </div>
                </div>
            </div>
        </div>
    );
}
