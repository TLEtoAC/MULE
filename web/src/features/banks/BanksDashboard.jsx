import React, { useState, useEffect, useCallback } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { banks as banksApi } from '../../lib/api';

/* ── Reusable themed components ─────────────────────────── */
function StatCard({ label, value, sub, accent }) {
    return (
        <div className="bg-black/40 rounded-xl px-4 py-3 border border-white/5 hover:border-[#6FFAFF]/20 transition-colors">
            <div className="text-[9px] uppercase tracking-[0.2em] text-gray-500 mb-1">{label}</div>
            <div className={`text-xl font-bold font-[Rajdhani] ${accent ? 'text-[#6FFAFF]' : 'text-white'}`}>{value}</div>
            {sub && <div className="text-[10px] text-gray-600 mt-0.5">{sub}</div>}
        </div>
    );
}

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

/* ── Main Component ─────────────────────────────────────── */
export default function BanksDashboard() {
    const [bankList, setBankList] = useState([]);
    const [selected, setSelected] = useState(null);
    const [summary, setSummary] = useState(null);
    const [exposure, setExposure] = useState(null);
    const [trend, setTrend] = useState(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState('');

    useEffect(() => {
        banksApi.list()
            .then(data => {
                const banks = data.banks || [];
                setBankList(banks);
                if (banks.length > 0) {
                    const first = banks[0];
                    setSelected(typeof first === 'string' ? first : (first.name || first.id));
                }
                setLoading(false);
            })
            .catch(e => { setError(e.message); setLoading(false); });
    }, []);

    const loadBankData = useCallback(async (name) => {
        setLoading(true);
        setError('');
        try {
            const [s, e, t] = await Promise.all([
                banksApi.summary(name),
                banksApi.exposure(name),
                banksApi.trend(name),
            ]);
            setSummary(s);
            setExposure(e);
            setTrend(t);
        } catch (err) {
            setError(err.message);
        }
        setLoading(false);
    }, []);

    useEffect(() => {
        if (selected) loadBankData(selected);
    }, [selected, loadBankData]);

    return (
        <div className="min-h-screen pt-28 pb-20 px-4 md:px-8 max-w-7xl mx-auto">
            <SectionHeader tag="Bank Intelligence Layer" title="BANK" highlight="DASHBOARD" />

            {/* Bank Selector */}
            <div className="flex flex-wrap gap-2 mb-8">
                {bankList.map(bank => {
                    const bankId = typeof bank === 'string' ? bank : (bank.name || bank.id);
                    const bankName = typeof bank === 'string' ? bank : (bank.name || bank.id);
                    return (
                        <button
                            key={bankId}
                            onClick={() => setSelected(bankId)}
                            className={`px-5 py-2 rounded-full text-xs font-bold uppercase tracking-widest border transition-all ${selected === bankId
                                ? 'bg-[#6FFAFF] text-black border-[#6FFAFF]'
                                : 'bg-black/40 text-gray-400 border-white/10 hover:border-[#6FFAFF]/40 hover:text-white'
                                }`}
                        >
                            {bankName}
                        </button>
                    );
                })}
            </div>

            {error && (
                <div className="p-4 rounded-xl border border-red-500/30 bg-red-500/10 mb-6">
                    <p className="text-red-400 text-sm font-mono">⚠ {error}</p>
                </div>
            )}

            <AnimatePresence mode="wait">
                {loading ? (
                    <motion.div key="loading" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="flex justify-center py-20">
                        <div className="w-12 h-12 border-2 border-[#6FFAFF]/20 border-t-[#6FFAFF] rounded-full animate-spin" />
                    </motion.div>
                ) : summary && (
                    <motion.div key={selected} initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -10 }} transition={{ duration: 0.4 }}>

                        {/* Summary Stats */}
                        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-8">
                            <StatCard label="Total Accounts" value={summary.total_accounts?.toLocaleString() || '—'} accent />
                            <StatCard label="Flagged Mules" value={summary.flagged_accounts?.toLocaleString() || '—'} />
                            <StatCard label="Suspicious Volume" value={summary.suspicious_volume ? '₹' + Number(summary.suspicious_volume).toLocaleString('en-IN', { maximumFractionDigits: 0 }) : '—'} />
                            <StatCard label="Compliance Score" value={summary.compliance_score ? (summary.compliance_score * 100).toFixed(1) + '%' : '—'} accent />
                        </div>

                        {/* Exposure Section */}
                        {exposure && (
                            <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mb-8">
                                {/* Entry / Exit roles */}
                                <div className="rounded-2xl border border-white/10 bg-white/[0.02] p-6">
                                    <h3 className="text-[11px] font-bold uppercase tracking-[0.2em] text-[#6FFAFF] mb-4">Chain Roles</h3>
                                    <div className="grid grid-cols-2 gap-4">
                                        <StatCard label="Entry Points" value={exposure.entry_count ?? '—'} />
                                        <StatCard label="Exit Points" value={exposure.exit_count ?? '—'} />
                                    </div>
                                </div>

                                {/* Top risky branches */}
                                <div className="rounded-2xl border border-white/10 bg-white/[0.02] p-6">
                                    <h3 className="text-[11px] font-bold uppercase tracking-[0.2em] text-[#6FFAFF] mb-4">Top Risky Branches</h3>
                                    <div className="space-y-2">
                                        {(exposure.risky_branches || []).slice(0, 5).map((b, i) => (
                                            <div key={i} className="flex items-center justify-between py-2 border-b border-white/5 last:border-0">
                                                <span className="text-sm text-gray-300">{b.branch || b.name || b}</span>
                                                <span className="text-xs font-mono text-[#6FFAFF]">{b.count || b.flagged || '—'}</span>
                                            </div>
                                        ))}
                                        {(!exposure.risky_branches || exposure.risky_branches.length === 0) && (
                                            <p className="text-xs text-gray-600">No risky branches detected</p>
                                        )}
                                    </div>
                                </div>
                            </div>
                        )}

                        {/* Counterpart banks */}
                        {exposure?.counterpart_banks && (
                            <div className="rounded-2xl border border-white/10 bg-white/[0.02] p-6 mb-8">
                                <h3 className="text-[11px] font-bold uppercase tracking-[0.2em] text-[#6FFAFF] mb-4">Frequent Counterpart Banks</h3>
                                <div className="flex flex-wrap gap-2">
                                    {exposure.counterpart_banks.slice(0, 8).map((cb, i) => (
                                        <div key={i} className="px-4 py-2 rounded-xl bg-black/30 border border-white/5 text-sm">
                                            <span className="text-white">{cb.bank || cb.name || cb}</span>
                                            {cb.count && <span className="text-[#6FFAFF] ml-2 text-xs">{cb.count} txns</span>}
                                        </div>
                                    ))}
                                </div>
                            </div>
                        )}

                        {/* Trend sparkline (text representation) */}
                        {trend?.data && (
                            <div className="rounded-2xl border border-white/10 bg-white/[0.02] p-6">
                                <h3 className="text-[11px] font-bold uppercase tracking-[0.2em] text-[#6FFAFF] mb-4">Flagged Activity Trend</h3>
                                <div className="flex items-end gap-1 h-24">
                                    {(Array.isArray(trend.data) ? trend.data : []).map((val, i) => {
                                        const max = Math.max(...trend.data, 1);
                                        const h = (val / max) * 100;
                                        return (
                                            <div key={i} className="flex-1 flex flex-col items-center justify-end">
                                                <div
                                                    className="w-full bg-[#6FFAFF]/30 hover:bg-[#6FFAFF]/60 transition-colors rounded-t"
                                                    style={{ height: `${Math.max(h, 2)}%` }}
                                                    title={`${val}`}
                                                />
                                            </div>
                                        );
                                    })}
                                </div>
                                {trend.labels && (
                                    <div className="flex gap-1 mt-2">
                                        {trend.labels.map((l, i) => (
                                            <div key={i} className="flex-1 text-center text-[8px] text-gray-600 truncate">{l}</div>
                                        ))}
                                    </div>
                                )}
                            </div>
                        )}
                    </motion.div>
                )}
            </AnimatePresence>
        </div>
    );
}
