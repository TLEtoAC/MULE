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

export default function UserPortal({ isNested = false }) {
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

    const transactionPresets = [
        {
            name: 'Normal Personal Transfer',
            sender: 'SBI26130792', // Clean
            receiver: 'SBI82659473', // Clean
            amount: '15000',
            type: 'transfer',
            description: 'Low-value transfer between clear accounts',
            tag: 'Low Risk',
            color: 'emerald'
        },
        {
            name: 'High-Value Threshold Warning',
            sender: 'SBI26130792', // Clean
            receiver: 'SBI82659473', // Clean
            amount: '950000', // Close to 10L CTR
            type: 'transfer',
            description: 'Triggers Cash Transaction Report alert',
            tag: 'High Risk CTR',
            color: 'orange'
        },
        {
            name: 'Flagged Suspected Mule Inflow',
            sender: 'SBI64202531', // Flagged
            receiver: 'SBI26130792', // Clean
            amount: '85000',
            type: 'transfer',
            description: 'Sender matches suspected mule node',
            tag: 'Critical Alert',
            color: 'red'
        }
    ];

    useEffect(() => {
        userApi.alerts()
            .then(data => setAlerts(data.alerts || data || []))
            .catch(() => {});
    }, []);

    const applyPreset = (p) => {
        setSender(p.sender);
        setReceiver(p.receiver);
        setAmount(p.amount);
        setTxType(p.type);
    };

    const handleScan = async (sVal, rVal, aVal, tVal) => {
        const activeSender = sVal || sender;
        const activeReceiver = rVal || receiver;
        const activeAmount = aVal || amount;
        const activeType = tVal || txType;

        if (!activeSender.trim() || !activeReceiver.trim() || !activeAmount) return;
        setScanLoading(true);
        setScanResult(null);
        setError('');
        try {
            const rawResult = await userApi.scanTransaction({
                sender: activeSender.trim(),
                receiver: activeReceiver.trim(),
                amount: parseFloat(activeAmount),
                type: activeType,
                account: activeSender.trim(), // compatible with server.py
                txType: activeType          // compatible with server.py
            });

            // Normalize payload to handle both mock_endpoints.py and server.py
            const normalized = {
                is_suspicious: rawResult.is_suspicious ?? (rawResult.riskLevel === 'high' || rawResult.riskLevel === 'critical'),
                risk_level: rawResult.risk_level ?? rawResult.riskLevel ?? 'low',
                risk_score: rawResult.risk_score ?? (rawResult.riskLevel === 'critical' ? 0.95 : rawResult.riskLevel === 'high' ? 0.85 : rawResult.riskLevel === 'medium' ? 0.5 : 0.1),
                flags: rawResult.flags ?? rawResult.patterns ?? [],
                recommendation: rawResult.recommendation ?? (rawResult.is_suspicious ? 'Suspect money layering transfer detected' : 'Transaction appears normal.')
            };

            setScanResult(normalized);
        } catch (e) {
            setError(e.message);
        }
        setScanLoading(false);
    };

    const content = (
        <>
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
                    <motion.div key="scan" initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
                        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                            {/* Input Form Column */}
                            <div className="lg:col-span-2 space-y-6">
                                <div className="rounded-2xl border border-white/10 bg-white/[0.02] p-6 backdrop-blur-sm">
                                    <label className="block text-[10px] uppercase tracking-[0.3em] text-[#6FFAFF]/60 mb-4 font-bold">Transaction Parameters</label>
                                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 mb-4">
                                        <div>
                                            <label className="block text-[9px] uppercase tracking-widest text-gray-500 mb-1 font-bold">Sender Account</label>
                                            <input value={sender} onChange={e => setSender(e.target.value)} placeholder="e.g. SBI64202531"
                                                className="w-full bg-black/40 border border-white/10 rounded-xl px-4 py-3 text-white placeholder-gray-600 text-sm font-mono focus:outline-none focus:border-[#6FFAFF]/60 transition-colors" />
                                        </div>
                                        <div>
                                            <label className="block text-[9px] uppercase tracking-widest text-gray-500 mb-1 font-bold">Receiver Account</label>
                                            <input value={receiver} onChange={e => setReceiver(e.target.value)} placeholder="e.g. SBI26130792"
                                                className="w-full bg-black/40 border border-white/10 rounded-xl px-4 py-3 text-white placeholder-gray-600 text-sm font-mono focus:outline-none focus:border-[#6FFAFF]/60 transition-colors" />
                                        </div>
                                        <div>
                                            <label className="block text-[9px] uppercase tracking-widest text-gray-500 mb-1 font-bold">Amount (₹)</label>
                                            <input type="number" value={amount} onChange={e => setAmount(e.target.value)} placeholder="50000"
                                                className="w-full bg-black/40 border border-white/10 rounded-xl px-4 py-3 text-white placeholder-gray-600 text-sm font-mono focus:outline-none focus:border-[#6FFAFF]/60 transition-colors" />
                                        </div>
                                        <div>
                                            <label className="block text-[9px] uppercase tracking-widest text-gray-500 mb-1 font-bold">Transfer Mode</label>
                                            <select value={txType} onChange={e => setTxType(e.target.value)}
                                                className="w-full bg-black/40 border border-white/10 rounded-xl px-4 py-3 text-white text-sm focus:outline-none focus:border-[#6FFAFF]/60 transition-colors appearance-none cursor-pointer">
                                                <option value="transfer">Transfer</option>
                                                <option value="withdrawal">Withdrawal</option>
                                                <option value="deposit">Deposit</option>
                                            </select>
                                        </div>
                                    </div>
                                    <button onClick={() => handleScan()} disabled={scanLoading || !sender.trim() || !receiver.trim() || !amount}
                                        className="w-full py-4 rounded-xl bg-[#6FFAFF]/10 border border-[#6FFAFF]/30 text-[#6FFAFF] text-xs font-bold uppercase tracking-widest hover:bg-[#6FFAFF] hover:text-black transition-all disabled:opacity-30 flex justify-center items-center gap-2">
                                        {scanLoading ? 'Scanning ledger anomalies...' : 'Analyze Transaction Safety'}
                                    </button>
                                </div>

                                {scanResult && (
                                    <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }}
                                        className={`rounded-2xl border p-6 ${scanResult.is_suspicious
                                            ? 'border-red-500/30 bg-red-500/[0.03]'
                                            : 'border-green-500/30 bg-green-500/[0.03]'
                                            }`}>
                                        <div className="flex items-center gap-3 mb-4">
                                            <span className="text-2xl">{scanResult.is_suspicious ? '⚠️' : '✅'}</span>
                                            <div>
                                                <h3 className="text-lg font-bold font-[Rajdhani] text-white tracking-wider">
                                                    {scanResult.is_suspicious ? 'SUSPICIOUS TRANSACTION DETECTED' : 'TRANSACTION APPEARS SAFE'}
                                                </h3>
                                                {scanResult.risk_score != null && (
                                                    <span className="text-xs text-gray-400">Risk Score: {(scanResult.risk_score * 100).toFixed(1)}%</span>
                                                )}
                                            </div>
                                        </div>

                                        <div className="grid grid-cols-2 md:grid-cols-3 gap-3 mb-4">
                                            <div className="bg-black/30 rounded-xl px-3 py-2 border border-white/5">
                                                <div className="text-[8px] uppercase tracking-widest text-gray-500 mb-0.5">Risk Level</div>
                                                <div className="text-sm font-[Rajdhani] font-bold uppercase" style={{ color: scanResult.is_suspicious ? '#ef4444' : '#22c55e' }}>{scanResult.risk_level}</div>
                                            </div>
                                            <div className="bg-black/30 rounded-xl px-3 py-2 border border-white/5">
                                                <div className="text-[8px] uppercase tracking-widest text-gray-500 mb-0.5">CTR Reporting Required</div>
                                                <div className="text-sm font-[Rajdhani] font-bold text-white">{scanResult.is_suspicious && scanResult.risk_level !== 'medium' ? 'Yes' : 'No'}</div>
                                            </div>
                                            <div className="bg-black/30 rounded-xl px-3 py-2 border border-white/5">
                                                <div className="text-[8px] uppercase tracking-widest text-gray-500 mb-0.5">PMLA Compliance</div>
                                                <div className="text-sm font-[Rajdhani] font-bold text-white">{scanResult.is_suspicious ? 'Review Required' : 'Compliant'}</div>
                                            </div>
                                        </div>

                                        {scanResult.recommendation && (
                                            <div className="bg-black/40 p-4 rounded-xl border border-white/5 mb-4 text-xs text-gray-300 leading-relaxed font-mono">
                                                <span className="text-gray-500 block uppercase text-[8px] tracking-widest mb-1">Recommendation</span>
                                                {scanResult.recommendation}
                                            </div>
                                        )}

                                        {scanResult.flags && scanResult.flags.length > 0 && (
                                            <div className="space-y-1">
                                                <h4 className="text-[10px] uppercase tracking-widest text-red-400 font-bold">Risk Patterns Triggered</h4>
                                                {scanResult.flags.map((f, i) => (
                                                    <div key={i} className="text-xs text-gray-400 flex items-center gap-2">
                                                        <span className="text-red-400 font-bold">▸</span> {f}
                                                    </div>
                                                ))}
                                            </div>
                                        )}
                                    </motion.div>
                                )}
                            </div>

                            {/* Presets Column */}
                            <div className="lg:col-span-1 rounded-2xl border border-white/10 bg-white/[0.01] p-6 h-fit space-y-4">
                                <div>
                                    <h3 className="text-xs uppercase tracking-widest text-[#6FFAFF] font-bold mb-2">Transaction Presets</h3>
                                    <p className="text-[11px] text-gray-500 leading-relaxed">Select a scenario matching records inside the database to simulate risk scoring & anomaly checks:</p>
                                </div>
                                <div className="space-y-3">
                                    {transactionPresets.map((p, idx) => (
                                        <button key={idx} onClick={() => { applyPreset(p); handleScan(p.sender, p.receiver, p.amount, p.type); }}
                                            className="w-full text-left p-4 rounded-xl border border-white/5 bg-black/20 hover:border-white/15 transition-all space-y-2">
                                            <div className="flex justify-between items-start">
                                                <span className="text-xs font-bold text-white leading-tight">{p.name}</span>
                                            </div>
                                            <div className="text-[9px] text-gray-400 font-mono space-y-0.5">
                                                <div>From: {p.sender}</div>
                                                <div>To: {p.receiver}</div>
                                                <div>Amount: ₹{Number(p.amount).toLocaleString('en-IN')}</div>
                                            </div>
                                            <div className="flex justify-between items-center pt-1">
                                                <span className="text-[10px] text-gray-500 italic truncate max-w-[120px]">{p.description}</span>
                                                <span className={`text-[8px] px-2 py-0.5 rounded-full bg-${p.color}-500/20 text-${p.color}-400 border border-${p.color}-500/30 uppercase font-bold`}>{p.tag}</span>
                                            </div>
                                        </button>
                                    ))}
                                </div>
                            </div>
                        </div>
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
        </>
    );

    if (isNested) {
        return <div className="max-w-5xl mx-auto">{content}</div>;
    }

    return (
        <div className="min-h-screen pt-28 pb-20 px-4 md:px-8 max-w-5xl mx-auto">
            <SectionHeader tag="Real-Time Transaction Safety" title="USER" highlight="PORTAL" />
            {content}
        </div>
    );
}
