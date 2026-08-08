import React, { useState, useEffect, useCallback } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
    auditChain, blacklistChain, cryptoChain,
    recordAuditAction, verifyAuditChain,
    broadcastMuleAccount, checkBlacklistStatus,
    trackCryptoTransaction, getCryptoTransactions,
    getAllChainStats, seedDemoData
} from '../../lib/blockchain';

const TABS = [
    { id: 'overview', label: 'Chain Overview' },
    { id: 'audit', label: 'Immutable Audit Ledger' },
    { id: 'blacklist', label: 'Mule Blacklist Consortium' },
    { id: 'crypto', label: 'Crypto On/Off-Ramp' },
];

// ── Shared Sub-components ──────────────────────────────────────────────

function StatCard({ label, value, sub, color = '#6FFAFF', icon }) {
    return (
        <div className="rounded-2xl border border-white/10 bg-white/[0.02] p-5 relative overflow-hidden group hover:border-white/20 transition-all">
            <div className="absolute top-0 left-0 right-0 h-[2px] bg-gradient-to-r from-transparent via-current to-transparent opacity-30" style={{ color }} />
            <div className="text-[9px] uppercase tracking-[0.4em] text-gray-500 font-bold mb-2">{label}</div>
            <div className="text-3xl font-bold font-mono" style={{ color }}>{value}</div>
            {sub && <div className="text-[10px] text-gray-500 mt-1 font-mono">{sub}</div>}
            {icon && <div className="absolute top-4 right-4 text-2xl opacity-20">{icon}</div>}
        </div>
    );
}

function BlockRow({ block, index }) {
    const [expanded, setExpanded] = useState(false);
    const isGenesis = block.data?.type === 'GENESIS';
    return (
        <motion.div
            initial={{ opacity: 0, x: -10 }} animate={{ opacity: 1, x: 0 }}
            transition={{ delay: index * 0.03 }}
            className="border border-white/5 rounded-xl bg-black/30 hover:border-white/15 transition-all"
        >
            <button onClick={() => setExpanded(!expanded)} className="w-full text-left p-4 flex items-center gap-4 cursor-pointer">
                <div className={`w-8 h-8 rounded-lg flex items-center justify-center text-xs font-bold font-mono shrink-0 ${isGenesis ? 'bg-purple-500/20 text-purple-400 border border-purple-500/30' : 'bg-[#6FFAFF]/10 text-[#6FFAFF] border border-[#6FFAFF]/20'}`}>
                    #{block.index}
                </div>
                <div className="flex-1 min-w-0">
                    <div className="text-xs font-bold text-white truncate">
                        {isGenesis ? 'GENESIS BLOCK' : block.data?.type || 'DATA'}
                    </div>
                    <div className="text-[9px] text-gray-500 font-mono truncate">{block.hash}</div>
                </div>
                <div className="text-[9px] text-gray-500 font-mono shrink-0 hidden sm:block">
                    {new Date(block.timestamp).toLocaleString()}
                </div>
                <span className="text-gray-500 text-xs">{expanded ? '▲' : '▼'}</span>
            </button>
            <AnimatePresence>
                {expanded && (
                    <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: 'auto', opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="overflow-hidden">
                        <div className="px-4 pb-4 space-y-2 border-t border-white/5 pt-3">
                            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-[10px] font-mono">
                                <div><span className="text-gray-500">Hash:</span> <span className="text-[#6FFAFF] break-all">{block.hash}</span></div>
                                <div><span className="text-gray-500">Prev:</span> <span className="text-gray-400 break-all">{block.previousHash}</span></div>
                                <div><span className="text-gray-500">Nonce:</span> <span className="text-white">{block.nonce}</span></div>
                                <div><span className="text-gray-500">Time:</span> <span className="text-white">{block.timestamp}</span></div>
                            </div>
                            <div className="p-3 rounded-lg bg-black/40 border border-white/5">
                                <div className="text-[9px] text-gray-500 uppercase tracking-widest mb-1">Block Data</div>
                                <pre className="text-[10px] text-gray-300 whitespace-pre-wrap break-all font-mono max-h-40 overflow-y-auto">
                                    {JSON.stringify(block.data, null, 2)}
                                </pre>
                            </div>
                        </div>
                    </motion.div>
                )}
            </AnimatePresence>
        </motion.div>
    );
}

// ── Main Component ─────────────────────────────────────────────────────

export default function BlockchainDashboard() {
    const [activeTab, setActiveTab] = useState('overview');
    const [stats, setStats] = useState(null);
    const [loading, setLoading] = useState(true);
    const [verifyResult, setVerifyResult] = useState(null);
    const [seeding, setSeeding] = useState(false);

    // Audit state
    const [auditBlocks, setAuditBlocks] = useState([]);
    // Blacklist state
    const [blacklistBlocks, setBlacklistBlocks] = useState([]);
    const [checkAccountId, setCheckAccountId] = useState('');
    const [checkResult, setCheckResult] = useState(null);
    // Crypto state
    const [cryptoTxs, setCryptoTxs] = useState([]);
    const [cryptoBlocks, setCryptoBlocks] = useState([]);

    const loadAll = useCallback(async () => {
        setLoading(true);
        try {
            const s = await getAllChainStats();
            setStats(s);
            await auditChain.init();
            setAuditBlocks(auditChain.getChain());
            await blacklistChain.init();
            setBlacklistBlocks(blacklistChain.getChain());
            const txs = await getCryptoTransactions();
            setCryptoTxs(txs);
            await cryptoChain.init();
            setCryptoBlocks(cryptoChain.getChain());
        } catch (e) { console.error(e); }
        setLoading(false);
    }, []);

    useEffect(() => { loadAll(); }, [loadAll]);

    const handleSeed = async () => {
        setSeeding(true);
        await seedDemoData();
        await loadAll();
        setSeeding(false);
    };

    const handleVerify = async () => {
        const result = await verifyAuditChain();
        setVerifyResult(result);
        setTimeout(() => setVerifyResult(null), 8000);
    };

    const handleCheckBlacklist = async () => {
        if (!checkAccountId.trim()) return;
        const r = await checkBlacklistStatus(checkAccountId.trim());
        setCheckResult(r);
    };

    const totalBlocks = stats ? (stats.audit.blocks + stats.blacklist.blocks + stats.crypto.blocks) : 0;
    const blacklistEntries = blacklistBlocks.filter(b => b.data?.type === 'MULE_BLACKLIST_ENTRY');
    const flaggedCrypto = cryptoTxs.filter(t => t.flagged);

    return (
        <div className="min-h-screen pt-28 pb-20 px-4 md:px-8 max-w-7xl mx-auto">
            {/* Header */}
            <div className="mb-8">
                <div className="flex items-center gap-3 mb-2">
                    <div className="w-8 h-[2px] bg-[#A78BFA]" />
                    <span className="text-[10px] uppercase tracking-[0.4em] text-[#A78BFA]/70 font-[Inter]">Distributed Ledger Technology</span>
                </div>
                <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
                    <div>
                        <h1 className="text-4xl md:text-5xl font-[Rajdhani] font-bold tracking-wider text-white">
                            BLOCKCHAIN <span className="text-[#A78BFA]">INTEGRITY</span>
                        </h1>
                        <p className="text-sm text-gray-500 mt-1">Immutable forensic ledger, consortium mule blacklist & crypto asset tracking.</p>
                    </div>
                    <div className="flex gap-2">
                        <button onClick={handleSeed} disabled={seeding}
                            className="px-4 py-2 rounded-xl bg-[#A78BFA]/10 border border-[#A78BFA]/30 text-[#A78BFA] text-[10px] font-bold uppercase tracking-widest hover:bg-[#A78BFA] hover:text-black transition-all disabled:opacity-40">
                            {seeding ? 'Seeding...' : '⛓ Seed Demo Data'}
                        </button>
                        <button onClick={handleVerify}
                            className="px-4 py-2 rounded-xl bg-green-500/10 border border-green-500/30 text-green-400 text-[10px] font-bold uppercase tracking-widest hover:bg-green-500 hover:text-black transition-all">
                            ✓ Verify Chain
                        </button>
                    </div>
                </div>
            </div>

            {/* Verify Result Banner */}
            <AnimatePresence>
                {verifyResult && (
                    <motion.div initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -10 }}
                        className={`mb-6 p-4 rounded-xl border ${verifyResult.valid ? 'border-green-500/30 bg-green-500/10' : 'border-red-500/30 bg-red-500/10'}`}>
                        <p className={`text-sm font-bold font-mono ${verifyResult.valid ? 'text-green-400' : 'text-red-400'}`}>
                            {verifyResult.valid ? `✓ AUDIT CHAIN VERIFIED — ${verifyResult.blocks} blocks, zero tampering detected.` : `✗ CHAIN BROKEN at block #${verifyResult.brokenAt}: ${verifyResult.reason}`}
                        </p>
                    </motion.div>
                )}
            </AnimatePresence>

            {/* Tabs */}
            <div className="flex gap-1 bg-black/30 rounded-full p-1 border border-white/5 w-fit mb-8 flex-wrap">
                {TABS.map(t => (
                    <button key={t.id} onClick={() => setActiveTab(t.id)}
                        className={`px-5 py-2.5 rounded-full text-xs font-bold uppercase tracking-widest transition-all ${activeTab === t.id ? 'bg-[#A78BFA] text-black' : 'text-gray-400 hover:text-white'}`}>
                        {t.label}
                    </button>
                ))}
            </div>

            {loading ? (
                <div className="flex justify-center py-20">
                    <div className="w-12 h-12 border-2 border-[#A78BFA]/20 border-t-[#A78BFA] rounded-full animate-spin" />
                </div>
            ) : (
                <AnimatePresence mode="wait">
                    <motion.div key={activeTab} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -10 }}>

                        {/* ── OVERVIEW TAB ── */}
                        {activeTab === 'overview' && (
                            <div className="space-y-6">
                                <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                                    <StatCard label="Total Blocks Mined" value={totalBlocks} icon="⛓" color="#A78BFA" />
                                    <StatCard label="Audit Ledger" value={stats?.audit.blocks || 0} sub="Immutable entries" icon="📜" color="#6FFAFF" />
                                    <StatCard label="Blacklisted Mules" value={blacklistEntries.length} sub="Consortium-wide" icon="🚫" color="#FF6F91" />
                                    <StatCard label="Crypto Txns Tracked" value={cryptoTxs.length} sub={`${flaggedCrypto.length} flagged`} icon="₿" color="#FBBF24" />
                                </div>

                                {/* Chain Health Cards */}
                                <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                                    {[
                                        { name: 'Audit Ledger', chain: stats?.audit, color: '#6FFAFF', desc: 'Tamper-proof forensic action log. Every login, freeze, SAR export is hashed and chained.' },
                                        { name: 'Mule Blacklist', chain: stats?.blacklist, color: '#FF6F91', desc: 'Inter-bank consortium. Confirmed mule accounts are broadcast to all participating banks in real-time.' },
                                        { name: 'Crypto Tracker', chain: stats?.crypto, color: '#FBBF24', desc: 'Fiat-to-crypto on-ramp/off-ramp monitoring. Traces money laundering through exchanges.' },
                                    ].map((c, i) => (
                                        <div key={i} className="rounded-2xl border border-white/10 bg-white/[0.02] p-6 space-y-3">
                                            <div className="flex items-center gap-2">
                                                <div className="w-3 h-3 rounded-full animate-pulse" style={{ backgroundColor: c.color }} />
                                                <h3 className="text-sm font-bold text-white uppercase tracking-wider">{c.name}</h3>
                                            </div>
                                            <p className="text-[11px] text-gray-400 leading-relaxed">{c.desc}</p>
                                            <div className="space-y-1 text-[10px] font-mono">
                                                <div className="flex justify-between"><span className="text-gray-500">Blocks:</span><span className="text-white">{c.chain?.blocks || 0}</span></div>
                                                <div className="flex justify-between"><span className="text-gray-500">Latest Hash:</span><span className="text-gray-400 truncate max-w-[180px]">{c.chain?.latestHash?.slice(0, 20)}...</span></div>
                                                <div className="flex justify-between"><span className="text-gray-500">Genesis:</span><span className="text-gray-400 truncate max-w-[180px]">{c.chain?.genesisHash?.slice(0, 20)}...</span></div>
                                            </div>
                                            <div className="w-full h-1 rounded-full bg-white/5 overflow-hidden">
                                                <motion.div initial={{ width: 0 }} animate={{ width: '100%' }} transition={{ duration: 1.5, delay: i * 0.3 }}
                                                    className="h-full rounded-full" style={{ backgroundColor: c.color }} />
                                            </div>
                                        </div>
                                    ))}
                                </div>
                            </div>
                        )}

                        {/* ── AUDIT LEDGER TAB ── */}
                        {activeTab === 'audit' && (
                            <div className="space-y-4">
                                <div className="flex items-center justify-between mb-2">
                                    <h2 className="text-lg font-bold text-white font-[Rajdhani] tracking-wider">IMMUTABLE AUDIT CHAIN</h2>
                                    <span className="text-[10px] text-[#6FFAFF] font-mono">{auditBlocks.length} blocks</span>
                                </div>
                                <div className="space-y-2">
                                    {[...auditBlocks].reverse().map((block, i) => (
                                        <BlockRow key={block.index} block={block} index={i} />
                                    ))}
                                </div>
                                {auditBlocks.length <= 1 && (
                                    <div className="text-center py-12 text-gray-600 text-sm">No audit entries yet. Click "Seed Demo Data" to populate.</div>
                                )}
                            </div>
                        )}

                        {/* ── BLACKLIST TAB ── */}
                        {activeTab === 'blacklist' && (
                            <div className="space-y-6">
                                {/* Blacklist Check */}
                                <div className="rounded-2xl border border-white/10 bg-white/[0.02] p-6">
                                    <h3 className="text-xs uppercase tracking-widest text-[#FF6F91] font-bold mb-3">Check Account Against Consortium</h3>
                                    <div className="flex gap-3">
                                        <input value={checkAccountId} onChange={e => setCheckAccountId(e.target.value)}
                                            placeholder="Enter Account ID (e.g. SBI-ACC-4412)"
                                            className="flex-1 bg-black/40 border border-white/10 rounded-xl px-4 py-3 text-white placeholder-gray-600 text-sm font-mono focus:outline-none focus:border-[#FF6F91]/60 transition-colors" />
                                        <button onClick={handleCheckBlacklist}
                                            className="px-6 py-3 rounded-xl bg-[#FF6F91]/10 border border-[#FF6F91]/30 text-[#FF6F91] text-xs font-bold uppercase tracking-widest hover:bg-[#FF6F91] hover:text-black transition-all">
                                            Scan
                                        </button>
                                    </div>
                                    {checkResult && (
                                        <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="mt-4">
                                            <div className={`p-4 rounded-xl border ${checkResult.isBlacklisted ? 'border-red-500/30 bg-red-500/10' : 'border-green-500/30 bg-green-500/10'}`}>
                                                <p className={`text-sm font-bold font-mono ${checkResult.isBlacklisted ? 'text-red-400' : 'text-green-400'}`}>
                                                    {checkResult.isBlacklisted ? `🚨 BLACKLISTED — ${checkResult.entries.length} record(s) found` : '✓ CLEAR — Account not found in consortium blacklist'}
                                                </p>
                                                {checkResult.isBlacklisted && checkResult.entries.map((e, i) => (
                                                    <div key={i} className="mt-2 text-[10px] font-mono text-gray-400 space-y-0.5">
                                                        <div>Bank: <span className="text-white">{e.bankName}</span> | Score: <span className="text-red-400">{(e.muleScore * 100).toFixed(0)}%</span> | Chain: #{e.chainId}</div>
                                                        <div>Reported by: {e.reportedBy} | Block #{e.blockIndex}</div>
                                                        <div className="text-gray-600 break-all">Hash: {e.blockHash}</div>
                                                    </div>
                                                ))}
                                            </div>
                                        </motion.div>
                                    )}
                                </div>

                                {/* Blacklist Entries */}
                                <div className="space-y-2">
                                    <h3 className="text-xs uppercase tracking-widest text-gray-500 font-bold">Consortium Blacklist Entries</h3>
                                    {blacklistEntries.length === 0 ? (
                                        <div className="text-center py-8 text-gray-600 text-sm">No blacklist entries. Click "Seed Demo Data".</div>
                                    ) : (
                                        <div className="overflow-x-auto rounded-xl border border-white/10">
                                            <table className="w-full text-sm">
                                                <thead>
                                                    <tr className="border-b border-white/10">
                                                        {['Block', 'Account', 'Bank', 'Score', 'Chain', 'Reporter', 'Hash'].map(h => (
                                                            <th key={h} className="px-3 py-2 text-left text-[9px] uppercase tracking-widest text-[#FF6F91]/60 font-bold">{h}</th>
                                                        ))}
                                                    </tr>
                                                </thead>
                                                <tbody>
                                                    {blacklistEntries.map((b, i) => (
                                                        <tr key={i} className="border-b border-white/5 hover:bg-white/[0.02]">
                                                            <td className="px-3 py-2 text-xs font-mono text-[#A78BFA]">#{b.index}</td>
                                                            <td className="px-3 py-2 text-xs font-mono text-white">{b.data.accountId}</td>
                                                            <td className="px-3 py-2 text-xs text-gray-300">{b.data.bankName}</td>
                                                            <td className="px-3 py-2 text-xs font-bold text-red-400">{(b.data.muleScore * 100).toFixed(0)}%</td>
                                                            <td className="px-3 py-2 text-xs text-gray-400">#{b.data.chainId}</td>
                                                            <td className="px-3 py-2 text-[10px] text-gray-500">{b.data.reportedBy}</td>
                                                            <td className="px-3 py-2 text-[9px] font-mono text-gray-600 max-w-[120px] truncate">{b.hash}</td>
                                                        </tr>
                                                    ))}
                                                </tbody>
                                            </table>
                                        </div>
                                    )}
                                </div>
                            </div>
                        )}

                        {/* ── CRYPTO TAB ── */}
                        {activeTab === 'crypto' && (
                            <div className="space-y-6">
                                <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                                    <StatCard label="Total Crypto Txns" value={cryptoTxs.length} color="#FBBF24" icon="₿" />
                                    <StatCard label="On-Ramp" value={cryptoTxs.filter(t => t.txType === 'ON_RAMP').length} color="#34D399" sub="Fiat → Crypto" />
                                    <StatCard label="Off-Ramp" value={cryptoTxs.filter(t => t.txType === 'OFF_RAMP').length} color="#FF6F91" sub="Crypto → Fiat" />
                                    <StatCard label="Flagged" value={flaggedCrypto.length} color="#ef4444" sub="High risk" icon="🚨" />
                                </div>

                                {cryptoTxs.length === 0 ? (
                                    <div className="text-center py-12 text-gray-600 text-sm">No crypto transactions tracked. Click "Seed Demo Data".</div>
                                ) : (
                                    <div className="overflow-x-auto rounded-xl border border-white/10">
                                        <table className="w-full text-sm">
                                            <thead>
                                                <tr className="border-b border-white/10">
                                                    {['Type', 'Fiat (₹)', 'Crypto', 'Currency', 'Source', 'Wallet', 'Exchange', 'Risk', 'Status'].map(h => (
                                                        <th key={h} className="px-3 py-2 text-left text-[9px] uppercase tracking-widest text-[#FBBF24]/60 font-bold">{h}</th>
                                                    ))}
                                                </tr>
                                            </thead>
                                            <tbody>
                                                {cryptoTxs.map((tx, i) => (
                                                    <tr key={i} className="border-b border-white/5 hover:bg-white/[0.02]">
                                                        <td className="px-3 py-2">
                                                            <span className={`text-[8px] font-bold px-2 py-0.5 rounded-full ${tx.txType === 'ON_RAMP' ? 'bg-green-500/10 text-green-400' : tx.txType === 'OFF_RAMP' ? 'bg-red-500/10 text-red-400' : 'bg-blue-500/10 text-blue-400'}`}>
                                                                {tx.txType.replace('_', ' ')}
                                                            </span>
                                                        </td>
                                                        <td className="px-3 py-2 text-xs font-mono text-white">{tx.fiatAmount ? `₹${Number(tx.fiatAmount).toLocaleString('en-IN')}` : '—'}</td>
                                                        <td className="px-3 py-2 text-xs font-mono text-[#FBBF24]">{tx.cryptoAmount}</td>
                                                        <td className="px-3 py-2 text-xs text-gray-300">{tx.cryptoCurrency}</td>
                                                        <td className="px-3 py-2 text-[10px] font-mono text-gray-400">{tx.sourceAccount}</td>
                                                        <td className="px-3 py-2 text-[10px] font-mono text-gray-500">{tx.destinationWallet}</td>
                                                        <td className="px-3 py-2 text-xs text-gray-300">{tx.exchange}</td>
                                                        <td className="px-3 py-2">
                                                            <div className="flex items-center gap-1">
                                                                <div className="w-12 h-1.5 rounded-full bg-white/5 overflow-hidden">
                                                                    <div className="h-full rounded-full" style={{ width: `${tx.riskScore}%`, backgroundColor: tx.riskScore > 75 ? '#ef4444' : tx.riskScore > 50 ? '#f59e0b' : '#22c55e' }} />
                                                                </div>
                                                                <span className="text-[9px] font-mono text-gray-400">{tx.riskScore}%</span>
                                                            </div>
                                                        </td>
                                                        <td className="px-3 py-2">
                                                            {tx.flagged
                                                                ? <span className="text-[8px] font-bold px-2 py-0.5 rounded-full bg-red-500/10 text-red-400 border border-red-500/20">FLAGGED</span>
                                                                : <span className="text-[8px] font-bold px-2 py-0.5 rounded-full bg-green-500/10 text-green-400 border border-green-500/20">CLEAR</span>}
                                                        </td>
                                                    </tr>
                                                ))}
                                            </tbody>
                                        </table>
                                    </div>
                                )}

                                {/* Raw Blocks */}
                                <div className="space-y-2">
                                    <h3 className="text-xs uppercase tracking-widest text-gray-500 font-bold">Raw Blockchain Blocks</h3>
                                    {[...cryptoBlocks].reverse().slice(0, 10).map((block, i) => (
                                        <BlockRow key={block.index} block={block} index={i} />
                                    ))}
                                </div>
                            </div>
                        )}

                    </motion.div>
                </AnimatePresence>
            )}
        </div>
    );
}
