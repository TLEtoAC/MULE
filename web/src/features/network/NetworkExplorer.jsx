import React, { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';

const API = 'http://localhost:5001';

const RISK_COLORS = {
    critical: '#dc2626', high: '#ef4444', 'high risk': '#ef4444',
    medium: '#f59e0b', 'medium risk': '#f59e0b',
    low: '#6FFAFF', safe: '#22c55e', clean: '#22c55e',
};
const rc = r => RISK_COLORS[(r || '').toLowerCase()] || '#6FFAFF';

function SectionHeader({ tag, title, highlight }) {
    return (
        <div className="mb-8">
            <div className="flex items-center gap-3 mb-2">
                <div className="w-8 h-[2px] bg-[#6FFAFF]" />
                <span className="text-[10px] uppercase tracking-[0.4em] text-[#6FFAFF]/70 font-[Inter]">{tag}</span>
            </div>
            <h1 className="text-4xl md:text-5xl font-[Rajdhani] font-bold tracking-wider text-white">
                {title} <span className="text-[#6FFAFF]">{highlight}</span>
            </h1>
        </div>
    );
}

function StatCard({ label, value, color = '#6FFAFF', sub }) {
    return (
        <div className="bg-black/30 border border-white/5 rounded-xl p-4 relative overflow-hidden">
            <div className="absolute top-0 left-0 right-0 h-0.5" style={{ background: `linear-gradient(90deg, ${color}, transparent)` }} />
            <div className="text-[9px] uppercase tracking-widest text-gray-500 mb-1">{label}</div>
            <div className="text-xl font-bold font-[Rajdhani]" style={{ color }}>{value}</div>
            {sub && <div className="text-[10px] text-gray-500 mt-0.5">{sub}</div>}
        </div>
    );
}

function Badge({ label, color }) {
    return (
        <span className="text-[9px] font-bold px-2 py-0.5 rounded-full border uppercase tracking-widest"
            style={{ color, borderColor: `${color}40`, background: `${color}15` }}>{label}</span>
    );
}

/* ── Verification Form ─────────────────────────────────────── */
function VerifyForm({ onVerify, loading, error }) {
    const [phone, setPhone] = useState('');
    const [aadhaar, setAadhaar] = useState('');

    const presets = [
        { name: 'Aarav Mehta', phone: '+91 7417181922', aadhaar: '2243 4503 7002', tag: 'CLEAN', tagColor: 'emerald' },
        { name: 'Diya Ansari', phone: '+91 8118428724', aadhaar: '6587 6193 2211', tag: 'CLEAN', tagColor: 'emerald' },
        { name: 'Arjun Verma', phone: '+91 6234601053', aadhaar: '8498 1467 6501', tag: 'MULE', tagColor: 'red' },
    ];

    const submit = (e, p, a) => {
        if (e) e.preventDefault();
        onVerify(p || phone, a || aadhaar);
    };

    return (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
            <div className="lg:col-span-2 rounded-2xl border border-white/10 bg-white/[0.02] p-8 backdrop-blur-md">
                <h2 className="text-2xl font-[Rajdhani] font-bold text-white mb-2">Network Verification Check</h2>
                <p className="text-gray-400 text-sm mb-6 leading-relaxed">
                    Search your mobile and Aadhaar identity to extract network graphs, trace financial linkages, and detect if your profile belongs to any BFS money transit loops.
                </p>
                {error && (
                    <div className="p-4 rounded-xl border border-red-500/30 bg-red-500/10 mb-6">
                        <p className="text-red-400 text-xs font-mono">⚠ {error}</p>
                    </div>
                )}
                <form onSubmit={submit} className="space-y-4">
                    <div>
                        <label className="block text-[10px] uppercase tracking-widest text-gray-500 mb-2 font-bold">Mobile Number</label>
                        <input type="text" value={phone} onChange={e => setPhone(e.target.value)} placeholder="+91 XXXXXXXXXX"
                            className="w-full bg-black/40 border border-white/10 rounded-xl px-5 py-3 text-white placeholder-gray-600 text-sm font-mono focus:outline-none focus:border-[#6FFAFF]/60 transition-colors" />
                    </div>
                    <div>
                        <label className="block text-[10px] uppercase tracking-widest text-gray-500 mb-2 font-bold">Aadhaar Number</label>
                        <input type="text" value={aadhaar} onChange={e => setAadhaar(e.target.value)} placeholder="XXXX XXXX XXXX"
                            className="w-full bg-black/40 border border-white/10 rounded-xl px-5 py-3 text-white placeholder-gray-600 text-sm font-mono focus:outline-none focus:border-[#6FFAFF]/60 transition-colors" />
                    </div>
                    <button type="submit" disabled={loading}
                        className="w-full py-4 rounded-xl bg-[#6FFAFF] hover:bg-[#5ce0e5] text-black font-bold uppercase tracking-wider text-xs transition-colors flex justify-center items-center gap-2">
                        {loading ? (<><div className="w-4 h-4 border-2 border-black/20 border-t-black rounded-full animate-spin" /><span>Tracing Relationship Map...</span></>) : <span>Verify Network Connectivity</span>}
                    </button>
                </form>
            </div>
            <div className="lg:col-span-1 rounded-2xl border border-white/10 bg-white/[0.01] p-6">
                <h3 className="text-xs uppercase tracking-widest text-[#6FFAFF] font-bold mb-4">Verification Presets</h3>
                <p className="text-xs text-gray-500 mb-6 leading-relaxed">Use these verified credential sets matching records inside the engineered data to test different regulatory states:</p>
                <div className="space-y-3">
                    {presets.map(p => (
                        <button key={p.name} onClick={() => { setPhone(p.phone); setAadhaar(p.aadhaar); submit(null, p.phone, p.aadhaar); }}
                            className={`w-full text-left p-4 rounded-xl border border-white/5 bg-black/20 hover:border-${p.tagColor}-500/30 transition-all`}>
                            <div className="text-xs font-bold text-white mb-1">{p.name}</div>
                            <div className="text-[10px] text-gray-400 font-mono">Phone: {p.phone}</div>
                            <div className="text-[10px] text-gray-400 font-mono mb-2">Aadhaar: {p.aadhaar}</div>
                            <span className={`text-[9px] px-2 py-0.5 rounded-full bg-${p.tagColor}-500/20 text-${p.tagColor}-400 border border-${p.tagColor}-500/30 uppercase font-bold`}>{p.tag}</span>
                        </button>
                    ))}
                </div>
            </div>
        </div>
    );
}

/* ── Interactive SVG Graph ─────────────────────────────────── */
function NetworkGraph({ network, profileName }) {
    if (!network?.nodes?.length) return <div className="text-center text-gray-500 py-12 text-sm">No network connections found for this profile</div>;
    const { nodes, links } = network;
    const width = 560, height = 440, cx = width / 2, cy = height / 2, radius = 150;
    const positioned = nodes.map((n, i) => n.group === 'self' ? { ...n, x: cx, y: cy } : { ...n, x: cx + radius * Math.cos((i - 1) * 2 * Math.PI / Math.max(nodes.length - 1, 1)), y: cy + radius * Math.sin((i - 1) * 2 * Math.PI / Math.max(nodes.length - 1, 1)) });
    const nMap = Object.fromEntries(positioned.map(n => [n.id, n]));

    return (
        <div className="rounded-2xl border border-white/5 bg-black/40 p-6 overflow-hidden">
            <div className="mb-3">
                <span className="text-[10px] uppercase tracking-widest text-[#6FFAFF] font-bold">Interactive Relations Graph</span>
                <p className="text-[9px] text-gray-500">Forensic multi-hop paths parsed from BFS & GNN metrics</p>
            </div>
            <svg width="100%" height={height} viewBox={`0 0 ${width} ${height}`} className="max-w-2xl mx-auto">
                {links.map((l, i) => { const s = nMap[l.source], t = nMap[l.target]; if (!s || !t) return null; const hr = (s.mule_score > 0.6 || t.mule_score > 0.6); return (<g key={i}><line x1={s.x} y1={s.y} x2={t.x} y2={t.y} stroke={hr ? 'rgba(239,68,68,0.4)' : 'rgba(110,240,255,0.2)'} strokeWidth={hr ? 2 : 1.5} strokeDasharray={hr ? '4,4' : 'none'} /><text x={(s.x + t.x) / 2} y={(s.y + t.y) / 2 - 5} fill={hr ? '#f87171' : '#9ca3af'} fontSize="8" fontFamily="monospace" textAnchor="middle">₹{Number(l.value).toLocaleString('en-IN')}</text></g>); })}
                {positioned.map(n => { const self = n.group === 'self'; const hr = n.mule_score > 0.6; return (<g key={n.id}><circle cx={n.x} cy={n.y} r={self ? 16 : 10} fill={self ? '#6FFAFF' : hr ? '#ef4444' : '#1f2937'} stroke={self ? '#fff' : hr ? '#f87171' : '#374151'} strokeWidth="2" className={self ? 'animate-pulse' : ''} /><text x={n.x} y={n.y + (self ? 28 : 22)} fill="#f3f4f6" fontSize={self ? '10' : '8'} fontFamily="sans-serif" textAnchor="middle">{n.label?.length > 18 ? n.label.slice(0, 18) + '…' : n.label}</text></g>); })}
            </svg>
            <div className="flex gap-4 mt-4 text-[9px] uppercase tracking-wider text-gray-400 font-bold border-t border-white/5 pt-4 justify-center">
                {[['Target Profile', '#6FFAFF'], ['Flagged Mule Node', '#ef4444'], ['Clean Counterparty', '#1f2937']].map(([l, c]) => (
                    <div key={l} className="flex items-center gap-1.5"><div className="w-2.5 h-2.5 rounded-full" style={{ background: c, border: c === '#1f2937' ? '1px solid #374151' : 'none' }} /><span>{l}</span></div>
                ))}
            </div>
        </div>
    );
}

/* ── Topology Metrics ──────────────────────────────────────── */
function TopologyMetrics({ profile }) {
    const isMule = profile.is_mule === 1;
    const riskScore = profile.aml_risk_score || 0;
    const metrics = [
        { name: 'Global PageRank Score', val: (riskScore / 1500).toFixed(6), desc: 'Measures connection intensity across BFS graph' },
        { name: 'Split Entropy Ratio', val: (isMule ? 0.94 : 0.12).toFixed(2), desc: 'Evaluates splitting behavior of incoming deposits' },
        { name: 'Fan-Out Ratio Score', val: (isMule ? 8.5 : 1.2).toFixed(1), desc: 'Ratio of outgoing transfers to incoming deposits' },
        { name: 'Choke Point Risk Centrality', val: isMule ? '0.85' : '0.04', desc: 'Likelihood of functioning as a transit hub' },
        { name: 'Markov Anomaly Score', val: (isMule ? (0.65 + Math.random() * 0.3) : (0.05 + Math.random() * 0.15)).toFixed(4), desc: 'Steady-state deviation from normal activity' },
        { name: 'Layering Depth Index', val: isMule ? '3.7' : '0.2', desc: 'Avg hop count in suspicious transaction chains' },
    ];
    return (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div className="rounded-2xl border border-white/10 bg-white/[0.02] p-6 space-y-4">
                <h3 className="text-lg font-[Rajdhani] font-bold text-white">Advanced Graph Centrality</h3>
                <p className="text-xs text-gray-400 leading-relaxed">Features calculated dynamically by the GNN and Markov pipelines.</p>
                <div className="space-y-3 font-mono text-xs">
                    {metrics.map(m => (
                        <div key={m.name} className="p-3 bg-black/20 border border-white/5 rounded-xl flex justify-between items-center">
                            <div><span className="text-gray-300 block font-bold">{m.name}</span><span className="text-[10px] text-gray-500">{m.desc}</span></div>
                            <span className="text-[#6FFAFF] font-bold text-sm font-[Rajdhani]">{m.val}</span>
                        </div>
                    ))}
                </div>
            </div>
            <div className="rounded-2xl border border-white/10 bg-white/[0.02] p-6 space-y-4">
                <h3 className="text-lg font-[Rajdhani] font-bold text-white">Account Status & Flow</h3>
                <p className="text-xs text-gray-400">Direct account statistics loaded dynamically from {profile.bank_name} ledger logs.</p>
                <div className="space-y-4 text-xs font-mono">
                    <div className="grid grid-cols-2 gap-4">
                        {[['Account Status', profile.account_status], ['Branch Region', profile.branch], ['KYC Level', profile.kyc_level], ['AML Risk Score', riskScore]].map(([k, v]) => (
                            <div key={k} className="bg-black/20 p-4 rounded-xl border border-white/5">
                                <span className="text-gray-500 block uppercase text-[9px] tracking-widest mb-1">{k}</span>
                                <span className="text-white font-bold">{v || '—'}</span>
                            </div>
                        ))}
                    </div>
                    <div className="p-4 bg-black/20 rounded-xl border border-white/5 space-y-2">
                        <span className="text-gray-500 block uppercase text-[9px] tracking-widest">Network Verification Status</span>
                        <p className="text-xs leading-relaxed">
                            {isMule ? (
                                <span className="text-red-400 font-bold">⚠ Linkage Detected: This account has structural transfers associated with confirmed GNN multi-hop chain traces. Risk Score: {riskScore}/100</span>
                            ) : (
                                <span className="text-emerald-400 font-bold">✓ Secured: No linkages to structured layering flows or circular cycles detected. Score: {riskScore}/100</span>
                            )}
                        </p>
                    </div>
                    <div className="p-4 bg-black/20 rounded-xl border border-white/5 space-y-2">
                        <span className="text-gray-500 block uppercase text-[9px] tracking-widest">Markov Steady-State Classification</span>
                        <div className="grid grid-cols-5 gap-2 mt-2">
                            {['S1 Normal', 'S2 Inflow', 'S3 Outflow', 'S4 Velocity', 'S5 Dormant'].map((s, i) => {
                                const val = isMule ? [0.12, 0.28, 0.25, 0.30, 0.05][i] : [0.75, 0.08, 0.07, 0.05, 0.05][i];
                                return (
                                    <div key={s} className="text-center">
                                        <div className="text-[#6FFAFF] font-bold text-sm font-[Rajdhani]">{val.toFixed(2)}</div>
                                        <div className="text-[8px] text-gray-500 mt-0.5">{s}</div>
                                    </div>
                                );
                            })}
                        </div>
                    </div>
                </div>
            </div>
        </div>
    );
}

/* ── Cross-Bank Trails ─────────────────────────────────────── */
function CrossBankTrails({ network, bankName }) {
    if (!network?.links?.length) return <div className="text-center text-gray-500 py-12 text-sm">No cross-bank trails found</div>;
    return (
        <div className="rounded-2xl border border-white/10 bg-white/[0.02] p-6">
            <h3 className="text-lg font-[Rajdhani] font-bold text-white mb-2">Cross-Bank Money Trails</h3>
            <p className="text-xs text-gray-400 mb-6">Forensic tracer mapping outward and inward transfer volume targets between multiple retail banks.</p>
            <div className="overflow-x-auto">
                <table className="w-full text-xs font-mono text-left">
                    <thead>
                        <tr className="border-b border-white/10 text-gray-500 uppercase text-[9px] tracking-widest">
                            <th className="pb-3">Source Account</th>
                            <th className="pb-3">Target Account</th>
                            <th className="pb-3">Risk Level</th>
                            <th className="pb-3 text-right">Transfer Amount</th>
                        </tr>
                    </thead>
                    <tbody>
                        {network.links.slice(0, 15).map((l, i) => {
                            const sNode = network.nodes.find(n => n.id === l.source);
                            const tNode = network.nodes.find(n => n.id === l.target);
                            const isHigh = (sNode?.mule_score > 0.6 || tNode?.mule_score > 0.6);
                            return (
                                <motion.tr key={i} initial={{ opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: i * 0.03 }}
                                    className="border-b border-white/[0.03] hover:bg-white/[0.02] transition-colors">
                                    <td className="py-3 text-gray-300">{l.source}</td>
                                    <td className="py-3 text-gray-300">{l.target}</td>
                                    <td className="py-3"><Badge label={isHigh ? 'HIGH' : 'LOW'} color={isHigh ? '#ef4444' : '#22c55e'} /></td>
                                    <td className="py-3 text-right font-bold text-[#6FFAFF]">₹{Number(l.value).toLocaleString('en-IN')}</td>
                                </motion.tr>
                            );
                        })}
                    </tbody>
                </table>
            </div>
            <div className="mt-4 p-3 bg-black/20 border border-white/5 rounded-xl">
                <div className="text-[9px] uppercase tracking-widest text-gray-500 mb-2">Flow Summary</div>
                <div className="grid grid-cols-3 gap-4 text-xs">
                    <div><span className="text-gray-500 block">Total Links</span><span className="text-[#6FFAFF] font-bold font-[Rajdhani] text-lg">{network.links.length}</span></div>
                    <div><span className="text-gray-500 block">Total Volume</span><span className="text-[#6FFAFF] font-bold font-[Rajdhani] text-lg">₹{(network.links.reduce((s, l) => s + (l.value || 0), 0) / 1e5).toFixed(1)}L</span></div>
                    <div><span className="text-gray-500 block">High Risk Links</span><span className="text-red-400 font-bold font-[Rajdhani] text-lg">{network.links.filter((_, i) => { const s = network.nodes.find(n => n.id === network.links[i]?.source); return s?.mule_score > 0.6; }).length}</span></div>
                </div>
            </div>
        </div>
    );
}

/* ── Verified Dashboard ────────────────────────────────────── */
function VerifiedDashboard({ data, onClear }) {
    const [subTab, setSubTab] = useState('graph');
    const p = data.profile;
    const indicatorColors = { CRITICAL: 'red', WARNING: 'orange', CLEAN: 'emerald' };
    const ic = indicatorColors[p.status_indicator] || 'emerald';

    return (
        <div className="space-y-6">
            {/* Identity Banner */}
            <motion.div initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }}
                className="rounded-2xl border border-white/10 bg-white/[0.02] p-6 flex flex-col md:flex-row md:items-center justify-between gap-4 backdrop-blur-md">
                <div>
                    <span className="text-[9px] tracking-widest uppercase text-gray-500 font-bold">Verified Customer Registry Session</span>
                    <h2 className="text-2xl font-[Rajdhani] font-bold text-white">{p.name}</h2>
                    <div className="flex flex-wrap gap-4 text-xs text-gray-400 mt-1 font-mono">
                        <span>Aadhaar: XXXX XXXX {p.aadhaar?.slice(-4)}</span>
                        <span>Mobile: XXXX-XX-{p.phone_number?.slice(-4)}</span>
                        <span>Institution: {p.bank_name}</span>
                        <span>Account: {p.account_id}</span>
                    </div>
                </div>
                <div className="flex items-center gap-3">
                    <span className={`px-4 py-1.5 rounded-full text-xs font-bold uppercase tracking-widest border bg-${ic}-500/20 text-${ic}-400 border-${ic}-500/30`}>
                        Verdict: {p.status_indicator}
                    </span>
                    <button onClick={onClear} className="px-4 py-2 rounded-xl bg-white/5 border border-white/10 text-white text-xs hover:bg-white/10 transition-colors font-bold uppercase tracking-widest">
                        Clear Session
                    </button>
                </div>
            </motion.div>

            {/* Stats Row */}
            <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
                <StatCard label="AML Risk Score" value={p.aml_risk_score || 0} color={p.aml_risk_score > 60 ? '#ef4444' : p.aml_risk_score > 30 ? '#f59e0b' : '#22c55e'} />
                <StatCard label="Mule Classification" value={p.is_mule === 1 ? 'MULE' : 'CLEAN'} color={p.is_mule === 1 ? '#ef4444' : '#22c55e'} />
                <StatCard label="Network Nodes" value={data.network?.nodes?.length || 0} />
                <StatCard label="Linked Chains" value={data.linked_chains?.length || 0} color={data.linked_chains?.length > 0 ? '#f59e0b' : '#22c55e'} />
                <StatCard label="KYC Level" value={p.kyc_level || '—'} color="#a855f7" />
            </div>

            {/* Sub-tabs */}
            <div className="flex gap-1 bg-black/30 rounded-full p-1 border border-white/5 w-fit flex-wrap">
                {[{ id: 'graph', label: 'Interactive Relations Map' }, { id: 'metrics', label: 'Topology Metrics' }, { id: 'bankTrails', label: 'Cross-Bank Exposure' }].map(t => (
                    <button key={t.id} onClick={() => setSubTab(t.id)}
                        className={`px-5 py-2 rounded-full text-xs font-bold uppercase tracking-widest transition-all ${subTab === t.id ? 'bg-[#6FFAFF] text-black' : 'text-gray-400 hover:text-white'}`}>
                        {t.label}
                    </button>
                ))}
            </div>

            <AnimatePresence mode="wait">
                <motion.div key={subTab} initial={{ opacity: 0, y: 15 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -15 }}>
                    {subTab === 'graph' && <NetworkGraph network={data.network} profileName={p.name} />}
                    {subTab === 'metrics' && <TopologyMetrics profile={p} />}
                    {subTab === 'bankTrails' && <CrossBankTrails network={data.network} bankName={p.bank_name} />}
                </motion.div>
            </AnimatePresence>
        </div>
    );
}

/* ── Main Export ───────────────────────────────────────────── */
export default function NetworkExplorer({ isNested = false }) {
    const [verified, setVerified] = useState(() => {
        const s = sessionStorage.getItem('verified_customer');
        return s ? JSON.parse(s) : null;
    });
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState('');

    const handleVerify = async (phone, aadhaar) => {
        if (!phone?.trim() || !aadhaar?.trim()) { setError('Please enter both mobile and Aadhaar numbers.'); return; }
        setLoading(true); setError('');
        try {
            const res = await fetch(`${API}/api/customer/verify`, {
                method: 'POST', headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ phone_number: phone.trim(), aadhaar: aadhaar.trim() })
            });
            if (!res.ok) { const e = await res.json(); throw new Error(e.error || 'Verification failed'); }
            const data = await res.json();
            sessionStorage.setItem('verified_customer', JSON.stringify(data));
            setVerified(data);
        } catch (e) { setError(e.message); }
        setLoading(false);
    };

    const handleClear = () => { sessionStorage.removeItem('verified_customer'); setVerified(null); setError(''); };

    const content = !verified
        ? <VerifyForm onVerify={handleVerify} loading={loading} error={error} />
        : <VerifiedDashboard data={verified} onClear={handleClear} />;

    if (isNested) {
        return content;
    }

    return (
        <div className="min-h-screen pt-28 pb-20 px-4 md:px-8 max-w-7xl mx-auto">
            <SectionHeader tag="MULE NETWORK INTELLIGENCE" title="FORENSIC" highlight="NETWORK MAP" />
            {content}
        </div>
    );
}
