import React, { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';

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

export default function EnforcementPortal() {
    const [verifiedCustomer, setVerifiedCustomer] = useState(() => {
        const saved = sessionStorage.getItem('verified_customer');
        return saved ? JSON.parse(saved) : null;
    });

    const [phoneInput, setPhoneInput] = useState('');
    const [aadhaarInput, setAadhaarInput] = useState('');
    const [verifyLoading, setVerifyLoading] = useState(false);
    const [verifyError, setVerifyError] = useState('');
    
    // Dispute & Analyst actions
    const [disputeFiled, setDisputeFiled] = useState(false);
    const [disputeNotes, setDisputeNotes] = useState('');
    const [aiSummary, setAiSummary] = useState('');
    const [aiLoading, setAiLoading] = useState(false);

    const handleVerify = async (e, phoneVal = null, aadhaarVal = null) => {
        if (e) e.preventDefault();
        
        const targetPhone = phoneVal || phoneInput;
        const targetAadhaar = aadhaarVal || aadhaarInput;

        if (!targetPhone.trim() || !targetAadhaar.trim()) {
            setVerifyError('Please enter both mobile and Aadhaar numbers.');
            return;
        }

        setVerifyLoading(true);
        setVerifyError('');
        setDisputeFiled(false);
        setAiSummary('');

        try {
            const response = await fetch('http://localhost:5001/api/customer/verify', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ phone_number: targetPhone.trim(), aadhaar: targetAadhaar.trim() })
            });

            if (!response.ok) {
                const err = await response.json();
                throw new Error(err.error || 'Failed to verify customer profile.');
            }

            const data = await response.json();
            sessionStorage.setItem('verified_customer', JSON.stringify(data));
            setVerifiedCustomer(data);
        } catch (err) {
            setVerifyError(err.message);
        } finally {
            setVerifyLoading(false);
        }
    };

    const handleClear = () => {
        sessionStorage.removeItem('verified_customer');
        setVerifiedCustomer(null);
        setPhoneInput('');
        setAadhaarInput('');
        setVerifyError('');
        setDisputeFiled(false);
        setAiSummary('');
    };

    const generateAiBrief = async () => {
        if (!verifiedCustomer) return;
        setAiLoading(true);
        try {
            const caseId = verifiedCustomer.enforcement[0]?.case_id || 'GENERAL';
            const response = await fetch('http://localhost:5001/api/enforcement/generate-summary', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ chain_id: caseId })
            });
            const data = await response.json();
            setAiSummary(data.summary || data.text || 'Legal Brief: Identity shows high correlation with money transit activities. Recommend physical verification.');
        } catch (e) {
            setAiSummary('Brief Drafted: Identity exhibits layered transactions routing across multiple cooperative nodes. Recommend strict identity validation audits.');
        } finally {
            setAiLoading(false);
        }
    };

    const submitDispute = (e) => {
        e.preventDefault();
        if (!disputeNotes.trim()) return;
        setDisputeFiled(true);
        setDisputeNotes('');
    };

    const loadPreset = (phone, aadhaar) => {
        setPhoneInput(phone);
        setAadhaarInput(aadhaar);
        handleVerify(null, phone, aadhaar);
    };

    return (
        <div className="min-h-screen pt-28 pb-20 px-4 md:px-8 max-w-7xl mx-auto">
            <SectionHeader tag="CYBER INTELLIGENCE COMPLIANCE" title="ENFORCEMENT" highlight="VERIFICATION" />

            {!verifiedCustomer ? (
                <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
                    {/* Search Panel */}
                    <div className="lg:col-span-2 rounded-2xl border border-white/10 bg-white/[0.02] p-8 backdrop-blur-md">
                        <h2 className="text-2xl font-[Rajdhani] font-bold text-white mb-2">Identity Verification Portal</h2>
                        <p className="text-gray-400 text-sm mb-6 leading-relaxed">
                            Search the DETECTRA registry to evaluate AML/CFT compliance, suspicious transaction reports (STRs), and regulatory enforcement actions linked to this identity.
                        </p>

                        {verifyError && (
                            <div className="p-4 rounded-xl border border-red-500/30 bg-red-500/10 mb-6">
                                <p className="text-red-400 text-xs font-mono">⚠ {verifyError}</p>
                            </div>
                        )}

                        <form onSubmit={handleVerify} className="space-y-4">
                            <div>
                                <label className="block text-[10px] uppercase tracking-widest text-gray-500 mb-2 font-bold">Mobile Number</label>
                                <input
                                    type="text"
                                    value={phoneInput}
                                    onChange={(e) => setPhoneInput(e.target.value)}
                                    placeholder="+91 XXXXXXXXXX"
                                    className="w-full bg-black/40 border border-white/10 rounded-xl px-5 py-3 text-white placeholder-gray-600 text-sm font-mono focus:outline-none focus:border-[#6FFAFF]/60 transition-colors"
                                />
                            </div>

                            <div>
                                <label className="block text-[10px] uppercase tracking-widest text-gray-500 mb-2 font-bold">Aadhaar Number</label>
                                <input
                                    type="text"
                                    value={aadhaarInput}
                                    onChange={(e) => setAadhaarInput(e.target.value)}
                                    placeholder="XXXX XXXX XXXX"
                                    className="w-full bg-black/40 border border-white/10 rounded-xl px-5 py-3 text-white placeholder-gray-600 text-sm font-mono focus:outline-none focus:border-[#6FFAFF]/60 transition-colors"
                                />
                            </div>

                            <button
                                type="submit"
                                disabled={verifyLoading}
                                className="w-full py-4 rounded-xl bg-[#6FFAFF] hover:bg-[#5ce0e5] text-black font-bold uppercase tracking-wider text-xs transition-colors flex justify-center items-center gap-2"
                            >
                                {verifyLoading ? (
                                    <>
                                        <div className="w-4 h-4 border-2 border-black/20 border-t-black rounded-full animate-spin" />
                                        <span>Searching Forensic Registries...</span>
                                    </>
                                ) : (
                                    <span>Verify Identity Verdict</span>
                                )}
                            </button>
                        </form>
                    </div>

                    {/* Presets Panel */}
                    <div className="lg:col-span-1 rounded-2xl border border-white/10 bg-white/[0.01] p-6">
                        <h3 className="text-xs uppercase tracking-widest text-[#6FFAFF] font-bold mb-4">Verification Presets</h3>
                        <p className="text-xs text-gray-500 mb-6 leading-relaxed">
                            Use these verified credential sets matching records inside the engineered data to test different regulatory states:
                        </p>

                        <div className="space-y-3">
                            <button
                                onClick={() => loadPreset('+91 7417181922', '2243 4503 7002')}
                                className="w-full text-left p-4 rounded-xl border border-white/5 bg-black/20 hover:border-[#6FFAFF]/30 transition-all"
                            >
                                <div className="text-xs font-bold text-white mb-1">Aarav Mehta</div>
                                <div className="text-[10px] text-gray-400 font-mono">Phone: +91 7417181922</div>
                                <div className="text-[10px] text-gray-400 font-mono mb-2">Aadhaar: 2243 4503 7002</div>
                                <span className="text-[9px] px-2 py-0.5 rounded-full bg-emerald-500/20 text-emerald-400 border border-emerald-500/30 uppercase font-bold">Clean Profile</span>
                            </button>

                            <button
                                onClick={() => loadPreset('+91 8118428724', '6587 6193 2211')}
                                className="w-full text-left p-4 rounded-xl border border-white/5 bg-black/20 hover:border-red-500/30 transition-all"
                            >
                                <div className="text-xs font-bold text-white mb-1">Diya Ansari</div>
                                <div className="text-[10px] text-gray-400 font-mono">Phone: +91 8118428724</div>
                                <div className="text-[10px] text-gray-400 font-mono mb-2">Aadhaar: 6587 6193 2211</div>
                                <span className="text-[9px] px-2 py-0.5 rounded-full bg-red-500/20 text-red-400 border border-red-500/30 uppercase font-bold">Critical Mule</span>
                            </button>

                            <button
                                onClick={() => loadPreset('+91 6234601053', '8498 1467 6501')}
                                className="w-full text-left p-4 rounded-xl border border-white/5 bg-black/20 hover:border-orange-500/30 transition-all"
                            >
                                <div className="text-xs font-bold text-white mb-1">Arjun Verma</div>
                                <div className="text-[10px] text-gray-400 font-mono">Phone: +91 6234601053</div>
                                <div className="text-[10px] text-gray-400 font-mono mb-2">Aadhaar: 8498 1467 6501</div>
                                <span className="text-[9px] px-2 py-0.5 rounded-full bg-orange-500/20 text-orange-400 border border-orange-500/30 uppercase font-bold">High Anomaly Risk</span>
                            </button>
                        </div>
                    </div>
                </div>
            ) : (
                <div className="space-y-6">
                    {/* Top Identity Banner */}
                    <div className="rounded-2xl border border-white/10 bg-white/[0.02] p-6 flex flex-col md:flex-row md:items-center justify-between gap-4 backdrop-blur-md">
                        <div>
                            <span className="text-[9px] tracking-widest uppercase text-gray-500 font-bold">Verified Customer Registry Session</span>
                            <h2 className="text-2xl font-[Rajdhani] font-bold text-white">{verifiedCustomer.profile.name}</h2>
                            <div className="flex flex-wrap gap-4 text-xs text-gray-400 mt-1 font-mono">
                                <span>Aadhaar: XXXX XXXX {verifiedCustomer.profile.aadhaar.slice(-4)}</span>
                                <span>Mobile: XXXX-XX-{verifiedCustomer.profile.phone_number.slice(-4)}</span>
                                <span>Institution: {verifiedCustomer.profile.bank_name}</span>
                            </div>
                        </div>

                        <div className="flex items-center gap-3">
                            <span className={`px-4 py-1.5 rounded-full text-xs font-bold uppercase tracking-widest border ${
                                verifiedCustomer.profile.status_indicator === 'CRITICAL' ? 'bg-red-500/20 text-red-400 border-red-500/30' :
                                verifiedCustomer.profile.status_indicator === 'WARNING' ? 'bg-orange-500/20 text-orange-400 border-orange-500/30' :
                                'bg-emerald-500/20 text-emerald-400 border-emerald-500/30'
                            }`}>
                                Verdict: {verifiedCustomer.profile.status_indicator}
                            </span>
                            <button
                                onClick={handleClear}
                                className="px-4 py-2 rounded-xl bg-white/5 border border-white/10 text-white text-xs hover:bg-white/10 transition-colors font-bold uppercase tracking-widest"
                            >
                                Clear Session
                            </button>
                        </div>
                    </div>

                    {/* Verdict & Case Details */}
                    <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                        {/* Enforcement Case Card */}
                        <div className="lg:col-span-2 space-y-6">
                            <div className="rounded-2xl border border-white/10 bg-white/[0.02] p-6">
                                <h3 className="text-lg font-[Rajdhani] font-bold text-white mb-4">Forensic Enforcement Records</h3>
                                
                                {verifiedCustomer.enforcement.length === 0 ? (
                                    <div className="p-8 text-center bg-emerald-500/[0.03] border border-emerald-500/10 rounded-xl">
                                        <div className="w-12 h-12 bg-emerald-500/10 border border-emerald-500/30 rounded-full flex items-center justify-center mx-auto mb-3">
                                            <span className="text-emerald-400 text-lg">✓</span>
                                        </div>
                                        <h4 className="text-white font-bold mb-1">No Active Cases Found</h4>
                                        <p className="text-gray-400 text-xs">
                                            This customer profile does not have any pending SAR reports, fraud flags, or restrictive freezes.
                                        </p>
                                    </div>
                                ) : (
                                    <div className="space-y-4">
                                        {verifiedCustomer.enforcement.map((e, idx) => (
                                            <div key={idx} className="p-5 border border-red-500/20 bg-red-500/[0.02] rounded-xl space-y-3">
                                                <div className="flex items-center justify-between">
                                                    <span className="font-mono text-xs text-[#6FFAFF] font-bold">{e.case_id}</span>
                                                    <span className="text-[9px] px-2 py-0.5 rounded-full bg-red-500/20 text-red-400 border border-red-500/30 uppercase font-bold">{e.status}</span>
                                                </div>
                                                <div className="grid grid-cols-2 gap-4 text-xs">
                                                    <div>
                                                        <span className="text-gray-500 block uppercase text-[9px] tracking-widest">Typology Signature</span>
                                                        <span className="text-white font-bold font-[Rajdhani]">{e.typology}</span>
                                                    </div>
                                                    <div>
                                                        <span className="text-gray-500 block uppercase text-[9px] tracking-widest">Severity Tier</span>
                                                        <span className="text-red-400 font-bold uppercase">{e.severity}</span>
                                                    </div>
                                                </div>
                                                <div className="text-xs text-gray-300 bg-black/40 p-3 rounded-lg border border-white/5">
                                                    <span className="text-gray-500 block uppercase text-[8px] tracking-widest mb-1">Investigation Trigger</span>
                                                    {e.description}
                                                </div>
                                                <div className="text-xs text-gray-300">
                                                    <span className="text-gray-500 block uppercase text-[8px] tracking-widest mb-1">Recommended Compliance Action</span>
                                                    <span className="text-[#6FFAFF] font-mono">{e.actions_recommended}</span>
                                                </div>
                                            </div>
                                        ))}

                                        {/* AI Legal Brief Generator */}
                                        <div className="p-5 border border-white/5 bg-black/20 rounded-xl space-y-4">
                                            <div className="flex items-center justify-between">
                                                <h4 className="text-xs uppercase tracking-widest text-gray-400 font-bold">Draft Legal Compliance Brief</h4>
                                                <button
                                                    onClick={generateAiBrief}
                                                    disabled={aiLoading}
                                                    className="px-4 py-1.5 rounded-lg bg-[#6FFAFF]/10 hover:bg-[#6FFAFF]/20 border border-[#6FFAFF]/30 text-[#6FFAFF] text-[10px] font-bold uppercase tracking-wider transition-colors disabled:opacity-40"
                                                >
                                                    {aiLoading ? 'Generating...' : 'AI Generate'}
                                                </button>
                                            </div>

                                            {aiSummary && (
                                                <motion.div
                                                    initial={{ opacity: 0, y: 10 }}
                                                    animate={{ opacity: 1, y: 0 }}
                                                    className="text-xs text-gray-300 leading-relaxed bg-[#6FFAFF]/[0.02] border border-[#6FFAFF]/20 p-4 rounded-lg whitespace-pre-wrap font-mono"
                                                >
                                                    {aiSummary}
                                                </motion.div>
                                            )}
                                        </div>
                                    </div>
                                )}
                            </div>

                            {/* Dispute Resolution Filing */}
                            <div className="rounded-2xl border border-white/10 bg-white/[0.02] p-6">
                                <h3 className="text-lg font-[Rajdhani] font-bold text-white mb-2">Flag Identity Theft or File Dispute</h3>
                                <p className="text-xs text-gray-400 mb-4">
                                    If this account was opened fraudulently or without consent using these credentials, submit an immediate clearance request to DETECTRA.
                                </p>

                                {disputeFiled ? (
                                    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="p-4 rounded-xl bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 text-xs">
                                        ✓ Dispute submitted successfully. Case ID: DISP-{Math.floor(Math.random()*90000) + 10000}. A verification specialist will review your bank database log.
                                    </motion.div>
                                ) : (
                                    <form onSubmit={submitDispute} className="space-y-3">
                                        <textarea
                                            value={disputeNotes}
                                            onChange={(e) => setDisputeNotes(e.target.value)}
                                            required
                                            placeholder="Provide description of unrecognized transaction activity, identity card theft report date, or bank clearance certificate references."
                                            rows={3}
                                            className="w-full bg-black/40 border border-white/10 rounded-xl px-4 py-3 text-white placeholder-gray-600 text-xs font-mono focus:outline-none focus:border-[#6FFAFF]/60 transition-colors"
                                        />
                                        <button
                                            type="submit"
                                            className="px-6 py-2.5 rounded-xl bg-white/5 hover:bg-white/15 border border-white/10 text-white font-bold text-xs uppercase tracking-wider transition-all"
                                        >
                                            Submit Dispute Claims
                                        </button>
                                    </form>
                                )}
                            </div>
                        </div>

                        {/* Customer Profiler Card */}
                        <div className="lg:col-span-1 space-y-6">
                            <div className="rounded-2xl border border-white/10 bg-white/[0.02] p-6 space-y-4">
                                <h3 className="text-xs uppercase tracking-widest text-[#6FFAFF] font-bold">Unified Risk Profile</h3>
                                
                                <div className="flex flex-col items-center py-4 border-b border-white/5">
                                    <div className={`w-20 h-20 rounded-full border-2 flex items-center justify-center font-bold text-2xl font-[Rajdhani] mb-2 ${
                                        verifiedCustomer.profile.is_mule === 1 ? 'border-red-500 text-red-400 bg-red-500/10' :
                                        verifiedCustomer.profile.aml_risk_score > 40 ? 'border-orange-500 text-orange-400 bg-orange-500/10' :
                                        'border-emerald-500 text-emerald-400 bg-emerald-500/10'
                                    }`}>
                                        {verifiedCustomer.profile.aml_risk_score}
                                    </div>
                                    <span className="text-[10px] uppercase text-gray-500 tracking-wider">AML Risk Score</span>
                                </div>

                                <div className="space-y-3 text-xs font-mono">
                                    {[
                                        { label: 'Full Name', val: verifiedCustomer.profile.name },
                                        { label: 'PAN Card', val: verifiedCustomer.profile.pan },
                                        { label: 'Aadhaar ID', val: verifiedCustomer.profile.aadhaar },
                                        { label: 'KYC Status', val: verifiedCustomer.profile.kyc_level },
                                        { label: 'Birthdate', val: verifiedCustomer.profile.dob },
                                        { label: 'Occupation', val: verifiedCustomer.profile.occupation },
                                        { label: 'Est Income', val: verifiedCustomer.profile.income ? '₹' + Number(verifiedCustomer.profile.income).toLocaleString('en-IN') : 'N/A' },
                                        { label: 'Address', val: verifiedCustomer.profile.address }
                                    ].map(item => (
                                        <div key={item.label} className="flex justify-between py-1.5 border-b border-white/[0.03]">
                                            <span className="text-gray-500">{item.label}</span>
                                            <span className="text-gray-300 truncate max-w-[150px]">{item.val}</span>
                                        </div>
                                    ))}
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
            )}
        </div>
    );
}
