import React, { useState, useEffect, useCallback } from 'react';
import { motion } from 'framer-motion';
import { audit as auditApi } from '../../lib/api';

const ACTION_ICONS = {
    login: '🔑', logout: '🚪', alert_acknowledged: '✓', alert_dismissed: '✕',
    alert_escalated: '↑', sar_exported: '📄', account_timeline_viewed: '📊',
};

const ACTION_COLORS = {
    login: 'text-green-400', logout: 'text-gray-400', alert_acknowledged: 'text-blue-400',
    alert_dismissed: 'text-gray-400', alert_escalated: 'text-red-400',
    sar_exported: 'text-purple-400', account_timeline_viewed: 'text-cyan-400',
};

export default function AuditTrail() {
    const [logs, setLogs] = useState([]);
    const [total, setTotal] = useState(0);
    const [actionFilter, setActionFilter] = useState('');
    const [userFilter, setUserFilter] = useState('');
    const [loading, setLoading] = useState(true);

    const load = useCallback(async () => {
        setLoading(true);
        try {
            const params = {};
            if (actionFilter) params.action = actionFilter;
            if (userFilter) params.user = userFilter;
            const data = await auditApi.logs(params);
            setLogs(data.logs || []);
            setTotal(data.total || 0);
        } catch { }
        setLoading(false);
    }, [actionFilter, userFilter]);

    useEffect(() => { load(); }, [load]);

    // Auto-refresh every 10s
    useEffect(() => {
        const iv = setInterval(load, 10000);
        return () => clearInterval(iv);
    }, [load]);

    return (
        <div className="min-h-screen pt-28 pb-20 px-4 md:px-8 max-w-6xl mx-auto">
            {/* Header */}
            <div className="mb-8">
                <div className="flex items-center gap-3 mb-2">
                    <div className="w-8 h-[2px] bg-[#6FFAFF]" />
                    <span className="text-[10px] uppercase tracking-[0.4em] text-[#6FFAFF]/70 font-[Inter]">System Governance</span>
                </div>
                <h1 className="text-4xl md:text-5xl font-[Rajdhani] font-bold tracking-wider text-white">
                    AUDIT <span className="text-[#6FFAFF]">TRAIL</span>
                </h1>
                <p className="text-sm text-gray-500 mt-2">
                    Real-time log of all system actions. Auto-refreshes every 10 seconds.
                    <span className="text-[#6FFAFF]/50 ml-2">{total} total entries</span>
                </p>
            </div>

            {/* Filters */}
            <div className="flex flex-wrap gap-3 mb-6">
                <input value={actionFilter} onChange={e => setActionFilter(e.target.value)}
                    placeholder="Filter by action..."
                    className="bg-black/40 border border-white/10 rounded-lg px-4 py-2 text-white placeholder-gray-600 text-xs focus:outline-none focus:border-[#6FFAFF]/60 transition-colors w-48"
                />
                <input value={userFilter} onChange={e => setUserFilter(e.target.value)}
                    placeholder="Filter by user..."
                    className="bg-black/40 border border-white/10 rounded-lg px-4 py-2 text-white placeholder-gray-600 text-xs focus:outline-none focus:border-[#6FFAFF]/60 transition-colors w-48"
                />
                <button onClick={load}
                    className="px-4 py-2 rounded-lg bg-[#6FFAFF]/10 border border-[#6FFAFF]/30 text-[#6FFAFF] text-[10px] font-bold uppercase tracking-widest hover:bg-[#6FFAFF] hover:text-black transition-all">
                    Refresh
                </button>
                <div className="ml-auto flex items-center gap-2">
                    <div className="w-2 h-2 rounded-full bg-green-500 animate-pulse" />
                    <span className="text-[10px] text-gray-500">LIVE</span>
                </div>
            </div>

            {/* Log table */}
            <div className="rounded-2xl border border-white/10 bg-white/[0.02] overflow-hidden">
                {loading && logs.length === 0 ? (
                    <div className="flex justify-center py-16">
                        <div className="w-10 h-10 border-2 border-[#6FFAFF]/20 border-t-[#6FFAFF] rounded-full animate-spin" />
                    </div>
                ) : (
                    <div className="overflow-x-auto">
                        <table className="w-full text-sm">
                            <thead>
                                <tr className="border-b border-white/10">
                                    {['', 'Timestamp', 'Action', 'User', 'Details'].map(h => (
                                        <th key={h} className="px-4 py-3 text-left text-[9px] uppercase tracking-widest text-[#6FFAFF]/60 font-bold">{h}</th>
                                    ))}
                                </tr>
                            </thead>
                            <tbody>
                                {logs.map((log, i) => (
                                    <motion.tr key={log.id + i} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: i * 0.01 }}
                                        className="border-b border-white/5 hover:bg-white/[0.02] transition-colors">
                                        <td className="px-4 py-3 text-center text-sm">{ACTION_ICONS[log.action] || '•'}</td>
                                        <td className="px-4 py-3 text-xs text-gray-400 font-mono whitespace-nowrap">
                                            {new Date(log.timestamp).toLocaleString()}
                                        </td>
                                        <td className="px-4 py-3">
                                            <span className={`text-xs font-bold ${ACTION_COLORS[log.action] || 'text-gray-400'}`}>
                                                {log.action.replace(/_/g, ' ')}
                                            </span>
                                        </td>
                                        <td className="px-4 py-3 text-xs text-gray-300">{log.user}</td>
                                        <td className="px-4 py-3 text-xs text-gray-500 max-w-[200px] truncate">
                                            {Object.entries(log.details || {}).map(([k, v]) => `${k}: ${v}`).join(', ') || '—'}
                                        </td>
                                    </motion.tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                )}

                {logs.length === 0 && !loading && (
                    <div className="text-center py-12 text-gray-600 text-sm">No audit logs recorded yet</div>
                )}
            </div>
        </div>
    );
}
