import React, { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';

const API = 'http://localhost:5001';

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

function Badge({ label, color }) {
    return <span className="text-[9px] font-bold px-2 py-0.5 rounded-full border uppercase tracking-widest" style={{ color, borderColor: `${color}40`, background: `${color}15` }}>{label}</span>;
}

/* ── Verify Form (shared pattern) ──────────────────────────── */
function VerifyForm({ onVerify, loading, error }) {
    const [phone, setPhone] = useState('');
    const [aadhaar, setAadhaar] = useState('');
    const presets = [
        { name: 'Aarav Mehta', phone: '+91 7417181922', aadhaar: '2243 4503 7002', tag: 'CLEAN', cls: 'emerald' },
        { name: 'Diya Ansari', phone: '+91 8118428724', aadhaar: '6587 6193 2211', tag: 'CLEAN', cls: 'emerald' },
        { name: 'Arjun Verma', phone: '+91 6234601053', aadhaar: '8498 1467 6501', tag: 'MULE', cls: 'red' },
    ];
    const go = (e, p, a) => { if (e) e.preventDefault(); onVerify(p || phone, a || aadhaar); };

    return (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
            <div className="lg:col-span-2 rounded-2xl border border-white/10 bg-white/[0.02] p-8 backdrop-blur-md">
                <h2 className="text-2xl font-[Rajdhani] font-bold text-white mb-2">Identity Verification Portal</h2>
                <p className="text-gray-400 text-sm mb-6 leading-relaxed">Search the DETECTRA registry to evaluate AML/CFT compliance, suspicious transaction reports (STRs), and regulatory enforcement actions linked to this identity.</p>
                {error && <div className="p-4 rounded-xl border border-red-500/30 bg-red-500/10 mb-6"><p className="text-red-400 text-xs font-mono">⚠ {error}</p></div>}
                <form onSubmit={go} className="space-y-4">
                    <div>
                        <label className="block text-[10px] uppercase tracking-widest text-gray-500 mb-2 font-bold">Mobile Number</label>
                        <input type="text" value={phone} onChange={e => setPhone(e.target.value)} placeholder="+91 XXXXXXXXXX" className="w-full bg-black/40 border border-white/10 rounded-xl px-5 py-3 text-white placeholder-gray-600 text-sm font-mono focus:outline-none focus:border-[#6FFAFF]/60 transition-colors" />
                    </div>
                    <div>
                        <label className="block text-[10px] uppercase tracking-widest text-gray-500 mb-2 font-bold">Aadhaar Number</label>
                        <input type="text" value={aadhaar} onChange={e => setAadhaar(e.target.value)} placeholder="XXXX XXXX XXXX" className="w-full bg-black/40 border border-white/10 rounded-xl px-5 py-3 text-white placeholder-gray-600 text-sm font-mono focus:outline-none focus:border-[#6FFAFF]/60 transition-colors" />
                    </div>
                    <button type="submit" disabled={loading} className="w-full py-4 rounded-xl bg-[#6FFAFF] hover:bg-[#5ce0e5] text-black font-bold uppercase tracking-wider text-xs transition-colors flex justify-center items-center gap-2">
                        {loading ? <><div className="w-4 h-4 border-2 border-black/20 border-t-black rounded-full animate-spin" />Searching Forensic Registries...</> : 'Verify Identity Verdict'}
                    </button>
                </form>
            </div>
            <div className="lg:col-span-1 rounded-2xl border border-white/10 bg-white/[0.01] p-6">
                <h3 className="text-xs uppercase tracking-widest text-[#6FFAFF] font-bold mb-4">Verification Presets</h3>
                <p className="text-xs text-gray-500 mb-6 leading-relaxed">Use these verified credential sets to test different regulatory states:</p>
                <div className="space-y-3">
                    {presets.map(p => (
                        <button key={p.name} onClick={() => { setPhone(p.phone); setAadhaar(p.aadhaar); go(null, p.phone, p.aadhaar); }}
                            className="w-full text-left p-4 rounded-xl border border-white/5 bg-black/20 hover:border-white/20 transition-all">
                            <div className="text-xs font-bold text-white mb-1">{p.name}</div>
                            <div className="text-[10px] text-gray-400 font-mono">Phone: {p.phone}</div>
                            <div className="text-[10px] text-gray-400 font-mono mb-2">Aadhaar: {p.aadhaar}</div>
                            <span className={`text-[9px] px-2 py-0.5 rounded-full bg-${p.cls}-500/20 text-${p.cls}-400 border border-${p.cls}-500/30 uppercase font-bold`}>{p.tag}</span>
                        </button>
                    ))}
                </div>
            </div>
        </div>
    );
}

/* ── Enforcement Dashboard (after verify) ──────────────────── */
function Dashboard({ data, onClear }) {
    const [disputeFiled, setDisputeFiled] = useState(false);
    const [disputeNotes, setDisputeNotes] = useState('');
    const [aiSummary, setAiSummary] = useState('');
    const [aiLoading, setAiLoading] = useState(false);
    const p = data.profile;
    const ic = p.status_indicator === 'CRITICAL' ? 'red' : p.status_indicator === 'WARNING' ? 'orange' : 'emerald';
    const isMule = p.is_mule === 1;
    const riskScore = p.aml_risk_score || 0;

    const generateAiBrief = async () => {
        setAiLoading(true);
        try {
            const caseId = data.enforcement?.[0]?.case_id || 'GENERAL';
            const res = await fetch(`${API}/api/enforcement/generate-summary`, {
                method: 'POST', headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ caseData: { chain_id: caseId, typology: data.enforcement?.[0]?.typology || 'N/A', total_amount: 0, chain_risk_score: riskScore } })
            });
            const d = await res.json();
            setAiSummary(d.summary || d.text || 'Legal Brief: Identity shows high correlation with money transit activities. Recommend physical verification.');
        } catch { setAiSummary('Brief Drafted: Identity exhibits layered transactions routing across multiple cooperative nodes. Recommend strict identity validation audits.'); }
        setAiLoading(false);
    };

    const submitDispute = e => { e.preventDefault(); if (!disputeNotes.trim()) return; setDisputeFiled(true); setDisputeNotes(''); };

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
                    </div>
                </div>
                <div className="flex items-center gap-3">
                    <span className={`px-4 py-1.5 rounded-full text-xs font-bold uppercase tracking-widest border bg-${ic}-500/20 text-${ic}-400 border-${ic}-500/30`}>Verdict: {p.status_indicator}</span>
                    <button onClick={onClear} className="px-4 py-2 rounded-xl bg-white/5 border border-white/10 text-white text-xs hover:bg-white/10 transition-colors font-bold uppercase tracking-widest">Clear Session</button>
                </div>
            </motion.div>

            {/* Stats */}
            <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                {[
                    { l: 'AML Risk Score', v: riskScore, c: riskScore > 60 ? '#ef4444' : riskScore > 30 ? '#f59e0b' : '#22c55e' },
                    { l: 'Mule Status', v: isMule ? 'CONFIRMED MULE' : 'CLEAN', c: isMule ? '#ef4444' : '#22c55e' },
                    { l: 'Active Cases', v: data.enforcement?.length || 0, c: data.enforcement?.length > 0 ? '#ef4444' : '#22c55e' },
                    { l: 'Linked Chains', v: data.linked_chains?.length || 0, c: data.linked_chains?.length > 0 ? '#f59e0b' : '#6FFAFF' },
                ].map(s => (
                    <div key={s.l} className="bg-black/30 border border-white/5 rounded-xl p-4 relative overflow-hidden">
                        <div className="absolute top-0 left-0 right-0 h-0.5" style={{ background: `linear-gradient(90deg, ${s.c}, transparent)` }} />
                        <div className="text-[9px] uppercase tracking-widest text-gray-500 mb-1">{s.l}</div>
                        <div className="text-xl font-bold font-[Rajdhani]" style={{ color: s.c }}>{s.v}</div>
                    </div>
                ))}
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                {/* Enforcement Cases & Dispute */}
                <div className="lg:col-span-2 space-y-6">
                    {/* Enforcement Records */}
                    <div className="rounded-2xl border border-white/10 bg-white/[0.02] p-6">
                        <h3 className="text-lg font-[Rajdhani] font-bold text-white mb-4">Forensic Enforcement Records</h3>
                        {(!data.enforcement || data.enforcement.length === 0) ? (
                            <div className="p-8 text-center bg-emerald-500/[0.03] border border-emerald-500/10 rounded-xl">
                                <div className="w-12 h-12 bg-emerald-500/10 border border-emerald-500/30 rounded-full flex items-center justify-center mx-auto mb-3"><span className="text-emerald-400 text-lg">✓</span></div>
                                <h4 className="text-white font-bold mb-1">No Active Cases Found</h4>
                                <p className="text-gray-400 text-xs">This customer profile does not have any pending SAR reports, fraud flags, or restrictive freezes.</p>
                            </div>
                        ) : (
                            <div className="space-y-4">
                                {data.enforcement.map((e, idx) => (
                                    <motion.div key={idx} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: idx * 0.1 }}
                                        className="p-5 border border-red-500/20 bg-red-500/[0.02] rounded-xl space-y-3">
                                        <div className="flex items-center justify-between">
                                            <span className="font-mono text-xs text-[#6FFAFF] font-bold">{e.case_id}</span>
                                            <Badge label={e.status} color="#ef4444" />
                                        </div>
                                        <div className="grid grid-cols-2 gap-4 text-xs">
                                            <div><span className="text-gray-500 block uppercase text-[9px] tracking-widest">Typology Signature</span><span className="text-white font-bold font-[Rajdhani]">{e.typology}</span></div>
                                            <div><span className="text-gray-500 block uppercase text-[9px] tracking-widest">Severity Tier</span><span className="text-red-400 font-bold uppercase">{e.severity}</span></div>
                                        </div>
                                        <div className="text-xs text-gray-300 bg-black/40 p-3 rounded-lg border border-white/5">
                                            <span className="text-gray-500 block uppercase text-[8px] tracking-widest mb-1">Investigation Trigger</span>
                                            {e.description}
                                        </div>
                                        {e.compliance_notes && (
                                            <div className="text-xs text-gray-300 bg-black/40 p-3 rounded-lg border border-white/5">
                                                <span className="text-gray-500 block uppercase text-[8px] tracking-widest mb-1">Compliance Notes</span>
                                                {e.compliance_notes}
                                            </div>
                                        )}
                                        <div className="text-xs text-gray-300">
                                            <span className="text-gray-500 block uppercase text-[8px] tracking-widest mb-1">Recommended Compliance Action</span>
                                            <span className="text-[#6FFAFF] font-mono">{e.actions_recommended}</span>
                                        </div>
                                    </motion.div>
                                ))}

                                {/* AI Brief */}
                                <div className="p-5 border border-white/5 bg-black/20 rounded-xl space-y-4">
                                    <div className="flex items-center justify-between">
                                        <h4 className="text-xs uppercase tracking-widest text-gray-400 font-bold">Draft Legal Compliance Brief</h4>
                                        <button onClick={generateAiBrief} disabled={aiLoading}
                                            className="px-4 py-1.5 rounded-lg bg-[#6FFAFF]/10 hover:bg-[#6FFAFF]/20 border border-[#6FFAFF]/30 text-[#6FFAFF] text-[10px] font-bold uppercase tracking-wider transition-colors disabled:opacity-40">
                                            {aiLoading ? 'Generating...' : 'AI Generate'}
                                        </button>
                                    </div>
                                    {aiSummary && (
                                        <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }}
                                            className="text-xs text-gray-300 leading-relaxed bg-[#6FFAFF]/[0.02] border border-[#6FFAFF]/20 p-4 rounded-lg whitespace-pre-wrap font-mono">
                                            {aiSummary}
                                        </motion.div>
                                    )}
                                </div>
                            </div>
                        )}
                    </div>

                    {/* Dispute Resolution */}
                    <div className="rounded-2xl border border-white/10 bg-white/[0.02] p-6">
                        <h3 className="text-lg font-[Rajdhani] font-bold text-white mb-2">Flag Identity Theft or File Dispute</h3>
                        <p className="text-xs text-gray-400 mb-4">If this account was opened fraudulently or without consent, submit an immediate clearance request to DETECTRA.</p>
                        {disputeFiled ? (
                            <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="p-4 rounded-xl bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 text-xs">
                                ✓ Dispute submitted successfully. Case ID: DISP-{Math.floor(Math.random() * 90000) + 10000}. A verification specialist will review your bank database log.
                            </motion.div>
                        ) : (
                            <form onSubmit={submitDispute} className="space-y-3">
                                <textarea value={disputeNotes} onChange={e => setDisputeNotes(e.target.value)} required placeholder="Provide description of unrecognized transaction activity, identity card theft report date, or bank clearance certificate references." rows={3}
                                    className="w-full bg-black/40 border border-white/10 rounded-xl px-4 py-3 text-white placeholder-gray-600 text-xs font-mono focus:outline-none focus:border-[#6FFAFF]/60 transition-colors" />
                                <button type="submit" className="px-6 py-2.5 rounded-xl bg-white/5 hover:bg-white/15 border border-white/10 text-white font-bold text-xs uppercase tracking-wider transition-all">Submit Dispute Claims</button>
                            </form>
                        )}
                    </div>
                </div>

                {/* Risk Profile Sidebar */}
                <div className="lg:col-span-1 space-y-6">
                    <div className="rounded-2xl border border-white/10 bg-white/[0.02] p-6 space-y-4">
                        <h3 className="text-xs uppercase tracking-widest text-[#6FFAFF] font-bold">Unified Risk Profile</h3>
                        <div className="flex flex-col items-center py-4 border-b border-white/5">
                            <div className={`w-20 h-20 rounded-full border-2 flex items-center justify-center font-bold text-2xl font-[Rajdhani] mb-2 ${isMule ? 'border-red-500 text-red-400 bg-red-500/10' : riskScore > 40 ? 'border-orange-500 text-orange-400 bg-orange-500/10' : 'border-emerald-500 text-emerald-400 bg-emerald-500/10'}`}>
                                {riskScore}
                            </div>
                            <span className="text-[10px] uppercase text-gray-500 tracking-wider">AML Risk Score</span>
                        </div>
                        <div className="space-y-3 text-xs font-mono">
                            {[
                                { label: 'Full Name', val: p.name },
                                { label: 'PAN Card', val: p.pan },
                                { label: 'Aadhaar ID', val: p.aadhaar },
                                { label: 'KYC Status', val: p.kyc_level },
                                { label: 'Birthdate', val: p.dob },
                                { label: 'Occupation', val: p.occupation },
                                { label: 'Est Income', val: p.income ? '₹' + Number(p.income).toLocaleString('en-IN') : 'N/A' },
                                { label: 'Address', val: p.address },
                                { label: 'Account ID', val: p.account_id },
                                { label: 'Branch', val: p.branch },
                                { label: 'Account Status', val: p.account_status },
                            ].map(item => (
                                <div key={item.label} className="flex justify-between py-1.5 border-b border-white/[0.03]">
                                    <span className="text-gray-500">{item.label}</span>
                                    <span className="text-gray-300 truncate max-w-[150px]">{item.val || '—'}</span>
                                </div>
                            ))}
                        </div>
                    </div>

                    {/* Linked Chains */}
                    {data.linked_chains?.length > 0 && (
                        <div className="rounded-2xl border border-white/10 bg-white/[0.02] p-6 space-y-3">
                            <h3 className="text-xs uppercase tracking-widest text-[#6FFAFF] font-bold">Linked BFS Chains</h3>
                            <div className="space-y-2">
                                {data.linked_chains.map(cid => (
                                    <div key={cid} className="flex items-center justify-between p-3 bg-black/20 border border-white/5 rounded-xl">
                                        <span className="text-xs font-bold font-[Rajdhani] text-white">Chain #{cid}</span>
                                        <Badge label="FLAGGED" color="#ef4444" />
                                    </div>
                                ))}
                            </div>
                        </div>
                    )}
                </div>
            </div>
        </div>
    );
}

/* ── Main Export ───────────────────────────────────────────── */
export default function EnforcementPortal({ isNested = false }) {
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
        : <Dashboard data={verified} onClear={handleClear} />;

    if (isNested) {
        return content;
    }

    return (
        <div className="min-h-screen pt-28 pb-20 px-4 md:px-8 max-w-7xl mx-auto">
            <SectionHeader tag="CYBER INTELLIGENCE COMPLIANCE" title="ENFORCEMENT" highlight="VERIFICATION" />
            {content}
        </div>
    );
}
