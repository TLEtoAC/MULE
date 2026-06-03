import React, { useState, useEffect, useCallback } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { alerts as alertsApi } from '../../lib/api';

const SEVERITY = {
    critical: { badge: 'bg-red-500/20 text-red-400 border-red-500/40', dot: 'bg-red-500' },
    high: { badge: 'bg-orange-500/20 text-orange-400 border-orange-500/40', dot: 'bg-orange-500' },
    medium: { badge: 'bg-yellow-500/20 text-yellow-400 border-yellow-500/40', dot: 'bg-yellow-500' },
    low: { badge: 'bg-green-500/20 text-green-400 border-green-500/40', dot: 'bg-green-500' },
};

const STATUS_BADGE = {
    new: 'bg-cyan-500/20 text-cyan-400 border-cyan-500/40',
    acknowledged: 'bg-blue-500/20 text-blue-400 border-blue-500/40',
    escalated: 'bg-red-500/20 text-red-400 border-red-500/40',
    dismissed: 'bg-gray-500/20 text-gray-400 border-gray-500/40',
};

export default function AlertInbox() {
    const [alertList, setAlertList] = useState([]);
    const [counts, setCounts] = useState({});
    const [filter, setFilter] = useState('');
    const [sevFilter, setSevFilter] = useState('');
    const [selected, setSelected] = useState(null);
    const [noteText, setNoteText] = useState('');
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState('');

    const loadAlerts = useCallback(async () => {
        try {
            const params = {};
            if (filter) params.status = filter;
            if (sevFilter) params.severity = sevFilter;
            const data = await alertsApi.list(params);
            setAlertList(data.alerts || []);
            setCounts(data.counts || {});
        } catch (e) {
            setError(e.message);
        }
        setLoading(false);
    }, [filter, sevFilter]);

    useEffect(() => { loadAlerts(); }, [loadAlerts]);

    const handleAction = async (id, action) => {
        try {
            if (action === 'acknowledge') await alertsApi.acknowledge(id, 'analyst');
            else if (action === 'dismiss') await alertsApi.dismiss(id, 'analyst', noteText || undefined);
            else if (action === 'escalate') await alertsApi.escalate(id, 'analyst', noteText || undefined);
            setNoteText('');
            loadAlerts();
        } catch (e) {
            setError(e.message);
        }
    };

    const handleAddNote = async (id) => {
        if (!noteText.trim()) return;
        try {
            await alertsApi.addNote(id, 'analyst', noteText.trim());
            setNoteText('');
            loadAlerts();
        } catch (e) {
            setError(e.message);
        }
    };

    const selectedAlert = alertList.find(a => a.id === selected);

    return (
        <div className="min-h-screen pt-28 pb-20 px-4 md:px-8 max-w-7xl mx-auto">
            {/* Header */}
            <div className="mb-8">
                <div className="flex items-center gap-3 mb-2">
                    <div className="w-8 h-[2px] bg-[#6FFAFF]" />
                    <span className="text-[10px] uppercase tracking-[0.4em] text-[#6FFAFF]/70 font-[Inter]">Threat Response Center</span>
                </div>
                <h1 className="text-4xl md:text-5xl font-[Rajdhani] font-bold tracking-wider text-white">
                    ALERT <span className="text-[#6FFAFF]">MANAGEMENT</span>
                </h1>
            </div>

            {/* Count badges */}
            <div className="flex flex-wrap gap-3 mb-6">
                {[
                    { key: '', label: 'All', count: counts.total },
                    { key: 'new', label: 'New', count: counts.new },
                    { key: 'acknowledged', label: 'Acknowledged', count: counts.acknowledged },
                    { key: 'escalated', label: 'Escalated', count: counts.escalated },
                    { key: 'dismissed', label: 'Dismissed', count: counts.dismissed },
                ].map(f => (
                    <button key={f.key} onClick={() => setFilter(f.key)}
                        className={`px-4 py-2 rounded-full text-[10px] font-bold uppercase tracking-widest border transition-all ${filter === f.key ? 'bg-[#6FFAFF]/15 border-[#6FFAFF]/40 text-[#6FFAFF]' : 'border-white/10 text-gray-500 hover:text-white'}`}>
                        {f.label} {f.count != null && <span className="ml-1 text-[#6FFAFF]/60">{f.count}</span>}
                    </button>
                ))}
                <div className="ml-auto flex gap-2">
                    {['critical', 'high', 'medium', 'low'].map(s => (
                        <button key={s} onClick={() => setSevFilter(sevFilter === s ? '' : s)}
                            className={`px-3 py-1.5 rounded-full text-[9px] font-bold uppercase tracking-widest border transition-all ${sevFilter === s ? SEVERITY[s].badge : 'border-white/10 text-gray-600 hover:text-gray-400'}`}>
                            {s}
                        </button>
                    ))}
                </div>
            </div>

            {error && (
                <div className="p-3 rounded-xl border border-red-500/30 bg-red-500/10 mb-4">
                    <p className="text-red-400 text-sm font-mono">⚠ {error}</p>
                </div>
            )}

            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                {/* Alert list */}
                <div className="lg:col-span-1 rounded-2xl border border-white/10 bg-white/[0.02] p-4 max-h-[70vh] overflow-y-auto">
                    {loading ? (
                        <div className="flex justify-center py-12">
                            <div className="w-10 h-10 border-2 border-[#6FFAFF]/20 border-t-[#6FFAFF] rounded-full animate-spin" />
                        </div>
                    ) : alertList.length === 0 ? (
                        <div className="text-center py-12 text-gray-600 text-sm">No alerts match filters</div>
                    ) : (
                        <div className="space-y-1">
                            {alertList.map((a, i) => {
                                const sev = SEVERITY[a.severity] || SEVERITY.medium;
                                return (
                                    <motion.button key={a.id} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.02 }}
                                        onClick={() => setSelected(a.id)}
                                        className={`w-full text-left px-3 py-3 rounded-lg transition-all ${selected === a.id ? 'bg-[#6FFAFF]/10 border border-[#6FFAFF]/30' : 'hover:bg-white/5 border border-transparent'}`}>
                                        <div className="flex items-start gap-2">
                                            <div className={`w-2 h-2 rounded-full mt-1.5 shrink-0 ${sev.dot} ${a.status === 'new' ? 'animate-pulse' : ''}`} />
                                            <div className="flex-1 min-w-0">
                                                <div className="text-sm text-white truncate">{a.title}</div>
                                                <div className="flex gap-1.5 mt-1">
                                                    <span className={`text-[8px] px-1.5 py-0.5 rounded-full border ${sev.badge}`}>{a.severity}</span>
                                                    <span className={`text-[8px] px-1.5 py-0.5 rounded-full border ${STATUS_BADGE[a.status] || STATUS_BADGE.new}`}>{a.status}</span>
                                                </div>
                                            </div>
                                        </div>
                                    </motion.button>
                                );
                            })}
                        </div>
                    )}
                </div>

                {/* Alert detail */}
                <div className="lg:col-span-2 space-y-4">
                    <AnimatePresence mode="wait">
                        {selectedAlert ? (
                            <motion.div key={selectedAlert.id} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }}>
                                <div className="rounded-2xl border border-white/10 bg-white/[0.02] p-6">
                                    <div className="flex items-start justify-between mb-4">
                                        <div>
                                            <h3 className="text-lg font-bold font-[Rajdhani] text-white">{selectedAlert.title}</h3>
                                            <p className="text-xs text-gray-400 mt-1">{selectedAlert.description}</p>
                                        </div>
                                        <div className="flex gap-2 shrink-0">
                                            <span className={`text-[9px] px-2 py-0.5 rounded-full border font-bold uppercase ${SEVERITY[selectedAlert.severity]?.badge || ''}`}>
                                                {selectedAlert.severity}
                                            </span>
                                            <span className={`text-[9px] px-2 py-0.5 rounded-full border font-bold uppercase ${STATUS_BADGE[selectedAlert.status] || ''}`}>
                                                {selectedAlert.status}
                                            </span>
                                        </div>
                                    </div>

                                    <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-4">
                                        <div className="bg-black/30 rounded-xl px-3 py-2 border border-white/5">
                                            <div className="text-[8px] uppercase tracking-widest text-gray-500 mb-0.5">Account</div>
                                            <div className="text-sm font-mono text-[#6FFAFF]">{selectedAlert.account_id || '—'}</div>
                                        </div>
                                        <div className="bg-black/30 rounded-xl px-3 py-2 border border-white/5">
                                            <div className="text-[8px] uppercase tracking-widest text-gray-500 mb-0.5">Amount</div>
                                            <div className="text-sm font-[Rajdhani] font-bold text-white">{selectedAlert.amount ? '₹' + Number(selectedAlert.amount).toLocaleString('en-IN') : '—'}</div>
                                        </div>
                                        <div className="bg-black/30 rounded-xl px-3 py-2 border border-white/5">
                                            <div className="text-[8px] uppercase tracking-widest text-gray-500 mb-0.5">Type</div>
                                            <div className="text-sm text-white">{selectedAlert.type?.replace(/_/g, ' ')}</div>
                                        </div>
                                        <div className="bg-black/30 rounded-xl px-3 py-2 border border-white/5">
                                            <div className="text-[8px] uppercase tracking-widest text-gray-500 mb-0.5">Created</div>
                                            <div className="text-xs text-gray-400">{selectedAlert.created_at ? new Date(selectedAlert.created_at).toLocaleString() : '—'}</div>
                                        </div>
                                    </div>

                                    {/* Actions */}
                                    {selectedAlert.status === 'new' && (
                                        <div className="flex gap-2 mb-4">
                                            <button onClick={() => handleAction(selectedAlert.id, 'acknowledge')}
                                                className="px-4 py-2 rounded-lg bg-blue-500/10 border border-blue-500/30 text-blue-400 text-[10px] font-bold uppercase tracking-widest hover:bg-blue-500 hover:text-white transition-all">
                                                ✓ Acknowledge
                                            </button>
                                            <button onClick={() => handleAction(selectedAlert.id, 'escalate')}
                                                className="px-4 py-2 rounded-lg bg-red-500/10 border border-red-500/30 text-red-400 text-[10px] font-bold uppercase tracking-widest hover:bg-red-500 hover:text-white transition-all">
                                                ↑ Escalate
                                            </button>
                                            <button onClick={() => handleAction(selectedAlert.id, 'dismiss')}
                                                className="px-4 py-2 rounded-lg bg-gray-500/10 border border-gray-500/30 text-gray-400 text-[10px] font-bold uppercase tracking-widest hover:bg-gray-500 hover:text-white transition-all">
                                                ✕ Dismiss
                                            </button>
                                        </div>
                                    )}

                                    {/* Notes */}
                                    {selectedAlert.notes && selectedAlert.notes.length > 0 && (
                                        <div className="border-t border-white/5 pt-4 mt-4">
                                            <h4 className="text-[10px] uppercase tracking-widest text-gray-500 mb-2">Notes</h4>
                                            {selectedAlert.notes.map((n, i) => (
                                                <div key={i} className="text-xs text-gray-400 mb-2 pl-3 border-l-2 border-[#6FFAFF]/20">
                                                    <span className="text-[#6FFAFF]/60">{n.by}</span>: {n.text}
                                                    <span className="text-gray-600 ml-2">{new Date(n.at).toLocaleString()}</span>
                                                </div>
                                            ))}
                                        </div>
                                    )}

                                    {/* Add note */}
                                    <div className="flex gap-2 mt-4">
                                        <input value={noteText} onChange={e => setNoteText(e.target.value)}
                                            placeholder="Add a note..."
                                            className="flex-1 bg-black/40 border border-white/10 rounded-lg px-4 py-2 text-white placeholder-gray-600 text-xs focus:outline-none focus:border-[#6FFAFF]/60 transition-colors"
                                        />
                                        <button onClick={() => handleAddNote(selectedAlert.id)} disabled={!noteText.trim()}
                                            className="px-4 py-2 rounded-lg bg-[#6FFAFF]/10 border border-[#6FFAFF]/30 text-[#6FFAFF] text-[10px] font-bold uppercase tracking-widest hover:bg-[#6FFAFF] hover:text-black transition-all disabled:opacity-30">
                                            Add
                                        </button>
                                    </div>
                                </div>
                            </motion.div>
                        ) : (
                            <div className="rounded-2xl border border-white/10 bg-white/[0.02] p-6 flex items-center justify-center h-48 text-gray-600 text-sm">
                                Select an alert to view details
                            </div>
                        )}
                    </AnimatePresence>
                </div>
            </div>
        </div>
    );
}
