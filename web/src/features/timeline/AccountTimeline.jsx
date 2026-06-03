import React, { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { timeline as timelineApi } from '../../lib/api';

const SEVERITY_COLORS = {
    critical: { dot: 'bg-red-500', line: 'border-red-500/40', badge: 'bg-red-500/20 text-red-400 border-red-500/40' },
    high: { dot: 'bg-orange-500', line: 'border-orange-500/40', badge: 'bg-orange-500/20 text-orange-400 border-orange-500/40' },
    medium: { dot: 'bg-yellow-500', line: 'border-yellow-500/40', badge: 'bg-yellow-500/20 text-yellow-400 border-yellow-500/40' },
    low: { dot: 'bg-green-500', line: 'border-green-500/40', badge: 'bg-green-500/20 text-green-400 border-green-500/40' },
};

const TYPE_ICONS = {
    markov_classification: '🧠',
    transaction: '💸',
    chain_membership: '🔗',
    alert: '⚠️',
};

export default function AccountTimeline() {
    const [accountId, setAccountId] = useState('');
    const [data, setData] = useState(null);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState('');

    const loadTimeline = async () => {
        if (!accountId.trim()) return;
        setLoading(true);
        setError('');
        setData(null);
        try {
            const r = await timelineApi.get(accountId.trim());
            setData(r);
        } catch (e) {
            setError(e.message);
        }
        setLoading(false);
    };

    return (
        <div className="min-h-screen pt-28 pb-20 px-4 md:px-8 max-w-5xl mx-auto">
            {/* Header */}
            <div className="mb-8">
                <div className="flex items-center gap-3 mb-2">
                    <div className="w-8 h-[2px] bg-[#6FFAFF]" />
                    <span className="text-[10px] uppercase tracking-[0.4em] text-[#6FFAFF]/70 font-[Inter]">Risk Intelligence</span>
                </div>
                <h1 className="text-4xl md:text-5xl font-[Rajdhani] font-bold tracking-wider text-white">
                    ACCOUNT <span className="text-[#6FFAFF]">TIMELINE</span>
                </h1>
                <p className="text-sm text-gray-500 mt-2 max-w-xl">
                    Chronological risk profile for any account — transactions, anomaly scores, chain memberships, and alerts.
                </p>
            </div>

            {/* Search */}
            <div className="rounded-2xl border border-white/10 bg-white/[0.02] p-6 mb-8 backdrop-blur-sm">
                <label className="block text-[10px] uppercase tracking-[0.3em] text-[#6FFAFF]/60 mb-3">Account ID</label>
                <div className="flex flex-col sm:flex-row gap-3">
                    <input
                        value={accountId}
                        onChange={e => setAccountId(e.target.value)}
                        onKeyDown={e => e.key === 'Enter' && loadTimeline()}
                        placeholder="e.g. A4522"
                        className="flex-1 bg-black/40 border border-white/10 rounded-xl px-5 py-3 text-white placeholder-gray-600 text-sm font-mono focus:outline-none focus:border-[#6FFAFF]/60 transition-colors"
                    />
                    <button onClick={loadTimeline} disabled={loading || !accountId.trim()}
                        className="px-7 py-3 rounded-xl bg-[#6FFAFF]/10 border border-[#6FFAFF]/30 text-[#6FFAFF] text-xs font-bold uppercase tracking-widest hover:bg-[#6FFAFF] hover:text-black transition-all disabled:opacity-30">
                        {loading ? 'Loading...' : 'Load Timeline'}
                    </button>
                </div>
            </div>

            {error && (
                <div className="p-4 rounded-xl border border-red-500/30 bg-red-500/10 mb-6">
                    <p className="text-red-400 text-sm font-mono">⚠ {error}</p>
                </div>
            )}

            {loading && (
                <div className="flex flex-col items-center py-16 gap-4">
                    <div className="w-12 h-12 border-2 border-[#6FFAFF]/20 border-t-[#6FFAFF] rounded-full animate-spin" />
                    <p className="text-gray-500 text-xs">Building timeline for {accountId}...</p>
                </div>
            )}

            {/* Timeline */}
            <AnimatePresence>
                {data && !loading && (
                    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
                        <div className="flex items-center gap-3 mb-6">
                            <h2 className="text-xl font-[Rajdhani] font-bold text-white">
                                <span className="text-[#6FFAFF]">{data.account_id}</span>
                                <span className="text-sm text-gray-500 ml-3 font-normal">{data.total_events} events</span>
                            </h2>
                        </div>

                        {/* Markov states bar chart if available */}
                        {data.timeline.find(e => e.type === 'markov_classification')?.data?.states && (
                            <div className="rounded-2xl border border-white/10 bg-white/[0.02] p-6 mb-6">
                                <h3 className="text-[11px] font-bold uppercase tracking-[0.2em] text-[#6FFAFF] mb-4">Markov Steady State Distribution</h3>
                                <div className="grid grid-cols-5 gap-3">
                                    {Object.entries(data.timeline.find(e => e.type === 'markov_classification').data.states).map(([k, v]) => {
                                        const pct = (v * 100).toFixed(1);
                                        const label = k.replace('_', ': ').replace('S', 'State ');
                                        return (
                                            <div key={k} className="text-center">
                                                <div className="h-24 flex items-end justify-center mb-2">
                                                    <div className="w-full max-w-[40px] bg-[#6FFAFF]/30 rounded-t transition-all"
                                                        style={{ height: `${Math.max(pct, 3)}%` }} />
                                                </div>
                                                <div className="text-xs font-bold text-[#6FFAFF] font-[Rajdhani]">{pct}%</div>
                                                <div className="text-[8px] text-gray-500 uppercase tracking-widest mt-0.5">{label}</div>
                                            </div>
                                        );
                                    })}
                                </div>
                            </div>
                        )}

                        {/* Timeline entries */}
                        <div className="relative">
                            {/* Vertical line */}
                            <div className="absolute left-5 top-0 bottom-0 w-px bg-white/10" />

                            <div className="space-y-4">
                                {data.timeline.map((event, i) => {
                                    const sev = SEVERITY_COLORS[event.severity] || SEVERITY_COLORS.low;
                                    return (
                                        <motion.div
                                            key={i}
                                            initial={{ opacity: 0, x: -20 }}
                                            animate={{ opacity: 1, x: 0 }}
                                            transition={{ delay: i * 0.03 }}
                                            className="relative pl-12"
                                        >
                                            {/* Dot */}
                                            <div className={`absolute left-[14px] top-4 w-3 h-3 rounded-full ${sev.dot} ring-2 ring-black z-10`} />

                                            <div className={`rounded-xl border ${sev.line} bg-white/[0.02] p-4 hover:bg-white/[0.04] transition-colors`}>
                                                <div className="flex items-center gap-2 mb-1">
                                                    <span className="text-base">{TYPE_ICONS[event.type] || '📌'}</span>
                                                    <span className="text-sm font-bold text-white">{event.title}</span>
                                                    <span className={`text-[8px] px-2 py-0.5 rounded-full border font-bold uppercase ${sev.badge}`}>
                                                        {event.severity}
                                                    </span>
                                                    {event.timestamp && (
                                                        <span className="text-[10px] text-gray-600 ml-auto font-mono">
                                                            {new Date(event.timestamp).toLocaleString()}
                                                        </span>
                                                    )}
                                                </div>
                                                <p className="text-xs text-gray-400">{event.description}</p>

                                                {/* Data details */}
                                                {event.data && (
                                                    <div className="flex flex-wrap gap-2 mt-2">
                                                        {Object.entries(event.data).filter(([k, v]) => typeof v !== 'object').map(([k, v]) => (
                                                            <span key={k} className="text-[9px] px-2 py-0.5 bg-black/30 rounded border border-white/5 text-gray-400">
                                                                {k.replace(/_/g, ' ')}: <span className="text-white">{String(v)}</span>
                                                            </span>
                                                        ))}
                                                    </div>
                                                )}
                                            </div>
                                        </motion.div>
                                    );
                                })}
                            </div>
                        </div>

                        {data.timeline.length === 0 && (
                            <div className="text-center py-12 text-gray-600 text-sm">No events found for this account</div>
                        )}
                    </motion.div>
                )}
            </AnimatePresence>
        </div>
    );
}
