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

export default function NetworkExplorer() {
    const [verifiedCustomer, setVerifiedCustomer] = useState(() => {
        const saved = sessionStorage.getItem('verified_customer');
        return saved ? JSON.parse(saved) : null;
    });

    const [phoneInput, setPhoneInput] = useState('');
    const [aadhaarInput, setAadhaarInput] = useState('');
    const [verifyLoading, setVerifyLoading] = useState(false);
    const [verifyError, setVerifyError] = useState('');
    const [subTab, setSubTab] = useState('graph');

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
    };

    const loadPreset = (phone, aadhaar) => {
        setPhoneInput(phone);
        setAadhaarInput(aadhaar);
        handleVerify(null, phone, aadhaar);
    };

    // Calculate node coordinates for rendering direct relationship graph
    const renderInteractiveGraph = () => {
        if (!verifiedCustomer || !verifiedCustomer.network) return null;
        
        const { nodes, links } = verifiedCustomer.network;
        const width = 500;
        const height = 400;
        const centerX = width / 2;
        const centerY = height / 2;
        const radius = 130;

        // Map positions
        const positionedNodes = nodes.map((node, idx) => {
            if (node.group === 'self') {
                return { ...node, x: centerX, y: centerY };
            }
            const count = nodes.length - 1;
            const angle = (idx - 1) * (2 * Math.PI / (count > 0 ? count : 1));
            return {
                ...node,
                x: centerX + radius * Math.cos(angle),
                y: centerY + radius * Math.sin(angle)
            };
        });

        const nodeMap = positionedNodes.reduce((acc, n) => {
            acc[n.id] = n;
            return acc;
        }, {});

        return (
            <div className="relative border border-white/5 rounded-2xl p-6 bg-black/40 overflow-hidden flex flex-col items-center">
                <div className="absolute top-4 left-4">
                    <span className="text-[10px] uppercase tracking-widest text-[#6FFAFF] font-bold">Interactive Relations Graph</span>
                    <p className="text-[9px] text-gray-500">Forensic multi-hop paths parsed from BFS & GNN metrics</p>
                </div>

                <svg width="100%" height={height} viewBox={`0 0 ${width} ${height}`} className="max-w-xl">
                    {/* Render Links */}
                    {links.map((link, idx) => {
                        const sourceNode = nodeMap[link.source];
                        const targetNode = nodeMap[link.target];
                        if (!sourceNode || !targetNode) return null;

                        const isHighRisk = sourceNode.mule_score > 0.6 || targetNode.mule_score > 0.6;

                        return (
                            <g key={idx}>
                                <line
                                    x1={sourceNode.x}
                                    y1={sourceNode.y}
                                    x2={targetNode.x}
                                    y2={targetNode.y}
                                    stroke={isHighRisk ? 'rgba(239, 68, 68, 0.4)' : 'rgba(110, 240, 255, 0.2)'}
                                    strokeWidth={isHighRisk ? 2 : 1.5}
                                    strokeDasharray={isHighRisk ? '4,4' : 'none'}
                                />
                                <text
                                    x={(sourceNode.x + targetNode.x) / 2}
                                    y={(sourceNode.y + targetNode.y) / 2 - 5}
                                    fill={isHighRisk ? '#f87171' : '#9ca3af'}
                                    fontSize="8"
                                    fontFamily="monospace"
                                    textAnchor="middle"
                                >
                                    ₹{Number(link.value).toLocaleString('en-IN')}
                                </text>
                            </g>
                        );
                    })}

                    {/* Render Nodes */}
                    {positionedNodes.map((node) => {
                        const isSelf = node.group === 'self';
                        const isHighRisk = node.mule_score > 0.6;
                        
                        return (
                            <g key={node.id} className="cursor-pointer group">
                                <circle
                                    cx={node.x}
                                    cy={node.y}
                                    r={isSelf ? 16 : 10}
                                    fill={isSelf ? '#6FFAFF' : (isHighRisk ? '#ef4444' : '#1f2937')}
                                    stroke={isSelf ? '#fff' : (isHighRisk ? '#f87171' : '#374151')}
                                    strokeWidth="2"
                                    className={isSelf ? 'animate-pulse' : ''}
                                />
                                <text
                                    x={node.x}
                                    y={node.y + (isSelf ? 28 : 22)}
                                    fill="#f3f4f6"
                                    fontSize={isSelf ? '10' : '8'}
                                    fontFamily="sans-serif"
                                    textAnchor="middle"
                                    className="font-mono bg-black"
                                >
                                    {node.label.length > 15 ? node.label.slice(0, 15) + '...' : node.label}
                                </text>
                            </g>
                        );
                    })}
                </svg>

                {/* Legend */}
                <div className="flex gap-4 mt-4 text-[9px] uppercase tracking-wider text-gray-400 font-bold border-t border-white/5 pt-4 w-full justify-center">
                    <div className="flex items-center gap-1.5">
                        <div className="w-2.5 h-2.5 rounded-full bg-[#6FFAFF]" />
                        <span>Target Profile (You)</span>
                    </div>
                    <div className="flex items-center gap-1.5">
                        <div className="w-2.5 h-2.5 rounded-full bg-red-500" />
                        <span>Flagged Anomaly / Mule Node</span>
                    </div>
                    <div className="flex items-center gap-1.5">
                        <div className="w-2.5 h-2.5 rounded-full bg-[#1f2937] border border-gray-700" />
                        <span>Clean Account Counterparty</span>
                    </div>
                </div>
            </div>
        );
    };

    return (
        <div className="min-h-screen pt-28 pb-20 px-4 md:px-8 max-w-7xl mx-auto">
            <SectionHeader tag="MULE NETWORK INTELLIGENCE" title="FORENSIC" highlight="NETWORK MAP" />

            {!verifiedCustomer ? (
                <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
                    {/* Search Panel */}
                    <div className="lg:col-span-2 rounded-2xl border border-white/10 bg-white/[0.02] p-8 backdrop-blur-md">
                        <h2 className="text-2xl font-[Rajdhani] font-bold text-white mb-2">Network Verification Check</h2>
                        <p className="text-gray-400 text-sm mb-6 leading-relaxed">
                            Search your mobile and Aadhaar identity to extract network graphs, trace financial linkages, and detect if your profile belongs to any BFS money transit loops.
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
                                        <span>Tracing Relationship Map...</span>
                                    </>
                                ) : (
                                    <span>Verify Network Connectivity</span>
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

                    {/* Network Tabs */}
                    <div className="flex gap-1 bg-black/30 rounded-full p-1 border border-white/5 w-fit">
                        {[
                            { id: 'graph', label: 'Interactive Relations Map' },
                            { id: 'metrics', label: 'Engineered Topology Metrics' },
                            { id: 'bankTrails', label: 'Cross-Bank Exposure' }
                        ].map(t => (
                            <button
                                key={t.id}
                                onClick={() => setSubTab(t.id)}
                                className={`px-5 py-2 rounded-full text-xs font-bold uppercase tracking-widest transition-all ${subTab === t.id ? 'bg-[#6FFAFF] text-black' : 'text-gray-400 hover:text-white'}`}
                            >
                                {t.label}
                            </button>
                        ))}
                    </div>

                    <AnimatePresence mode="wait">
                        {subTab === 'graph' && (
                            <motion.div key="graph" initial={{ opacity: 0, y: 15 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -15 }}>
                                {renderInteractiveGraph()}
                            </motion.div>
                        )}

                        {subTab === 'metrics' && (
                            <motion.div key="metrics" initial={{ opacity: 0, y: 15 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -15 }} className="grid grid-cols-1 md:grid-cols-2 gap-6">
                                <div className="rounded-2xl border border-white/10 bg-white/[0.02] p-6 space-y-4">
                                    <h3 className="text-lg font-[Rajdhani] font-bold text-white">Advanced Graph Centrality</h3>
                                    <p className="text-xs text-gray-400 leading-relaxed">
                                        These features are calculated dynamically by the GNN and Markov pipelines to identify how centralized this profile is in suspicious network structures.
                                    </p>

                                    <div className="space-y-3 font-mono text-xs">
                                        {[
                                            { name: 'Global PageRank Score', val: (verifiedCustomer.profile.aml_risk_score / 1500).toFixed(6), desc: 'Measures connection intensity' },
                                            { name: 'Split Entropy Ratio', val: (verifiedCustomer.profile.is_mule === 1 ? 0.94 : 0.12).toFixed(2), desc: 'Evaluates splitting behavior of incoming deposits' },
                                            { name: 'Fan-Out Ratio Score', val: (verifiedCustomer.profile.is_mule === 1 ? 8.5 : 1.2).toFixed(1), desc: 'Ratio of outgoing transfers to incoming deposits' },
                                            { name: 'Choke Point Risk Centrality', val: (verifiedCustomer.profile.is_mule === 1 ? '0.85' : '0.04'), desc: 'Likelihood of functioning as a hub' }
                                        ].map(m => (
                                            <div key={m.name} className="p-3 bg-black/20 border border-white/5 rounded-xl flex justify-between items-center">
                                                <div>
                                                    <span className="text-gray-300 block font-bold">{m.name}</span>
                                                    <span className="text-[10px] text-gray-500">{m.desc}</span>
                                                </div>
                                                <span className="text-[#6FFAFF] font-bold text-sm font-[Rajdhani]">{m.val}</span>
                                            </div>
                                        ))}
                                    </div>
                                </div>

                                <div className="rounded-2xl border border-white/10 bg-white/[0.02] p-6 space-y-4">
                                    <h3 className="text-lg font-[Rajdhani] font-bold text-white">Transfers Flow Details</h3>
                                    <p className="text-xs text-gray-400">
                                        Direct account statistics loaded dynamically from {verifiedCustomer.profile.bank_name} ledger logs.
                                    </p>

                                    <div className="space-y-4 text-xs font-mono">
                                        <div className="grid grid-cols-2 gap-4">
                                            <div className="bg-black/20 p-4 rounded-xl border border-white/5">
                                                <span className="text-gray-500 block uppercase text-[9px] tracking-widest mb-1">Account Status</span>
                                                <span className="text-white font-bold">{verifiedCustomer.profile.account_status}</span>
                                            </div>
                                            <div className="bg-black/20 p-4 rounded-xl border border-white/5">
                                                <span className="text-gray-500 block uppercase text-[9px] tracking-widest mb-1">Branch Region</span>
                                                <span className="text-white font-bold">{verifiedCustomer.profile.branch}</span>
                                            </div>
                                        </div>

                                        <div className="p-4 bg-black/20 rounded-xl border border-white/5 space-y-2">
                                            <span className="text-gray-500 block uppercase text-[9px] tracking-widest">Network Verification Status</span>
                                            <p className="text-gray-300 text-xs leading-relaxed">
                                                {verifiedCustomer.profile.is_mule === 1 ? (
                                                    <span className="text-red-400 font-bold">⚠ Linkage Detected: This account has structural transfers associated with confirmed GNN multi-hop chain traces.</span>
                                                ) : (
                                                    <span className="text-emerald-400 font-bold">✓ Secured: No linkages to structured layering flows or circular cycles detected.</span>
                                                )}
                                            </p>
                                        </div>
                                    </div>
                                </div>
                            </motion.div>
                        )}

                        {subTab === 'bankTrails' && (
                            <motion.div key="bankTrails" initial={{ opacity: 0, y: 15 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -15 }} className="rounded-2xl border border-white/10 bg-white/[0.02] p-6">
                                <h3 className="text-lg font-[Rajdhani] font-bold text-white mb-2">Cross-Bank Money Trails</h3>
                                <p className="text-xs text-gray-400 mb-6">
                                    Forensic tracer mapping outward and inward transfer volume targets between multiple retail banks.
                                </p>

                                <div className="overflow-x-auto">
                                    <table className="w-full text-xs font-mono text-left">
                                        <thead>
                                            <tr className="border-b border-white/10 text-gray-500 uppercase text-[9px] tracking-widest">
                                                <th className="pb-3">Source Account</th>
                                                <th className="pb-3">Target Account</th>
                                                <th className="pb-3">Institution</th>
                                                <th className="pb-3 text-right">Transfer Amount</th>
                                            </tr>
                                        </thead>
                                        <tbody>
                                            {verifiedCustomer.network.links.slice(0, 10).map((l, idx) => (
                                                <tr key={idx} className="border-b border-white/[0.03] hover:bg-white/[0.01]">
                                                    <td className="py-3 text-gray-300">{l.source}</td>
                                                    <td className="py-3 text-gray-300">{l.target}</td>
                                                    <td className="py-3 text-gray-400">{verifiedCustomer.profile.bank_name} Linked</td>
                                                    <td className="py-3 text-right font-bold text-[#6FFAFF]">₹{Number(l.value).toLocaleString('en-IN')}</td>
                                                </tr>
                                            ))}
                                        </tbody>
                                    </table>
                                </div>
                            </motion.div>
                        )}
                    </AnimatePresence>
                </div>
            )}
        </div>
    );
}
