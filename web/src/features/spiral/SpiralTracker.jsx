import React, { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { spiral as spiralApi } from '../../lib/api';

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
            <p className="text-sm text-gray-500 mt-2 max-w-2xl font-[Inter]">
                Forensic investigation center combining Markov steady-states, BFS multi-hop chains, and concentric depth layers to deliver high-accuracy compliance verdicts.
            </p>
        </div>
    );
}

// Presets have been removed as per user instruction.

export default function SpiralTracker() {
    const [activeTab, setActiveTab] = useState('lookup'); // 'lookup', 'global', or 'upload'
    
    // Lookup state
    const [searchId, setSearchId] = useState('');
    const [searching, setSearching] = useState(false);
    const [searchResult, setSearchResult] = useState(null);
    const [searchError, setSearchError] = useState('');
    
    // Global pipeline state
    const [results, setResults] = useState(null);
    const [summary, setSummary] = useState(null);
    const [selectedNetwork, setSelectedNetwork] = useState(null);
    const [running, setRunning] = useState(false);
    const [error, setError] = useState('');
    const [loadingGlobal, setLoadingGlobal] = useState(false);

    // Upload state
    const [file, setFile] = useState(null);
    const [uploading, setUploading] = useState(false);
    const [uploadSuccess, setUploadSuccess] = useState(null);
    const [uploadError, setUploadError] = useState('');

    const handleFileChange = (e) => {
        if (e.target.files && e.target.files[0]) {
            setFile(e.target.files[0]);
            setUploadSuccess(null);
            setUploadError('');
        }
    };

    const handleUpload = async (e) => {
        e.preventDefault();
        if (!file) return;

        setUploading(true);
        setUploadSuccess(null);
        setUploadError('');

        const formData = new FormData();
        formData.append('file', file);

        try {
            const data = await spiralApi.upload(formData);
            setUploadSuccess(data);
            setFile(null);
                
                // Clear any single search details and global results
                setSearchResult(null);
                setResults(null);
                setSummary(null);
                
                // Refresh global results in background
                try {
                    const fresh = await spiralApi.results();
                    setResults(fresh.networks || []);
                    setSummary(fresh.summary || null);
                } catch(e) {}
        } catch (err) {
            setUploadError(err.message || 'Network error occurred during CSV upload.');
        } finally {
            setUploading(false);
        }
    };

    // Load global results if available, and auto-verify active user's account
    useEffect(() => {
        setLoadingGlobal(true);
        spiralApi.results()
            .then(data => {
                setResults(data.networks || []);
                setSummary(data.summary || null);
                setLoadingGlobal(false);
            })
            .catch(() => {
                setLoadingGlobal(false);
            });

        const saved = sessionStorage.getItem('verified_customer');
        let initialTarget = 'AXIS9999';
        if (saved) {
            try {
                const parsed = JSON.parse(saved);
                if (parsed?.profile?.account_id) {
                    initialTarget = parsed.profile.account_id;
                }
            } catch (e) {}
        }
        handleSearch(initialTarget);
    }, []);

    const handleSearch = async (accountId) => {
        const id = (accountId || searchId).trim().toUpperCase();
        if (!id) return;
        
        setSearching(true);
        setSearchError('');
        setSearchResult(null);
        
        try {
            const data = await spiralApi.checkAccount(id);
            if (data.error) {
                setSearchError(data.error);
            } else {
                setSearchResult(data);
                // Also sync text input with preset click
                setSearchId(id);
            }
        } catch (e) {
            setSearchError(e.message || 'Failed to search account.');
        } finally {
            setSearching(false);
        }
    };

    const handleRunGlobal = async () => {
        setRunning(true);
        setError('');
        try {
            const data = await spiralApi.run();
            setResults(data.networks || []);
            setSummary(data.summary || null);
        } catch (e) {
            setError(e.message);
        } finally {
            setRunning(false);
        }
    };

    return (
        <div className="min-h-screen pt-28 pb-20 px-4 md:px-8 max-w-7xl mx-auto">
            <SectionHeader tag="Unified Forensic Engine" title="SPIRAL" highlight="TRACKING & TIMELINE" />

            {/* Navigation Tabs */}
            <div className="flex border-b border-white/10 mb-8 gap-6">
                <button
                    onClick={() => setActiveTab('lookup')}
                    className={`pb-4 text-xs font-bold uppercase tracking-widest transition-all relative ${activeTab === 'lookup' ? 'text-[#6FFAFF]' : 'text-gray-500 hover:text-white'}`}
                >
                    Account Verification Check
                    {activeTab === 'lookup' && (
                        <motion.div layoutId="activeTabUnderline" className="absolute bottom-0 left-0 right-0 h-[2px] bg-[#6FFAFF]" />
                    )}
                </button>
                <button
                    onClick={() => setActiveTab('global')}
                    className={`pb-4 text-xs font-bold uppercase tracking-widest transition-all relative ${activeTab === 'global' ? 'text-[#6FFAFF]' : 'text-gray-500 hover:text-white'}`}
                >
                    Global Network Summary
                    {activeTab === 'global' && (
                        <motion.div layoutId="activeTabUnderline" className="absolute bottom-0 left-0 right-0 h-[2px] bg-[#6FFAFF]" />
                    )}
                </button>
                <button
                    onClick={() => setActiveTab('upload')}
                    className={`pb-4 text-xs font-bold uppercase tracking-widest transition-all relative ${activeTab === 'upload' ? 'text-[#6FFAFF]' : 'text-gray-500 hover:text-white'}`}
                >
                    Upload Custom Dataset
                    {activeTab === 'upload' && (
                        <motion.div layoutId="activeTabUnderline" className="absolute bottom-0 left-0 right-0 h-[2px] bg-[#6FFAFF]" />
                    )}
                </button>
            </div>

            {activeTab === 'lookup' && (
                /* TAB 1: SINGLE ACCOUNT FORENSIC LOOKUP & TIMELINE */
                <div className="grid grid-cols-1 lg:grid-cols-4 gap-8">
                    {/* Left sidebar: Presets and Input */}
                    <div className="lg:col-span-1 space-y-6">
                        <div className="glass-panel p-5 rounded-2xl border border-white/10 bg-white/[0.02] shadow-xl">
                            <h3 className="text-[10px] font-bold uppercase tracking-widest text-[#6FFAFF] mb-4">Forensic Search</h3>
                            <div className="space-y-4">
                                <div>
                                    <label className="text-[10px] text-gray-400 uppercase tracking-wider mb-1.5 block">Account ID</label>
                                    <div className="flex gap-2">
                                        <input
                                            type="text"
                                            value={searchId}
                                            onChange={(e) => setSearchId(e.target.value)}
                                            placeholder="e.g. A089"
                                            className="w-full bg-black/40 border border-white/10 rounded-xl px-3 py-2.5 text-xs text-white font-mono placeholder-gray-600 focus:outline-none focus:border-[#6FFAFF]/50"
                                            onKeyDown={(e) => e.key === 'Enter' && handleSearch()}
                                        />
                                    </div>
                                </div>
                                <button
                                    onClick={() => handleSearch()}
                                    disabled={searching || !searchId}
                                    className="w-full py-2.5 rounded-xl bg-[#6FFAFF] hover:bg-[#50e3e8] text-black font-bold text-xs uppercase tracking-widest transition-all disabled:opacity-35"
                                >
                                    {searching ? 'Analyzing Graph...' : 'Verify Account'}
                                </button>
                            </div>
                        </div>

                        {/* Session Target */}
                        {sessionStorage.getItem('verified_customer') && (
                            <div className="glass-panel p-5 rounded-2xl border border-white/10 bg-white/[0.02]">
                                <h3 className="text-[10px] font-bold uppercase tracking-widest text-gray-500 mb-3">Verification Target</h3>
                                <button
                                    onClick={() => {
                                        try {
                                            const saved = JSON.parse(sessionStorage.getItem('verified_customer'));
                                            if (saved?.profile?.account_id) {
                                                handleSearch(saved.profile.account_id);
                                            }
                                        } catch (e) {}
                                    }}
                                    className="w-full text-left p-3 rounded-xl border border-[#6FFAFF]/20 bg-[#6FFAFF]/5 hover:bg-[#6FFAFF]/10 transition-all flex items-center justify-between"
                                >
                                    <span className="text-xs text-white font-mono font-bold">
                                        {JSON.parse(sessionStorage.getItem('verified_customer'))?.profile?.name}
                                    </span>
                                    <span className="text-[8px] px-2 py-0.5 rounded-full border border-yellow-500/30 text-yellow-400 font-bold uppercase tracking-wide">
                                        Verify Me
                                    </span>
                                </button>
                            </div>
                        )}
                        {/* Sample Test Accounts */}
                        <div className="glass-panel p-5 rounded-2xl border border-white/10 bg-white/[0.02]">
                            <h3 className="text-[10px] font-bold uppercase tracking-widest text-gray-500 mb-3">Demo Seed Accounts</h3>
                            <div className="space-y-2">
                                {[
                                    { id: 'AXIS9999', name: 'Entity A (Custom)' },
                                    { id: 'SBI1002', name: 'Entity B (Custom)' },
                                    { id: 'A4475', name: 'Entity C (Engineered)' },
                                    { id: 'A4728', name: 'Entity D (Engineered)' }
                                ].map((preset, idx) => (
                                    <button
                                        key={idx}
                                        onClick={() => handleSearch(preset.id)}
                                        className="w-full text-left p-3 rounded-xl border border-white/5 bg-white/5 hover:bg-white/10 transition-all flex items-center justify-between"
                                    >
                                        <div>
                                            <div className="text-xs text-white font-mono font-bold">{preset.id}</div>
                                            <div className="text-[9px] text-gray-500">{preset.name}</div>
                                        </div>
                                        <span className="text-[8px] px-2 py-0.5 rounded-full border border-gray-500/30 text-gray-400 font-bold uppercase tracking-wide">
                                            Test
                                        </span>
                                    </button>
                                ))}
                            </div>
                        </div>

                        {/* Analysis info card */}
                        <div className="p-4 rounded-xl border border-white/5 bg-black/20 text-[11px] text-gray-500 space-y-2 leading-relaxed">
                            <p className="font-bold text-[#6FFAFF]/70 uppercase tracking-widest text-[9px]">Pipeline Methodology</p>
                            <p>This panel triggers a targeted forensic audit. The engine loads the transaction graph, locates the seed node, runs dynamic BFS layer traversal, evaluates spiral mule ratios, and fetches the chronological account history.</p>
                        </div>
                    </div>

                    {/* Right core: Verdict, concentric graph, and timeline */}
                    <div className="lg:col-span-3 space-y-6">
                        <AnimatePresence mode="wait">
                            {searching && (
                                <motion.div
                                    initial={{ opacity: 0, y: 10 }}
                                    animate={{ opacity: 1, y: 0 }}
                                    exit={{ opacity: 0, y: -10 }}
                                    className="flex flex-col items-center justify-center py-20 gap-6 glass border border-white/10 rounded-2xl bg-white/[0.01]"
                                >
                                    <div className="relative w-20 h-20">
                                        {[0, 1, 2].map((i) => (
                                            <div
                                                key={i}
                                                className="absolute inset-0 rounded-full border border-[#6FFAFF] animate-ping"
                                                style={{ animationDelay: `${i * 0.5}s`, transform: `scale(${1 + i * 0.4})`, opacity: 0.3 - i * 0.08 }}
                                            />
                                        ))}
                                        <div className="absolute inset-0 flex items-center justify-center">
                                            <div className="w-4 h-4 rounded-full bg-[#6FFAFF] animate-pulse" />
                                        </div>
                                    </div>
                                    <div className="text-center">
                                        <h4 className="text-[#6FFAFF] font-[Rajdhani] font-bold tracking-widest text-sm uppercase">Traversing Multi-Hop Transaction Trails</h4>
                                        <p className="text-gray-500 text-xs mt-1">Calibrating Markov steady-states & computing spiral layers...</p>
                                    </div>
                                </motion.div>
                            )}

                            {searchError && (
                                <motion.div
                                    initial={{ opacity: 0 }}
                                    animate={{ opacity: 1 }}
                                    className="p-5 rounded-2xl border border-red-500/30 bg-red-500/10 text-red-400 font-mono text-xs"
                                >
                                    ⚠ Verification Failure: {searchError}
                                </motion.div>
                            )}

                            {!searching && !searchResult && !searchError && (
                                <motion.div
                                    initial={{ opacity: 0 }}
                                    animate={{ opacity: 1 }}
                                    className="flex flex-col items-center justify-center py-24 text-center border border-dashed border-white/10 rounded-2xl bg-black/10"
                                >
                                    <div className="w-12 h-12 rounded-full bg-white/5 flex items-center justify-center mb-4 text-[#6FFAFF]">
                                        🔎
                                    </div>
                                    <h4 className="text-sm font-bold text-gray-400 uppercase tracking-widest">No Account Checked</h4>
                                    <p className="text-xs text-gray-600 mt-1 max-w-sm">
                                        Enter an account ID or select one of the verification targets from the sidebar to compile a compliance profile.
                                    </p>
                                </motion.div>
                            )}

                            {!searching && searchResult && (
                                <motion.div
                                    initial={{ opacity: 0, y: 15 }}
                                    animate={{ opacity: 1, y: 0 }}
                                    className="space-y-6"
                                >
                                    {/* Verdict banner */}
                                    <div className={`p-6 rounded-2xl border shadow-2xl relative overflow-hidden transition-all ${
                                        searchResult.verdict === 'UNSAFE'
                                            ? 'border-red-500/30 bg-gradient-to-r from-red-950/20 via-red-900/10 to-transparent'
                                            : 'border-green-500/30 bg-gradient-to-r from-green-950/20 via-green-900/10 to-transparent'
                                    }`}>
                                        <div className="absolute right-0 top-0 h-full w-1/3 opacity-10 pointer-events-none flex items-center justify-end font-[Rajdhani] font-extrabold text-7xl pr-8">
                                            {searchResult.verdict}
                                        </div>
                                        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
                                            <div>
                                                <div className="flex items-center gap-3 mb-1">
                                                    <span className="text-xs text-gray-400 font-mono">ACCOUNT: {searchResult.account_id}</span>
                                                    <span className={`text-[9px] px-2 py-0.5 rounded-full border font-bold uppercase tracking-widest ${
                                                        searchResult.verdict === 'UNSAFE'
                                                            ? 'bg-red-500/20 text-red-400 border-red-500/30'
                                                            : 'bg-green-500/20 text-green-400 border-green-500/30'
                                                    }`}>
                                                        {searchResult.verdict === 'UNSAFE' ? 'UNSAFE / MULE CHAIN' : 'SAFE / CLEAN'}
                                                    </span>
                                                </div>
                                                <h3 className="text-2xl font-[Rajdhani] font-bold text-white tracking-wide">
                                                    Compliance Verdict: {searchResult.verdict === 'UNSAFE' ? 'WARNING - HIGH RISK' : 'APPROVED - SECURE'}
                                                </h3>
                                                <p className="text-xs text-gray-400 mt-1 leading-relaxed max-w-xl">
                                                    {searchResult.reason}
                                                </p>
                                            </div>

                                            {/* Key Accuracy/Confidence Metrics */}
                                            <div className="flex gap-4 border-l border-white/10 pl-0 md:pl-6">
                                                <div>
                                                    <div className="text-[9px] uppercase tracking-wider text-gray-500 mb-0.5">Confidence</div>
                                                    <div className={`text-xl font-bold font-[Rajdhani] ${searchResult.verdict === 'UNSAFE' ? 'text-red-400' : 'text-green-400'}`}>
                                                        {searchResult.accuracy}%
                                                    </div>
                                                </div>
                                                <div>
                                                    <div className="text-[9px] uppercase tracking-wider text-gray-500 mb-0.5">Anomaly Score</div>
                                                    <div className="text-xl font-bold font-[Rajdhani] text-white">
                                                        {searchResult.anomaly_score.toFixed(4)}
                                                    </div>
                                                </div>
                                            </div>
                                        </div>
                                    </div>

                                    {/* Bank Account Details */}
                                    {searchResult.bank_details && (
                                        <div className="glass-panel p-5 rounded-2xl border border-white/10 bg-white/[0.02] shadow-xl grid grid-cols-2 md:grid-cols-5 gap-4">
                                            <div>
                                                <div className="text-[9px] uppercase tracking-wider text-gray-500 mb-0.5 font-[Inter]">Customer Name</div>
                                                <div className="text-xs font-bold text-white font-[Inter]">{searchResult.bank_details.name || 'N/A'}</div>
                                            </div>
                                            <div>
                                                <div className="text-[9px] uppercase tracking-wider text-gray-500 mb-0.5 font-[Inter]">Bank / Branch</div>
                                                <div className="text-xs font-bold text-white font-[Inter]">{searchResult.bank_details.bank || 'N/A'} - {searchResult.bank_details.branchcode || 'N/A'}</div>
                                            </div>
                                            <div>
                                                <div className="text-[9px] uppercase tracking-wider text-gray-500 mb-0.5 font-[Inter]">Account / Phone</div>
                                                <div className="text-xs font-bold text-white font-[Inter]">{searchResult.bank_details.accounttype || 'N/A'} / {searchResult.bank_details.phonenumber || 'N/A'}</div>
                                            </div>
                                            <div>
                                                <div className="text-[9px] uppercase tracking-wider text-gray-500 mb-0.5 font-[Inter]">Account Balance</div>
                                                <div className="text-xs font-bold text-[#6FFAFF] font-[Inter]">₹{parseFloat(searchResult.bank_details.balanceafter || 0).toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2})}</div>
                                            </div>
                                            <div>
                                                <div className="text-[9px] uppercase tracking-wider text-gray-500 mb-0.5 font-[Inter]">Bank Risk Profile</div>
                                                <div className="flex items-center gap-1.5 mt-0.5">
                                                    <span className={`text-[9px] px-2 py-0.5 rounded-full border font-bold uppercase tracking-wider font-[Inter] ${
                                                        searchResult.bank_details.riskcategory?.toLowerCase().includes('mule') || searchResult.bank_details.riskcategory?.toLowerCase().includes('high')
                                                            ? 'bg-red-500/20 text-red-400 border-red-500/30'
                                                            : searchResult.bank_details.riskcategory?.toLowerCase().includes('medium')
                                                            ? 'bg-yellow-500/20 text-yellow-400 border-yellow-500/30'
                                                            : 'bg-green-500/20 text-green-400 border-green-500/30'
                                                    }`}>
                                                        {searchResult.bank_details.riskcategory || 'SAFE'}
                                                    </span>
                                                </div>
                                            </div>
                                        </div>
                                    )}

                                    {/* Core Forensic Data Split: Spiral Graph vs Timeline */}
                                    <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
                                        
                                        {/* Left: SVG Concentric BFS Graph (5 columns) */}
                                        <div className="lg:col-span-5 rounded-2xl border border-white/10 bg-white/[0.01] p-5">
                                            <h4 className="text-[10px] font-bold uppercase tracking-widest text-[#6FFAFF] mb-4">BFS Concentric Layers</h4>
                                            
                                            {searchResult.spirals && searchResult.spirals.length > 0 ? (
                                                <div className="space-y-4">
                                                    <div className="flex items-center justify-center bg-black/40 rounded-2xl border border-white/5 p-2 aspect-square relative">
                                                        <ConcentricSpiralGraph 
                                                            spirals={searchResult.spirals} 
                                                            seedId={searchResult.account_id}
                                                            onNodeClick={(id) => handleSearch(id)}
                                                        />
                                                    </div>
                                                    <div className="space-y-2">
                                                        {searchResult.spirals.map((layer, li) => (
                                                            <div key={li} className="flex items-center justify-between text-xs py-1 border-b border-white/5">
                                                                <span className="text-gray-400 font-mono">Spiral {layer.depth} (Depth {layer.depth})</span>
                                                                <div className="flex items-center gap-2">
                                                                    <span className="text-gray-500 text-[10px]">{layer.nodes.length} nodes</span>
                                                                    <span className={`text-[8px] px-1.5 py-0.5 rounded border font-bold uppercase tracking-wide ${
                                                                        layer.has_mule 
                                                                            ? 'bg-red-500/10 text-red-400 border-red-500/20' 
                                                                            : 'bg-green-500/10 text-green-400 border-green-500/20'
                                                                    }`}>
                                                                        {layer.has_mule ? 'HAS MULE' : 'CLEAN'}
                                                                    </span>
                                                                </div>
                                                            </div>
                                                        ))}
                                                    </div>
                                                </div>
                                            ) : (
                                                <div className="flex flex-col items-center justify-center py-16 text-center text-gray-500 text-xs">
                                                    <div className="text-2xl mb-2">🧊</div>
                                                    <span>No concentric layers detected.</span>
                                                    <span className="text-[10px] text-gray-600 mt-0.5">Markov classified this as isolated normal activity.</span>
                                                </div>
                                            )}
                                        </div>

                                        {/* Right: Timeline (7 columns) */}
                                        <div className="lg:col-span-7 rounded-2xl border border-white/10 bg-white/[0.01] p-5">
                                            <h4 className="text-[10px] font-bold uppercase tracking-widest text-[#6FFAFF] mb-4">Chronological Risk Timeline</h4>
                                            
                                            {searchResult.timeline && searchResult.timeline.length > 0 ? (
                                                <div className="max-h-[500px] overflow-y-auto pr-2 custom-scrollbar space-y-4">
                                                    <div className="relative border-l border-white/10 ml-3.5 pl-6 space-y-6 py-2">
                                                        {searchResult.timeline.map((event, ei) => {
                                                            let severityColor = 'border-white/20 text-gray-400 bg-white/5';
                                                            let ringColor = 'bg-gray-700 ring-gray-900/30';
                                                            
                                                            if (event.severity === 'critical') {
                                                                severityColor = 'border-red-500/30 text-red-400 bg-red-500/5';
                                                                ringColor = 'bg-red-500 ring-red-500/20';
                                                            } else if (event.severity === 'high') {
                                                                severityColor = 'border-orange-500/30 text-orange-400 bg-orange-500/5';
                                                                ringColor = 'bg-orange-500 ring-orange-500/20';
                                                            } else if (event.severity === 'medium') {
                                                                severityColor = 'border-yellow-500/30 text-yellow-400 bg-yellow-500/5';
                                                                ringColor = 'bg-yellow-500 ring-yellow-500/20';
                                                            } else if (event.severity === 'low') {
                                                                severityColor = 'border-green-500/30 text-green-400 bg-green-500/5';
                                                                ringColor = 'bg-green-500 ring-green-500/20';
                                                            }

                                                            return (
                                                                <div key={ei} className="relative group">
                                                                    {/* Timeline bullet */}
                                                                    <div className={`absolute -left-[31px] top-1.5 w-3.5 h-3.5 rounded-full ring-4 ${ringColor} transition-all duration-300 group-hover:scale-125`} />
                                                                    
                                                                    <div className={`p-4 rounded-xl border ${severityColor} transition-all duration-300 hover:bg-white/[0.02]`}>
                                                                        <div className="flex justify-between items-start gap-2 mb-1.5">
                                                                            <span className="text-xs font-bold text-white tracking-wide">{event.title}</span>
                                                                            {event.timestamp && (
                                                                                <span className="text-[9px] text-gray-500 font-mono">{new Date(event.timestamp).toLocaleDateString()}</span>
                                                                            )}
                                                                        </div>
                                                                        <p className="text-[11px] text-gray-400 leading-relaxed">{event.description}</p>
                                                                        
                                                                        {event.type === 'markov_classification' && event.data && (
                                                                            <div className="grid grid-cols-2 sm:grid-cols-5 gap-1.5 mt-3 pt-2.5 border-t border-white/5 text-[9px] text-gray-500 font-mono">
                                                                                <div>S1 (Norm): {event.data.states?.S1_normal?.toFixed(3)}</div>
                                                                                <div>S2 (In): {event.data.states?.S2_inflow?.toFixed(3)}</div>
                                                                                <div>S3 (Out): {event.data.states?.S3_outflow?.toFixed(3)}</div>
                                                                                <div>S4 (Vel): {event.data.states?.S4_velocity?.toFixed(3)}</div>
                                                                                <div>S5 (Dorm): {event.data.states?.S5_dormant?.toFixed(3)}</div>
                                                                            </div>
                                                                        )}

                                                                        {event.type === 'transaction' && event.data && (
                                                                            <div className="flex justify-between items-center mt-2.5 pt-2 border-t border-white/5 text-[10px] font-mono text-gray-500">
                                                                                <span>Type: Transitive Flow</span>
                                                                                <span className={event.data.direction === 'out' ? 'text-red-400' : 'text-green-400'}>
                                                                                    {event.data.direction === 'out' ? 'Debit (→ Outflow)' : 'Credit (← Inflow)'}
                                                                                </span>
                                                                            </div>
                                                                        )}
                                                                    </div>
                                                                </div>
                                                            );
                                                        })}
                                                    </div>
                                                </div>
                                            ) : (
                                                <div className="flex flex-col items-center justify-center py-24 text-center text-gray-600 text-xs">
                                                    No timeline events found for this account.
                                                </div>
                                            )}
                                        </div>
                                    </div>
                                </motion.div>
                            )}
                        </AnimatePresence>
                    </div>
                </div>
            )}

            {activeTab === 'global' && (
                /* TAB 2: GLOBAL PIPELINE OVERVIEW */
                <div className="space-y-6">
                    {/* Run button */}
                    <div className="flex items-center gap-4 mb-6">
                        <button onClick={handleRunGlobal} disabled={running}
                            className="px-7 py-3 rounded-xl bg-[#6FFAFF]/10 border border-[#6FFAFF]/30 text-[#6FFAFF] text-xs font-bold uppercase tracking-widest hover:bg-[#6FFAFF] hover:text-black transition-all disabled:opacity-30">
                            {running ? 'Running Spiral Traversal...' : 'Run Spiral Pipeline'}
                        </button>
                        {results && (
                            <span className="text-xs text-gray-500 font-mono">
                                {results.length} total chains mapped
                            </span>
                        )}
                    </div>

                    {error && (
                        <div className="p-4 rounded-xl border border-red-500/30 bg-red-500/10">
                            <p className="text-red-400 text-sm font-mono">⚠ Pipeline Error: {error}</p>
                        </div>
                    )}

                    {/* Running animation */}
                    {running && (
                        <div className="flex flex-col items-center py-20 gap-6">
                            <div className="relative w-20 h-20">
                                {[0, 1, 2, 3].map(i => (
                                    <div key={i}
                                        className="absolute inset-0 rounded-full border border-[#6FFAFF] animate-ping"
                                        style={{ animationDelay: `${i * 0.4}s`, transform: `scale(${1 + i * 0.3})`, opacity: 0.3 - i * 0.07 }}
                                    />
                                ))}
                                <div className="absolute inset-0 flex items-center justify-center">
                                    <span className="text-[#6FFAFF] font-bold text-xs tracking-widest font-[Rajdhani]">BFS</span>
                                </div>
                            </div>
                            <div className="text-center">
                                <p className="text-[#6FFAFF] font-[Rajdhani] font-bold tracking-widest text-sm uppercase">CALIBRATING PIPELINE STEPS</p>
                                <p className="text-gray-500 text-[11px] mt-1">Traversing transaction graphs from Markov seed nodes...</p>
                            </div>
                        </div>
                    )}

                    {/* Global summary stats */}
                    {!running && results && summary && (
                        <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
                            <div className="bg-black/40 rounded-xl px-4 py-3 border border-white/5">
                                <div className="text-[9px] uppercase tracking-wider text-gray-500 mb-1">Total Networks</div>
                                <div className="text-xl font-bold font-[Rajdhani] text-[#6FFAFF]">{summary.total_networks ?? results.length}</div>
                            </div>
                            <div className="bg-black/40 rounded-xl px-4 py-3 border border-red-500/20">
                                <div className="text-[9px] uppercase tracking-wider text-gray-500 mb-1">⚑ Mule Networks</div>
                                <div className="text-xl font-bold font-[Rajdhani] text-red-400">{summary.mule_networks ?? 0}</div>
                            </div>
                            <div className="bg-black/40 rounded-xl px-4 py-3 border border-green-500/20">
                                <div className="text-[9px] uppercase tracking-wider text-gray-500 mb-1">✓ Clean Networks</div>
                                <div className="text-xl font-bold font-[Rajdhani] text-green-400">{summary.clean_networks ?? 0}</div>
                            </div>
                            <div className="bg-black/40 rounded-xl px-4 py-3 border border-white/5">
                                <div className="text-[9px] uppercase tracking-wider text-gray-500 mb-1">Seeds Skipped</div>
                                <div className="text-xl font-bold font-[Rajdhani] text-white">{summary.seeds_skipped ?? 0}</div>
                            </div>
                            <div className="bg-black/40 rounded-xl px-4 py-3 border border-white/5">
                                <div className="text-[9px] uppercase tracking-wider text-gray-500 mb-1">Nodes Covered</div>
                                <div className="text-xl font-bold font-[Rajdhani] text-white">{summary.total_nodes_covered ?? 0}</div>
                            </div>
                        </div>
                    )}

                    {/* Global list & detailed views */}
                    {!running && results && results.length > 0 && (
                        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                            {/* Left list */}
                            <div className="lg:col-span-1 rounded-2xl border border-white/10 bg-white/[0.01] p-4 max-h-[60vh] overflow-y-auto custom-scrollbar">
                                <h3 className="text-[10px] font-bold uppercase tracking-widest text-[#6FFAFF] mb-3">Chains Identified</h3>
                                <div className="space-y-1">
                                    {results.map((n, i) => (
                                        <button key={i} onClick={() => setSelectedNetwork(i)}
                                            className={`w-full text-left px-3 py-2.5 rounded-xl transition-all border ${selectedNetwork === i ? 'bg-[#6FFAFF]/10 border-[#6FFAFF]/30' : 'hover:bg-white/5 border-transparent'}`}>
                                            <div className="flex items-center justify-between">
                                                <div className="flex items-center gap-2">
                                                    <span className="text-xs font-mono text-gray-500">#{n.network_idx ?? i + 1}</span>
                                                    <span className="text-xs text-white font-mono">{n.seed}</span>
                                                </div>
                                                <span className={`text-[8px] px-2 py-0.5 rounded-full border font-bold uppercase tracking-wider ${
                                                    n.verdict === 'MULE'
                                                        ? 'bg-red-500/15 text-red-400 border-red-500/30'
                                                        : 'bg-green-500/15 text-green-400 border-green-500/30'
                                                }`}>
                                                    {n.verdict}
                                                </span>
                                            </div>
                                            <div className="text-[9px] text-gray-500 mt-1 font-mono">{n.total_nodes} network nodes</div>
                                        </button>
                                    ))}
                                </div>
                            </div>

                            {/* Right detailed view */}
                            <div className="lg:col-span-2 rounded-2xl border border-white/10 bg-white/[0.01] p-6">
                                {selectedNetwork !== null && results[selectedNetwork] ? (() => {
                                    const net = results[selectedNetwork];
                                    return (
                                        <div className="space-y-6">
                                            <div className="flex items-center justify-between border-b border-white/5 pb-4">
                                                <div>
                                                    <h3 className="text-lg font-[Rajdhani] font-bold text-white tracking-wide">
                                                        Network Trail <span className="text-[#6FFAFF]">#{net.network_idx ?? selectedNetwork + 1}</span>
                                                    </h3>
                                                    <span className="text-xs text-gray-400 font-mono">Seed: {net.seed}</span>
                                                </div>
                                                <span className={`text-[9px] px-3 py-1 rounded-full border font-bold uppercase tracking-wider ${
                                                    net.verdict === 'MULE'
                                                        ? 'bg-red-500/20 text-red-400 border-red-500/30'
                                                        : 'bg-green-500/20 text-green-400 border-green-500/30'
                                                }`}>
                                                    {net.verdict === 'MULE' ? 'MULE CHAIN' : 'CLEAN NETWORK'}
                                                </span>
                                            </div>

                                            {net.reason && (
                                                <div className="text-xs text-gray-400 px-4 py-3 rounded-xl bg-black/20 border border-white/5 leading-relaxed">
                                                    <span className="text-[#6FFAFF] font-bold uppercase tracking-wider text-[9px] mr-1 block mb-1">Decision Reason:</span> 
                                                    {net.reason}
                                                </div>
                                            )}

                                            <div className="space-y-3">
                                                {(net.spirals || []).map((spiral, si) => (
                                                    <div key={si} className={`rounded-xl border p-4 ${
                                                        spiral.has_mule 
                                                            ? 'border-red-500/20 bg-red-500/[0.02]' 
                                                            : 'border-green-500/20 bg-green-500/[0.02]'
                                                    }`}>
                                                        <div className="flex items-center justify-between mb-2">
                                                            <div className="flex items-center gap-2">
                                                                <span className="text-xs font-bold text-white">Spiral Layer {spiral.depth}</span>
                                                                <span className="text-[10px] text-gray-500">({spiral.nodes?.length} nodes)</span>
                                                            </div>
                                                            <span className={`text-[8px] px-2 py-0.5 rounded border font-bold uppercase tracking-wider ${
                                                                spiral.has_mule
                                                                    ? 'bg-red-500/20 text-red-400 border-red-500/30'
                                                                    : 'bg-green-500/20 text-green-400 border-green-500/30'
                                                            }`}>
                                                                {spiral.has_mule ? 'Mule Flagged' : 'Clean'}
                                                            </span>
                                                        </div>
                                                        <div className="flex flex-wrap gap-1.5">
                                                            {spiral.nodes?.slice(0, 15).map((node, ni) => (
                                                                <span key={ni} className={`text-[10px] font-mono px-2 py-1 rounded border ${
                                                                    node.is_mule
                                                                        ? 'bg-red-500/15 text-red-400 border-red-500/20'
                                                                        : 'bg-white/5 text-gray-400 border-white/5'
                                                                }`}>
                                                                    {node.account_id}
                                                                </span>
                                                            ))}
                                                            {spiral.nodes?.length > 15 && (
                                                                <span className="text-[10px] text-gray-500 self-center pl-1 font-mono">
                                                                    +{spiral.nodes.length - 15} more
                                                                </span>
                                                            )}
                                                        </div>
                                                    </div>
                                                ))}
                                            </div>
                                        </div>
                                    );
                                })() : (
                                    <div className="flex items-center justify-center h-48 text-gray-600 text-xs uppercase tracking-widest border border-dashed border-white/5 rounded-xl bg-black/10">
                                        Select a chain from the registry to explore layers
                                    </div>
                                )}
                            </div>
                        </div>
                    )}
                </div>
            )}

            {activeTab === 'upload' && (
                <motion.div
                    initial={{ opacity: 0, y: 15 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="grid grid-cols-1 lg:grid-cols-3 gap-8"
                >
                    {/* Left 2 Cols: Drag & Drop Upload Zone */}
                    <div className="lg:col-span-2 space-y-6">
                        <div className="glass-panel p-8 rounded-2xl border border-white/10 bg-white/[0.02] shadow-xl text-center">
                            <h3 className="text-sm font-bold uppercase tracking-wider text-[#6FFAFF] mb-6 font-[Rajdhani]">Upload Custom Dataset</h3>
                            
                            <form onSubmit={handleUpload} className="space-y-6">
                                <div className="border-2 border-dashed border-white/10 hover:border-[#6FFAFF]/30 rounded-2xl p-10 bg-black/30 hover:bg-black/50 transition-all flex flex-col items-center justify-center cursor-pointer relative">
                                    <input 
                                        type="file" 
                                        accept=".csv" 
                                        onChange={handleFileChange}
                                        className="absolute inset-0 w-full h-full opacity-0 cursor-pointer"
                                        id="csv-file-input"
                                    />
                                    <div className="w-12 h-12 rounded-full bg-[#6FFAFF]/10 flex items-center justify-center mb-4">
                                        <svg className="w-6 h-6 text-[#6FFAFF]" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12" />
                                        </svg>
                                    </div>
                                    <p className="text-xs text-white font-medium mb-1">
                                        {file ? file.name : 'Select or drag and drop transaction CSV file'}
                                    </p>
                                    <p className="text-[10px] text-gray-500">
                                        {file ? `${(file.size / 1024).toFixed(1)} KB` : 'Maximum file size: 50MB'}
                                    </p>
                                </div>

                                {uploadError && (
                                    <div className="p-4 rounded-xl border border-red-500/30 bg-red-500/10 text-left">
                                        <p className="text-red-400 text-xs font-mono">⚠ Upload Error: {uploadError}</p>
                                    </div>
                                )}

                                {uploadSuccess && (
                                    <div className="p-4 rounded-xl border border-green-500/30 bg-green-500/10 text-left space-y-2">
                                        <p className="text-green-400 text-xs font-bold font-mono">✓ Success: {uploadSuccess.message}</p>
                                        <div className="grid grid-cols-2 gap-2 pt-1 border-t border-green-500/10 text-[9px] text-gray-400 font-mono">
                                            <div>Rows Ingested: {uploadSuccess.rows}</div>
                                            <div>Columns Detected: {uploadSuccess.columns_detected?.join(', ')}</div>
                                        </div>
                                    </div>
                                )}

                                <button
                                    type="submit"
                                    disabled={uploading || !file}
                                    className="px-8 py-3 rounded-xl bg-[#6FFAFF]/15 hover:bg-[#6FFAFF] border border-[#6FFAFF]/30 text-[#6FFAFF] hover:text-black font-bold text-xs uppercase tracking-widest transition-all disabled:opacity-30 disabled:cursor-not-allowed"
                                >
                                    {uploading ? 'Processing & Analyzing...' : 'Upload & Integrate'}
                                </button>
                            </form>
                        </div>
                    </div>

                    {/* Right 1 Col: Data Schema Requirements */}
                    <div className="lg:col-span-1 space-y-6">
                        <div className="glass-panel p-6 rounded-2xl border border-white/10 bg-white/[0.02] space-y-5">
                            <div>
                                <h4 className="text-[10px] font-bold uppercase tracking-widest text-[#6FFAFF] mb-2 font-[Rajdhani]">Required CSV Schema</h4>
                                <p className="text-[11px] text-gray-400 leading-relaxed font-[Inter]">
                                    The Spiral Tracking analysis pipeline supports two primary transactional data schemas. Ensure your CSV headers match either of the structures below:
                                </p>
                            </div>

                            <div className="space-y-4 pt-2 border-t border-white/5 font-[Inter]">
                                <div>
                                    <div className="text-[9px] font-bold uppercase tracking-wider text-gray-300 font-mono mb-1.5">Format A: sender/receiver</div>
                                    <table className="w-full text-[9px] font-mono text-gray-500 border border-white/5 rounded-lg overflow-hidden">
                                        <thead>
                                            <tr className="bg-white/5 text-gray-300">
                                                <th className="px-2 py-1 text-left border-b border-white/5">Column</th>
                                                <th className="px-2 py-1 text-left border-b border-white/5">Sample</th>
                                            </tr>
                                        </thead>
                                        <tbody>
                                            <tr>
                                                <td className="px-2 py-1 border-b border-white/5 text-white">sender</td>
                                                <td className="px-2 py-1 border-b border-white/5">AXIS1001</td>
                                            </tr>
                                            <tr>
                                                <td className="px-2 py-1 border-b border-white/5 text-white">receiver</td>
                                                <td className="px-2 py-1 border-b border-white/5">SBI2002</td>
                                            </tr>
                                            <tr>
                                                <td className="px-2 py-1 border-b border-white/5 text-white">direction</td>
                                                <td className="px-2 py-1 border-b border-white/5">out / in</td>
                                            </tr>
                                            <tr>
                                                <td className="px-2 py-1 border-b border-white/5 text-white">amount</td>
                                                <td className="px-2 py-1 border-b border-white/5">12500.50</td>
                                            </tr>
                                            <tr>
                                                <td className="px-2 py-1 border-b border-white/5 text-white">timestamp</td>
                                                <td className="px-2 py-1 border-b border-white/5">2026-06-04 14:00</td>
                                            </tr>
                                            <tr>
                                                <td className="px-2 py-1 text-white">label</td>
                                                <td className="px-2 py-1">mule / normal</td>
                                            </tr>
                                        </tbody>
                                    </table>
                                </div>

                                <div className="pt-2 border-t border-white/5">
                                    <div className="text-[9px] font-bold uppercase tracking-wider text-gray-300 font-mono mb-1.5">Format B: account_id/counterparty</div>
                                    <table className="w-full text-[9px] font-mono text-gray-500 border border-white/5 rounded-lg overflow-hidden font-[Inter]">
                                        <thead>
                                            <tr className="bg-white/5 text-gray-300">
                                                <th className="px-2 py-1 text-left border-b border-white/5">Column</th>
                                                <th className="px-2 py-1 text-left border-b border-white/5">Sample</th>
                                            </tr>
                                        </thead>
                                        <tbody>
                                            <tr>
                                                <td className="px-2 py-1 border-b border-white/5 text-white">account_id</td>
                                                <td className="px-2 py-1 border-b border-white/5">AXIS1001</td>
                                            </tr>
                                            <tr>
                                                <td className="px-2 py-1 border-b border-white/5 text-white">counterparty</td>
                                                <td className="px-2 py-1 border-b border-white/5">SBI2002</td>
                                            </tr>
                                            <tr>
                                                <td className="px-2 py-1 border-b border-white/5 text-white">direction</td>
                                                <td className="px-2 py-1 border-b border-white/5">out / in</td>
                                            </tr>
                                            <tr>
                                                <td className="px-2 py-1 border-b border-white/5 text-white">amount</td>
                                                <td className="px-2 py-1 border-b border-white/5">12500.50</td>
                                            </tr>
                                            <tr>
                                                <td className="px-2 py-1 border-b border-white/5 text-white">timestamp</td>
                                                <td className="px-2 py-1 border-b border-white/5">2026-06-04 14:00</td>
                                            </tr>
                                            <tr>
                                                <td className="px-2 py-1 text-white">label</td>
                                                <td className="px-2 py-1">mule / normal</td>
                                            </tr>
                                        </tbody>
                                    </table>
                                </div>

                                <div className="pt-2 border-t border-white/5">
                                    <div className="text-[9px] font-bold uppercase tracking-wider text-gray-300 font-mono mb-1.5">Format C: AccountID/CounterpartyAccount (Engineered)</div>
                                    <table className="w-full text-[9px] font-mono text-gray-500 border border-white/5 rounded-lg overflow-hidden font-[Inter]">
                                        <thead>
                                            <tr className="bg-white/5 text-gray-300">
                                                <th className="px-2 py-1 text-left border-b border-white/5">Column</th>
                                                <th className="px-2 py-1 text-left border-b border-white/5">Sample</th>
                                            </tr>
                                        </thead>
                                        <tbody>
                                            <tr>
                                                <td className="px-2 py-1 border-b border-white/5 text-white">AccountID</td>
                                                <td className="px-2 py-1 border-b border-white/5">AXIS97100717</td>
                                            </tr>
                                            <tr>
                                                <td className="px-2 py-1 border-b border-white/5 text-white">CounterpartyAccount</td>
                                                <td className="px-2 py-1 border-b border-white/5">SBI34704504</td>
                                            </tr>
                                            <tr>
                                                <td className="px-2 py-1 border-b border-white/5 text-white">TxnType</td>
                                                <td className="px-2 py-1 border-b border-white/5">Debit / Credit</td>
                                            </tr>
                                            <tr>
                                                <td className="px-2 py-1 border-b border-white/5 text-white">Amount</td>
                                                <td className="px-2 py-1 border-b border-white/5">50000.00</td>
                                            </tr>
                                            <tr>
                                                <td className="px-2 py-1 border-b border-white/5 text-white">transaction_timestamp</td>
                                                <td className="px-2 py-1 border-b border-white/5">2026-06-04 15:30</td>
                                            </tr>
                                            <tr>
                                                <td className="px-2 py-1 text-white">Label</td>
                                                <td className="px-2 py-1">1 / 0</td>
                                            </tr>
                                        </tbody>
                                    </table>
                                </div>
                            </div>
                        </div>
                    </div>
                </motion.div>
            )}
        </div>
    );
}

/* 
  Concentric BFS Spiral Graph Component
  Computes radial placements for nodes in concentric rings based on depth layer indices.
*/
function ConcentricSpiralGraph({ spirals, seedId, onNodeClick }) {
    const size = 320;
    const center = size / 2;
    const maxRadius = size / 2 - 25;
    
    // Distribute spirals on radial levels
    const totalLevels = spirals.length;
    const radiusStep = maxRadius / Math.max(totalLevels, 1);
    
    const elements = [];
    
    // Draw center node (Seed)
    elements.push(
        <g key="center-group" className="cursor-pointer" onClick={() => onNodeClick(seedId)}>
            <circle 
                cx={center} 
                cy={center} 
                r="12" 
                className="fill-[#6FFAFF] stroke-white/20 stroke-2 ring-4 ring-[#6FFAFF]/20 animate-pulse" 
            />
            <text 
                x={center} 
                y={center + 25} 
                textAnchor="middle" 
                className="fill-white text-[9px] font-mono font-bold"
            >
                {seedId}
            </text>
        </g>
    );

    // Render concentric ring lines
    spirals.forEach((layer, li) => {
        const radius = (li + 1) * radiusStep;
        elements.push(
            <circle
                key={`ring-${li}`}
                cx={center}
                cy={center}
                r={radius}
                className="fill-none stroke-white/10 stroke-1 stroke-dasharray-[2,4]"
                style={{ strokeDasharray: '4 4' }}
            />
        );
    });

    // Draw nodes on rings
    spirals.forEach((layer, li) => {
        const radius = (li + 1) * radiusStep;
        const nodes = layer.nodes || [];
        const count = nodes.length;
        
        nodes.forEach((node, ni) => {
            // Distribute nodes evenly on the circumference of this layer
            const angle = (ni * 2 * Math.PI) / count - Math.PI / 2;
            const x = center + radius * Math.cos(angle);
            const y = center + radius * Math.sin(angle);
            
            // Draw connecting flow line from center
            elements.push(
                <line 
                    key={`line-${li}-${ni}`}
                    x1={center}
                    y1={center}
                    x2={x}
                    y2={y}
                    className="stroke-white/5 stroke-[0.5]"
                />
            );

            // Node dot
            const isMule = node.is_mule;
            const nodeColor = isMule ? 'fill-red-500 stroke-red-500/30' : 'fill-cyan-400 stroke-cyan-400/30';
            
            elements.push(
                <g 
                    key={`node-${li}-${ni}`} 
                    className="cursor-pointer group" 
                    onClick={() => onNodeClick(node.account_id)}
                >
                    <circle
                        cx={x}
                        cy={y}
                        r="6"
                        className={`${nodeColor} stroke-2 transition-all hover:scale-150`}
                    />
                    {/* Tooltip or Label */}
                    <text
                        x={x}
                        y={y - 10}
                        textAnchor="middle"
                        className="fill-gray-400 text-[8px] font-mono opacity-0 group-hover:opacity-100 transition-opacity bg-black pointer-events-none"
                    >
                        {node.account_id}
                    </text>
                </g>
            );
        });
    });

    return (
        <svg width="100%" height="100%" viewBox={`0 0 ${size} ${size}`} className="max-w-[340px]">
            <defs>
                <radialGradient id="centerGlow" cx="50%" cy="50%" r="50%">
                    <stop offset="0%" stopColor="#6FFAFF" stopOpacity="0.4" />
                    <stop offset="100%" stopColor="#6FFAFF" stopOpacity="0" />
                </radialGradient>
            </defs>
            <circle cx={center} cy={center} r={maxRadius} fill="url(#centerGlow)" className="pointer-events-none" />
            {elements}
        </svg>
    );
}
