import React, { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { auditChain, recordAuditAction } from '../../lib/blockchain';

const EVIDENCE_TYPES = ['Transaction Snapshot', 'SAR Document', 'Screenshot', 'Network Graph Export', 'Account Timeline', 'Chat Log'];

function generateEvidence(id) {
    const type = EVIDENCE_TYPES[Math.floor(Math.random() * EVIDENCE_TYPES.length)];
    const cases = ['CASE-2026-0089', 'CASE-2026-0134', 'CASE-2026-0201', 'CASE-2026-0055', 'CASE-2026-0312'];
    const officers = ['Inv. Sharma', 'Ofc. Patel', 'Reg. Mehta', 'Comp. Reddy', 'Inv. Singh'];
    const hash = Array.from({ length: 64 }, () => '0123456789abcdef'[Math.floor(Math.random() * 16)]).join('');
    const ago = Math.floor(Math.random() * 72) + 1;
    return {
        id,
        type,
        caseId: cases[Math.floor(Math.random() * cases.length)],
        officer: officers[Math.floor(Math.random() * officers.length)],
        timestamp: new Date(Date.now() - ago * 3600000).toISOString(),
        hash,
        blockIndex: Math.floor(Math.random() * 50) + 1,
        size: `${(Math.random() * 2.5 + 0.1).toFixed(1)} KB`,
        verified: Math.random() > 0.15,
        description: `${type} collected during investigation of flagged mule chain.`,
    };
}

export default function EvidenceLocker({ isPremium }) {
    const [evidence, setEvidence] = useState([]);
    const [selectedItem, setSelectedItem] = useState(null);
    const [showUpload, setShowUpload] = useState(false);
    const [uploadName, setUploadName] = useState('');
    const [uploadType, setUploadType] = useState('Transaction Snapshot');
    const [uploadCase, setUploadCase] = useState('');
    const [uploading, setUploading] = useState(false);
    const [filter, setFilter] = useState('all');
    const accent = isPremium ? '#DFBA73' : '#6FFAFF';

    useEffect(() => {
        setEvidence(Array.from({ length: 8 }, (_, i) => generateEvidence(i)));
    }, []);

    const handleUpload = async (e) => {
        e.preventDefault();
        if (!uploadName.trim() || !uploadCase.trim()) return;
        setUploading(true);
        // Simulate blockchain anchoring
        await new Promise(r => setTimeout(r, 1500));
        await recordAuditAction('evidence_uploaded', 'current_user', { name: uploadName, case: uploadCase, type: uploadType });
        const hash = Array.from({ length: 64 }, () => '0123456789abcdef'[Math.floor(Math.random() * 16)]).join('');
        const newItem = {
            id: Date.now(), type: uploadType, caseId: uploadCase.trim(), officer: 'Current User',
            timestamp: new Date().toISOString(), hash, blockIndex: evidence.length + 10,
            size: `${(Math.random() * 2 + 0.3).toFixed(1)} KB`, verified: true,
            description: uploadName.trim(),
        };
        setEvidence(prev => [newItem, ...prev]);
        setShowUpload(false);
        setUploadName('');
        setUploadCase('');
        setUploading(false);
    };

    const filtered = filter === 'all' ? evidence : evidence.filter(e => e.type === filter);
    const verifiedCount = evidence.filter(e => e.verified).length;

    return (
        <div className="space-y-6">
            {/* Stats */}
            <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                {[
                    { label: 'Total Evidence', value: evidence.length, color: accent, icon: '🔒' },
                    { label: 'Verified on Chain', value: verifiedCount, color: '#22c55e', icon: '✓' },
                    { label: 'Unique Cases', value: [...new Set(evidence.map(e => e.caseId))].length, color: '#A78BFA', icon: '📁' },
                    { label: 'Chain Anchored', value: `${Math.round((verifiedCount / Math.max(evidence.length, 1)) * 100)}%`, color: '#FBBF24', icon: '⛓' },
                ].map((s, i) => (
                    <div key={i} className="rounded-xl border border-white/10 bg-white/[0.02] p-4 relative overflow-hidden">
                        <div className="text-[9px] uppercase tracking-[0.3em] text-gray-500 font-bold">{s.label}</div>
                        <div className="text-2xl font-bold font-mono mt-1" style={{ color: s.color }}>{s.value}</div>
                        <div className="absolute top-3 right-3 text-lg opacity-30">{s.icon}</div>
                    </div>
                ))}
            </div>

            {/* Actions */}
            <div className="flex flex-wrap items-center gap-3">
                <button onClick={() => setShowUpload(!showUpload)}
                    className={`px-5 py-2 rounded-xl text-[10px] font-bold uppercase tracking-widest transition-all ${isPremium ? 'bg-[#DFBA73]/10 border border-[#DFBA73]/30 text-[#DFBA73] hover:bg-[#DFBA73] hover:text-black' : 'bg-[#6FFAFF]/10 border border-[#6FFAFF]/30 text-[#6FFAFF] hover:bg-[#6FFAFF] hover:text-black'}`}>
                    + Upload Evidence
                </button>
                <div className="flex gap-1 flex-wrap">
                    {['all', ...EVIDENCE_TYPES.slice(0, 4)].map(f => (
                        <button key={f} onClick={() => setFilter(f)}
                            className={`px-3 py-1.5 rounded-full text-[9px] font-bold uppercase tracking-widest transition-all border ${filter === f ? 'bg-white/10 border-white/20 text-white' : 'border-white/5 text-gray-500 hover:text-white'}`}>
                            {f === 'all' ? 'All' : f.split(' ')[0]}
                        </button>
                    ))}
                </div>
            </div>

            {/* Upload Form */}
            <AnimatePresence>
                {showUpload && (
                    <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: 'auto', opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="overflow-hidden">
                        <form onSubmit={handleUpload} className={`rounded-xl border ${isPremium ? 'border-[#DFBA73]/20' : 'border-white/10'} bg-black/40 p-5 space-y-4`}>
                            <h3 className="text-xs font-bold text-white uppercase tracking-wider">Submit Evidence to Blockchain Locker</h3>
                            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                                <div>
                                    <label className="block text-[9px] uppercase tracking-widest text-gray-500 mb-1 font-bold">Description</label>
                                    <input value={uploadName} onChange={e => setUploadName(e.target.value)} placeholder="Evidence description..."
                                        className="w-full bg-black/40 border border-white/10 rounded-lg px-3 py-2 text-white text-xs focus:outline-none focus:border-[#6FFAFF]/60" />
                                </div>
                                <div>
                                    <label className="block text-[9px] uppercase tracking-widest text-gray-500 mb-1 font-bold">Case ID</label>
                                    <input value={uploadCase} onChange={e => setUploadCase(e.target.value)} placeholder="CASE-2026-XXXX"
                                        className="w-full bg-black/40 border border-white/10 rounded-lg px-3 py-2 text-white text-xs font-mono focus:outline-none focus:border-[#6FFAFF]/60" />
                                </div>
                                <div>
                                    <label className="block text-[9px] uppercase tracking-widest text-gray-500 mb-1 font-bold">Type</label>
                                    <select value={uploadType} onChange={e => setUploadType(e.target.value)}
                                        className="w-full bg-black/40 border border-white/10 rounded-lg px-3 py-2 text-white text-xs focus:outline-none focus:border-[#6FFAFF]/60">
                                        {EVIDENCE_TYPES.map(t => <option key={t} value={t}>{t}</option>)}
                                    </select>
                                </div>
                            </div>
                            <button type="submit" disabled={uploading || !uploadName.trim() || !uploadCase.trim()}
                                className={`px-6 py-2.5 rounded-xl text-xs font-bold uppercase tracking-widest transition-all disabled:opacity-40 ${isPremium ? 'bg-[#DFBA73] text-black hover:opacity-90' : 'bg-[#6FFAFF] text-black hover:opacity-90'}`}>
                                {uploading ? '⛓ Anchoring to Blockchain...' : '🔒 Encrypt & Store'}
                            </button>
                        </form>
                    </motion.div>
                )}
            </AnimatePresence>

            {/* Evidence Grid */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {filtered.map((item, i) => (
                    <motion.div key={item.id} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.03 }}
                        onClick={() => setSelectedItem(selectedItem?.id === item.id ? null : item)}
                        className={`p-4 rounded-xl border bg-black/30 cursor-pointer transition-all hover:bg-black/50 ${selectedItem?.id === item.id ? 'border-white/20' : 'border-white/5'}`}>
                        <div className="flex items-start gap-3">
                            <div className={`w-10 h-10 rounded-lg flex items-center justify-center text-lg shrink-0 ${item.verified ? 'bg-green-500/10 border border-green-500/20' : 'bg-yellow-500/10 border border-yellow-500/20'}`}>
                                {item.verified ? '🔒' : '⚠️'}
                            </div>
                            <div className="flex-1 min-w-0">
                                <div className="flex items-center gap-2 flex-wrap">
                                    <span className="text-xs font-bold text-white">{item.type}</span>
                                    <span className="text-[8px] px-1.5 py-0.5 rounded bg-[#A78BFA]/10 text-[#A78BFA] font-mono">{item.caseId}</span>
                                </div>
                                <p className="text-[10px] text-gray-500 mt-0.5 truncate">{item.description}</p>
                                <div className="flex items-center gap-3 mt-1 text-[9px] text-gray-600 font-mono">
                                    <span>{item.officer}</span>
                                    <span>{item.size}</span>
                                    <span>Block #{item.blockIndex}</span>
                                </div>
                            </div>
                            <div className="text-right shrink-0">
                                <div className={`text-[8px] font-bold px-2 py-0.5 rounded-full border ${item.verified ? 'bg-green-500/10 text-green-400 border-green-500/20' : 'bg-yellow-500/10 text-yellow-400 border-yellow-500/20'}`}>
                                    {item.verified ? 'VERIFIED' : 'PENDING'}
                                </div>
                                <div className="text-[8px] text-gray-600 font-mono mt-1">{new Date(item.timestamp).toLocaleDateString()}</div>
                            </div>
                        </div>

                        <AnimatePresence>
                            {selectedItem?.id === item.id && (
                                <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: 'auto', opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="overflow-hidden">
                                    <div className="mt-3 pt-3 border-t border-white/5 space-y-2">
                                        <div className="text-[9px] text-gray-500 uppercase tracking-widest font-bold">Chain of Custody</div>
                                        <div className="grid grid-cols-2 gap-2 text-[10px] font-mono">
                                            <div><span className="text-gray-500">SHA-256: </span><span className="text-[#6FFAFF] break-all text-[8px]">{item.hash}</span></div>
                                            <div><span className="text-gray-500">Timestamp: </span><span className="text-white">{item.timestamp}</span></div>
                                            <div><span className="text-gray-500">Collected by: </span><span className="text-white">{item.officer}</span></div>
                                            <div><span className="text-gray-500">Block: </span><span className="text-[#A78BFA]">#{item.blockIndex}</span></div>
                                        </div>
                                        <div className="flex gap-2 mt-2">
                                            <button className={`px-3 py-1.5 rounded-lg text-[9px] font-bold uppercase tracking-widest transition-all ${isPremium ? 'bg-[#DFBA73]/10 border border-[#DFBA73]/30 text-[#DFBA73] hover:bg-[#DFBA73] hover:text-black' : 'bg-[#6FFAFF]/10 border border-[#6FFAFF]/30 text-[#6FFAFF] hover:bg-[#6FFAFF] hover:text-black'}`}>
                                                Verify Integrity
                                            </button>
                                            <button className="px-3 py-1.5 rounded-lg bg-white/5 border border-white/10 text-gray-400 text-[9px] font-bold uppercase tracking-widest hover:text-white transition-all">
                                                Export for Court
                                            </button>
                                        </div>
                                    </div>
                                </motion.div>
                            )}
                        </AnimatePresence>
                    </motion.div>
                ))}
            </div>

            {filtered.length === 0 && (
                <div className="text-center py-12 text-gray-600 text-sm">No evidence matching this filter.</div>
            )}
        </div>
    );
}
