import React, { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { user as userApi } from '../../lib/api';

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
            <p className="text-sm text-gray-500 mt-2 max-w-xl">
                Scan individual transactions for risk indicators and view real-time suspicious activity alerts.
            </p>
        </div>
    );
}

export default function UserPortal() {
    const [tab, setTab] = useState('scan');
    const [alerts, setAlerts] = useState([]);
    const [scanResult, setScanResult] = useState(null);
    const [scanLoading, setScanLoading] = useState(false);
    const [error, setError] = useState('');

    // Form fields
    const [sender, setSender] = useState('');
    const [receiver, setReceiver] = useState('');
    const [amount, setAmount] = useState('');
    const [txType, setTxType] = useState('transfer');

    useEffect(() => {
        userApi.alerts()
            .then(data => setAlerts(data.alerts || data || []))
            .catch(() => {});
    }, []);

    const handleScan = async () => {
        if (!sender.trim() || !receiver.trim() || !amount) return;
        setScanLoading(true);
        setScanResult(null);
        setError('');
        try {
            const r = await userApi.scanTransaction({
                sender: sender.trim(),
                receiver: receiver.trim(),
                amount: parseFloat(amount),
                type: txType,
            });
            setScanResult(r);
        } catch (e) {
            setError(e.message);
        }
        setScanLoading(false);
    };

    return (
        <div className="min-h-screen pt-28 pb-20 px-4 md:px-8 max-w-5xl mx-auto">
            <SectionHeader tag="Real-Time Transaction Safety" title="USER" highlight="PORTAL" />

            {/* Tab bar */}
            <div className="flex gap-1 mb-8 bg-black/30 rounded-full p-1 border border-white/5 w-fit">
                {[{ id: 'scan', label: 'Scan Transaction' }, { id: 'alerts', label: 'Activity Alerts' }].map(t => (
                    <button key={t.id} onClick={() => setTab(t.id)}
                        className={`px-5 py-2 rounded-full text-xs font-bold uppercase tracking-widest transition-all ${tab === t.id ? 'bg-[#6FFAFF] text-black' : 'text-gray-400 hover:text-white'}`}>
                        {t.label}
                    </button>
                ))}
            </div>

            {error && (
                <div className="p-4 rounded-xl border border-red-500/30 bg-red-500/10 mb-6">
                    <p className="text-red-400 text-sm font-mono">⚠ {error}</p>
                </div>
            )}

            <AnimatePresence mode="wait">
                {/* ── Scan Transaction ──────────────── */}
                {tab === 'scan' && (
                    <motion.div key="scan" initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }}>
                        <div className="rounded-2xl border border-white/10 bg-white/[0.02] p-6 mb-6 backdrop-blur-sm">
                            <label className="block text-[10px] uppercase tracking-[0.3em] text-[#6FFAFF]/60 mb-4">Transaction Details</label>
                            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 mb-4">
                                <div>
                                    <label className="block text-[9px] uppercase tracking-widest text-gray-500 mb-1">Sender Account</label>
                                    <input value={sender} onChange={e => setSender(e.target.value)} placeholder="e.g. A1001"
                                        className="w-full bg-black/40 border border-white/10 rounded-xl px-4 py-3 text-white placeholder-gray-600 text-sm font-mono focus:outline-none focus:border-[#6FFAFF]/60 transition-colors" />
                                </div>
                                <div>
                                    <label className="block text-[9px] uppercase tracking-widest text-gray-500 mb-1">Receiver Account</label>
                                    <input value={receiver} onChange={e => setReceiver(e.target.value)} placeholder="e.g. A2050"
                                        className="w-full bg-black/40 border border-white/10 rounded-xl px-4 py-3 text-white placeholder-gray-600 text-sm font-mono focus:outline-none focus:border-[#6FFAFF]/60 transition-colors" />
                                </div>
                                <div>
                                    <label className="block text-[9px] uppercase tracking-widest text-gray-500 mb-1">Amount (₹)</label>
                                    <input type="number" value={amount} onChange={e => setAmount(e.target.value)} placeholder="50000"
                                        className="w-full bg-black/40 border border-white/10 rounded-xl px-4 py-3 text-white placeholder-gray-600 text-sm font-mono focus:outline-none focus:border-[#6FFAFF]/60 transition-colors" />
                                </div>
                                <div>
                                    <label className="block text-[9px] uppercase tracking-widest text-gray-500 mb-1">Type</label>
                                    <select value={txType} onChange={e => setTxType(e.target.value)}
                                        className="w-full bg-black/40 border border-white/10 rounded-xl px-4 py-3 text-white text-sm focus:outline-none focus:border-[#6FFAFF]/60 transition-colors appearance-none cursor-pointer">
                                        <option value="transfer">Transfer</option>
                                        <option value="withdrawal">Withdrawal</option>
                                        <option value="deposit">Deposit</option>
                                    </select>
                                </div>
                            </div>
                            <button onClick={handleScan} disabled={scanLoading || !sender.trim() || !receiver.trim() || !amount}
                                className="px-7 py-3 rounded-xl bg-[#6FFAFF]/10 border border-[#6FFAFF]/30 text-[#6FFAFF] text-xs font-bold uppercase tracking-widest hover:bg-[#6FFAFF] hover:text-black transition-all disabled:opacity-30">
                                {scanLoading ? 'Scanning...' : 'Scan Transaction'}
                            </button>
                        </div>

                        {scanResult && (
                            <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }}
                                className={`rounded-2xl border p-6 ${scanResult.risk_level === 'high' || scanResult.is_suspicious
                                    ? 'border-red-500/30 bg-red-500/[0.05]'
                                    : 'border-green-500/30 bg-green-500/[0.05]'
                                    }`}>
                                <div className="flex items-center gap-3 mb-4">
                                    <span className="text-2xl">{scanResult.is_suspicious ? '⚠️' : '✅'}</span>
                                    <div>
                                        <h3 className="text-lg font-bold font-[Rajdhani] text-white">
                                            {scanResult.is_suspicious ? 'SUSPICIOUS TRANSACTION' : 'TRANSACTION APPEARS SAFE'}
                                        </h3>
                                        {scanResult.risk_score != null && (
                                            <span className="text-xs text-gray-400">Risk Score: {(scanResult.risk_score * 100).toFixed(1)}%</span>
                                        )}
                                    </div>
                                </div>
                                <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
                                    {Object.entries(scanResult).filter(([k]) => !['is_suspicious'].includes(k) && typeof scanResult[k] !== 'object').map(([k, v]) => (
                                        <div key={k} className="bg-black/30 rounded-xl px-3 py-2 border border-white/5">
                                            <div className="text-[8px] uppercase tracking-widest text-gray-500 mb-0.5">{k.replace(/_/g, ' ')}</div>
                                            <div className="text-sm font-[Rajdhani] font-bold text-white">{String(v)}</div>
                                        </div>
                                    ))}
                                </div>
                                {scanResult.flags && scanResult.flags.length > 0 && (
                                    <div className="mt-4 space-y-1">
                                        <h4 className="text-[10px] uppercase tracking-widest text-red-400 font-bold">Risk Flags</h4>
                                        {scanResult.flags.map((f, i) => (
                                            <div key={i} className="text-xs text-gray-400 flex items-center gap-2">
                                                <span className="text-red-400">▸</span> {f}
                                            </div>
                                        ))}
                                    </div>
                                )}
                            </motion.div>
                        )}
                    </motion.div>
                )}

                {/* ── Activity Alerts ──────────────── */}
                {tab === 'alerts' && (
                    <motion.div key="alerts" initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }}>
                        <div className="space-y-3">
                            {(Array.isArray(alerts) ? alerts : []).length === 0 && (
                                <div className="text-center py-16 text-gray-600 text-sm">No suspicious activity alerts at this time</div>
                            )}
                            {(Array.isArray(alerts) ? alerts : []).map((a, i) => (
                                <motion.div key={i} initial={{ opacity: 0, x: -20 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: i * 0.04 }}
                                    className="rounded-xl border border-white/10 bg-white/[0.02] p-4 hover:border-[#6FFAFF]/20 transition-colors">
                                    <div className="flex items-start justify-between">
                                        <div>
                                            <span className="text-sm font-bold text-white">{a.title || a.type || 'Alert'}</span>
                                            <p className="text-xs text-gray-400 mt-1">{a.description || a.message || '—'}</p>
                                        </div>
                                        <div className="text-right shrink-0 ml-4">
                                            {a.timestamp && <div className="text-[10px] text-gray-600">{a.timestamp}</div>}
                                            {a.amount && <div className="text-xs text-[#6FFAFF] font-mono">₹{Number(a.amount).toLocaleString('en-IN')}</div>}
                                        </div>
                                    </div>
                                </motion.div>
                            ))}
                        </div>
                    </motion.div>
                )}
            </AnimatePresence>
        </div>
    );
}
