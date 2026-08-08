import React, { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Bot, Send } from 'lucide-react';
import NetworkExplorer from '../network/NetworkExplorer';
import EnforcementPortal from '../enforcement/EnforcementPortal';
import UserPortal from '../user/UserPortal';
import { ai } from '../../lib/api';
import DarkWebMonitor from './DarkWebMonitor';
import GeoHeatmap from './GeoHeatmap';
import EvidenceLocker from './EvidenceLocker';

const API = 'http://localhost:5001';

function SectionHeader({ tag, title, highlight, isPremium }) {
    return (
        <div className="mb-8">
            <div className="flex items-center gap-3 mb-2">
                <div className={`w-8 h-[2px] ${isPremium ? 'bg-[#DFBA73]' : 'bg-[#6FFAFF]'}`} />
                <span className={`text-[10px] uppercase tracking-[0.4em] font-[Inter] ${isPremium ? 'text-[#DFBA73]/85 font-semibold' : 'text-[#6FFAFF]/70'}`}>{tag}</span>
            </div>
            <h1 className="text-4xl md:text-5xl font-[Rajdhani] font-bold tracking-wider text-white">
                {title} <span className={isPremium ? 'bg-gradient-to-r from-[#DFBA73] via-[#F5E2B3] to-[#C59B27] bg-clip-text text-transparent font-bold' : 'text-[#6FFAFF]'}>{highlight}</span>
            </h1>
        </div>
    );
}

export default function VerificationPortal() {
    const [verified, setVerified] = useState(() => {
        const s = sessionStorage.getItem('verified_customer');
        return s ? JSON.parse(s) : null;
    });
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState('');
    const [phone, setPhone] = useState('');
    const [aadhaar, setAadhaar] = useState('');
    
    // Sub-tab inside user dashboard
    const [dashTab, setDashTab] = useState('overview');
    
    // Subscription Tier: 'Free', 'Pro', 'Compliance'
    const [subTier, setSubTier] = useState(() => {
        return sessionStorage.getItem('user_sub_tier') || 'Free';
    });
    const isPremium = subTier === 'Pro' || subTier === 'Compliance';

    // Linked Banks state
    const [linkedBanks, setLinkedBanks] = useState(() => {
        const saved = sessionStorage.getItem('user_linked_banks');
        return saved ? JSON.parse(saved) : ['SBI'];
    });
    const [showLinkModal, setShowLinkModal] = useState(false);
    const [newBank, setNewBank] = useState('HDFC');
    const [showCertModal, setShowCertModal] = useState(false);

    // Payment/Checkout Modal States
    const [showCheckout, setShowCheckout] = useState(false);
    const [targetPlan, setTargetPlan] = useState(null); // { name: 'PRO SENTINEL', price: 199, tier: 'Pro' }
    const [paymentMethod, setPaymentMethod] = useState('card'); // 'card', 'upi', 'netbanking'
    const [checkoutProcessing, setCheckoutProcessing] = useState(false);
    const [checkoutProgressText, setCheckoutProgressText] = useState('');
    const [checkoutSuccess, setCheckoutSuccess] = useState(false);
    const [mockTxHash, setMockTxHash] = useState('');

    // Card details state
    const [cardNumber, setCardNumber] = useState('');
    const [cardExpiry, setCardExpiry] = useState('');
    const [cardCvv, setCardCvv] = useState('');
    const [cardHolder, setCardHolder] = useState('');

    // Locked action promo modal state
    const [upgradeWarning, setUpgradeWarning] = useState(null);

    // Custom Rules state
    const [customRules, setCustomRules] = useState([
        { id: 1, rule_name: 'Anti-Phishing Shield', field: 'counterparty', operator: 'not_in', threshold: 'whitelist', severity: 'high', is_active: true },
        { id: 2, rule_name: 'High Outflow Guard', field: 'amount', operator: '>', threshold: '50000', severity: 'medium', is_active: true },
    ]);
    const [showAddRule, setShowAddRule] = useState(false);
    const [newRuleName, setNewRuleName] = useState('');
    const [newRuleField, setNewRuleField] = useState('amount');
    const [newRuleOperator, setNewRuleOperator] = useState('>');
    const [newRuleThreshold, setNewRuleThreshold] = useState('');
    const [newRuleSeverity, setNewRuleSeverity] = useState('medium');

    // Live Alerts state (mocking database fetch matching account)
    const [userAlerts, setUserAlerts] = useState([
        { alert_id: 101, alert_type: 'UPI_SCAN', severity: 'low', message: 'Standard recipient safety verification completed successfully.', created_at: '2026-06-05 10:12:05' },
        { alert_id: 102, alert_type: 'VELOCITY', severity: 'medium', message: 'Three consecutive fast micro-deposits detected. Mapped as layering check.', created_at: '2026-06-05 08:45:12' }
    ]);

    const presets = [
        { name: 'Aarav Mehta', phone: '+91 7417181922', aadhaar: '2243 4503 7002', desc: 'Clean profile, active savings account' },
        { name: 'Diya Ansari', phone: '+91 8118428724', aadhaar: '6587 6193 2211', desc: 'Normal profile, medium aml score' },
        { name: 'Arjun Verma', phone: '+91 6234601053', aadhaar: '8498 1467 6501', desc: 'Flagged profile, connected to layered network' },
    ];

    const handleVerify = async (phoneVal, aadhaarVal) => {
        const p = phoneVal || phone;
        const a = aadhaarVal || aadhaar;
        if (!p?.trim() || !a?.trim()) {
            setError('Please enter both mobile and Aadhaar numbers.');
            return;
        }
        setLoading(true);
        setError('');
        try {
            const res = await fetch(`${API}/api/customer/verify`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ phone_number: p.trim(), aadhaar: a.trim() })
            });
            if (!res.ok) {
                const e = await res.json();
                throw new Error(e.error || 'Verification failed');
            }
            const data = await res.json();
            sessionStorage.setItem('verified_customer', JSON.stringify(data));
            setVerified(data);
        } catch (e) {
            setError(e.message);
        }
        setLoading(false);
    };

    const handleClear = () => {
        sessionStorage.removeItem('verified_customer');
        setVerified(null);
        setError('');
    };

    const changeSubscription = (tier) => {
        setSubTier(tier);
        sessionStorage.setItem('user_sub_tier', tier);
    };

    const linkNewBank = () => {
        if (!linkedBanks.includes(newBank)) {
            const updated = [...linkedBanks, newBank];
            setLinkedBanks(updated);
            sessionStorage.setItem('user_linked_banks', JSON.stringify(updated));
        }
        setShowLinkModal(false);
    };

    const unlinkBank = (bank) => {
        const updated = linkedBanks.filter(b => b !== bank);
        setLinkedBanks(updated);
        sessionStorage.setItem('user_linked_banks', JSON.stringify(updated));
    };

    // AI Chat State
    const [aiMessages, setAiMessages] = useState([
        { role: 'assistant', content: 'Premium Shield Sentinel AI Online. Ask me to cross-reference transactions, explain anomaly scores, or review your ledger for PMLA compliance.' }
    ]);
    const [aiInput, setAiInput] = useState('');
    const [aiLoading, setAiLoading] = useState(false);

    const handleAiSubmit = async (e) => {
        e.preventDefault();
        if (!aiInput.trim()) return;
        
        const newMsgs = [...aiMessages, { role: 'user', content: aiInput }];
        setAiMessages(newMsgs);
        setAiInput('');
        setAiLoading(true);

        try {
            const res = await ai.chat(newMsgs);
            setAiMessages([...newMsgs, { role: 'assistant', content: res.answer }]);
        } catch (err) {
            setAiMessages([...newMsgs, { role: 'assistant', content: `Error: ${err.message}` }]);
        } finally {
            setAiLoading(false);
        }
    };

    const handleLinkClick = () => {
        if (subTier === 'Free' && linkedBanks.length >= 1) {
            setUpgradeWarning({
                title: 'Multi-Bank Link Locked',
                desc: 'Connecting and monitoring multiple bank account ledgers simultaneously requires an active Pro Sentinel upgrade.',
                requiredTier: 'Pro',
                price: 199
            });
        } else {
            setShowLinkModal(true);
        }
    };

    // Open checkout flow
    const startCheckout = (planName, price, tier) => {
        setTargetPlan({ name: planName, price, tier });
        setShowCheckout(true);
        setCheckoutProcessing(false);
        setCheckoutSuccess(false);
        setCardNumber('');
        setCardExpiry('');
        setCardCvv('');
        setCardHolder('');
    };

    // Execute Payment check (Mocking gateway)
    const handlePay = () => {
        setCheckoutProcessing(true);
        setCheckoutProgressText('Initiating secure handshake with payment gateway...');
        
        setTimeout(() => {
            setCheckoutProgressText('Verifying card parameters & checking KYC token...');
            
            setTimeout(() => {
                setCheckoutProgressText('Encrypting ledger authorization record via SSL...');
                
                setTimeout(() => {
                    const txId = 'TXN-' + Math.random().toString(36).substr(2, 9).toUpperCase();
                    setMockTxHash(txId);
                    setCheckoutProcessing(false);
                    setCheckoutSuccess(true);
                    
                    // Finalize tier upgrade
                    setSubTier(targetPlan.tier);
                    sessionStorage.setItem('user_sub_tier', targetPlan.tier);
                }, 1500);
            }, 1200);
        }, 1200);
    };

    // Custom Rules add/remove
    const addCustomRule = (e) => {
        e.preventDefault();
        if (!newRuleName.trim() || !newRuleThreshold.trim()) return;
        const r = {
            id: Date.now(),
            rule_name: newRuleName,
            field: newRuleField,
            operator: newRuleOperator,
            threshold: newRuleThreshold,
            severity: newRuleSeverity,
            is_active: true
        };
        setCustomRules([...customRules, r]);
        setShowAddRule(false);
        setNewRuleName('');
        setNewRuleThreshold('');
    };

    const deleteRule = (id) => {
        setCustomRules(customRules.filter(r => r.id !== id));
    };

    const toggleRuleActive = (id) => {
        setCustomRules(customRules.map(r => r.id === id ? { ...r, is_active: !r.is_active } : r));
    };

    const safetyScoreColor = () => {
        if (!verified) return '#6FFAFF';
        const score = verified.profile.aml_risk_score;
        if (verified.profile.is_mule === 1 || score > 75) return '#ef4444';
        if (score > 40) return '#f59e0b';
        return '#22c55e';
    };

    const safetyScoreText = () => {
        if (!verified) return '';
        const score = verified.profile.aml_risk_score;
        if (verified.profile.is_mule === 1 || score > 75) return 'CRITICAL (HIGH RISK)';
        if (score > 40) return 'WARNING (MODERATE RISK)';
        return 'SECURE (LOW RISK)';
    };

    return (
        <div className="min-h-screen pt-28 pb-20 px-4 md:px-8 max-w-7xl mx-auto">
            {/* GATEWAY: User Login/Verification */}
            {!verified ? (
                <div className="max-w-4xl mx-auto">
                    <SectionHeader tag="User Account Protection & Shield" title="MY SAFETY" highlight="REGISTRY" isPremium={isPremium} />
                    
                    <div className="grid grid-cols-1 lg:grid-cols-3 gap-8 items-start">
                        {/* Form Card */}
                        <div className={`lg:col-span-2 rounded-2xl border ${isPremium ? 'border-[#DFBA73]/20 bg-[#DFBA73]/[0.02]' : 'border-white/10 bg-white/[0.02]'} p-6 backdrop-blur-sm relative transition-all duration-500`}>
                            {isPremium && (
                                <div className="absolute inset-0 pointer-events-none overflow-hidden rounded-2xl">
                                    <div className="absolute top-[-50%] left-[-50%] w-[200%] h-[200%] bg-[radial-gradient(circle_at_center,rgba(223,186,115,0.03)_0,transparent_50%)] animate-[spin_40s_linear_infinite]" />
                                </div>
                            )}
                            <div className={`absolute top-0 left-0 right-0 h-[2px] bg-gradient-to-r ${isPremium ? 'from-[#DFBA73]' : 'from-[#6FFAFF]'} to-transparent`} />
                            <h2 className="text-xl font-bold font-[Rajdhani] text-white uppercase tracking-wider mb-4">Aadhaar Identity Access</h2>
                            <p className="text-xs text-gray-400 mb-6 leading-relaxed">
                                Enter your Aadhaar and registered mobile number to check your personal financial safety status, link multi-bank ledger details, and audit transaction safety.
                            </p>

                            {error && (
                                <div className="p-4 rounded-xl border border-red-500/30 bg-red-500/10 mb-6">
                                    <p className="text-red-400 text-sm font-mono">⚠ {error}</p>
                                </div>
                            )}

                            <form onSubmit={(e) => { e.preventDefault(); handleVerify(); }} className="space-y-4">
                                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                                    <div>
                                        <label className="block text-[9px] uppercase tracking-widest text-gray-500 mb-1 font-bold">Registered Mobile</label>
                                        <input 
                                            value={phone} 
                                            onChange={e => setPhone(e.target.value)} 
                                            placeholder="+91 XXXXX XXXXX"
                                            className={`w-full bg-black/40 border border-white/10 rounded-xl px-4 py-3 text-white placeholder-gray-600 text-sm font-mono focus:outline-none transition-colors ${isPremium ? 'focus:border-[#DFBA73]/60' : 'focus:border-[#6FFAFF]/60'}`} 
                                        />
                                    </div>
                                    <div>
                                        <label className="block text-[9px] uppercase tracking-widest text-gray-500 mb-1 font-bold">12-Digit Aadhaar</label>
                                        <input 
                                            value={aadhaar} 
                                            onChange={e => setAadhaar(e.target.value)} 
                                            placeholder="XXXX XXXX XXXX"
                                            className={`w-full bg-black/40 border border-white/10 rounded-xl px-4 py-3 text-white placeholder-gray-600 text-sm font-mono focus:outline-none transition-colors ${isPremium ? 'focus:border-[#DFBA73]/60' : 'focus:border-[#6FFAFF]/60'}`} 
                                        />
                                    </div>
                                </div>

                                <button 
                                    type="submit" 
                                    disabled={loading || !phone.trim() || !aadhaar.trim()}
                                    className={`w-full py-4 rounded-xl text-xs font-bold uppercase tracking-widest transition-all disabled:opacity-30 flex justify-center items-center ${
                                        isPremium 
                                            ? 'bg-[#DFBA73]/10 border border-[#DFBA73]/30 text-[#DFBA73] hover:bg-gradient-to-r hover:from-[#DFBA73] hover:to-[#C59B27] hover:text-black shadow-[0_0_15px_rgba(223,186,115,0.15)] hover:shadow-[0_0_25px_rgba(223,186,115,0.3)] font-semibold' 
                                            : 'bg-[#6FFAFF]/10 border border-[#6FFAFF]/30 text-[#6FFAFF] hover:bg-[#6FFAFF] hover:text-black'
                                    }`}
                                >
                                    {loading ? 'Initializing Biometric Check...' : 'Access My Safety Dashboard'}
                                </button>
                            </form>
                        </div>

                        {/* Presets Sidebar */}
                        <div className={`rounded-2xl border ${isPremium ? 'border-[#DFBA73]/20 bg-[#DFBA73]/[0.01]' : 'border-white/10 bg-white/[0.01]'} p-6 space-y-4`}>
                            <div>
                                <h3 className={`text-xs uppercase tracking-widest font-bold ${isPremium ? 'text-[#DFBA73]' : 'text-[#6FFAFF]'}`}>Mock Identities</h3>
                                <p className="text-[10px] text-gray-500 mt-1 leading-relaxed">Click to autofill registered test identities inside the database registry:</p>
                            </div>
                            <div className="space-y-3">
                                {presets.map((p, idx) => (
                                    <button 
                                        key={idx} 
                                        onClick={() => { setPhone(p.phone); setAadhaar(p.aadhaar); handleVerify(p.phone, p.aadhaar); }}
                                        className="w-full text-left p-4 rounded-xl border border-white/5 bg-black/30 hover:border-white/15 hover:bg-black/55 transition-all space-y-1"
                                    >
                                        <div className="flex justify-between items-center">
                                            <span className="text-xs font-bold text-white leading-tight">{p.name}</span>
                                            <span className="text-[8px] px-2 py-0.5 rounded-full bg-white/5 border border-white/10 text-gray-400 font-bold font-mono">TEST</span>
                                        </div>
                                        <div className="text-[9px] text-gray-500 font-mono">Aadhaar: {p.aadhaar}</div>
                                        <div className="text-[10px] text-gray-400 leading-tight italic pt-1">{p.desc}</div>
                                    </button>
                                ))}
                            </div>
                        </div>
                    </div>
                </div>
            ) : (
                /* USER PORTAL DASHBOARD */
                <div className="space-y-8">
                    {/* Header bar */}
                    <div className={`flex flex-col md:flex-row md:items-center justify-between gap-4 p-6 rounded-2xl border ${isPremium ? 'border-[#DFBA73]/25 bg-gradient-to-r from-[#DFBA73]/[0.03] to-transparent' : 'border-white/10 bg-gradient-to-r from-white/[0.02] to-transparent'} relative transition-all duration-500`}>
                        {isPremium && (
                            <div className="absolute inset-0 pointer-events-none overflow-hidden rounded-2xl">
                                <div className="absolute top-[-50%] left-[-50%] w-[200%] h-[200%] bg-[radial-gradient(circle_at_center,rgba(223,186,115,0.04)_0,transparent_50%)] animate-[spin_60s_linear_infinite]" />
                            </div>
                        )}
                        <div className={`absolute top-0 left-0 right-0 h-[1px] bg-gradient-to-r ${isPremium ? 'from-[#DFBA73]' : 'from-[#6FFAFF]'} to-transparent`} />
                        <div>
                            <div className="flex items-center gap-2 mb-1">
                                <span className="text-xs font-mono text-gray-500">MEMBER STATUS</span>
                                <span className={`text-[8px] font-bold px-2 py-0.5 rounded-full uppercase tracking-wider ${
                                    subTier === 'Free' 
                                        ? 'bg-white/5 text-gray-400' 
                                        : subTier === 'Pro' 
                                            ? 'bg-[#DFBA73]/15 text-[#DFBA73] border border-[#DFBA73]/30 animate-pulse' 
                                            : 'bg-gradient-to-r from-[#DFBA73] to-[#C59B27] text-black border border-[#DFBA73] font-bold shadow-[0_0_15px_rgba(223,186,115,0.3)]'
                                }`}>
                                    {subTier} Shield Plan
                                </span>
                            </div>
                            <h1 className={`text-3xl font-bold font-[Rajdhani] ${isPremium ? 'text-transparent bg-clip-text bg-gradient-to-r from-white via-gray-100 to-[#DFBA73]' : 'text-white'} tracking-wide`}>{verified.profile.name}</h1>
                            <p className="text-xs text-gray-400 mt-1 font-mono">Aadhaar Verification ID: XXXX XXXX {verified.profile.aadhaar.slice(-4)}</p>
                        </div>
                        <div className="flex gap-3">
                            <button 
                                onClick={() => {
                                    if (subTier !== 'Compliance') {
                                        setUpgradeWarning({
                                            title: 'Compliance Certificate Locked',
                                            desc: 'Generating and printing official RBI PMLA Safe-Harbor certificates requires a Compliance Shield upgrade.',
                                            requiredTier: 'Compliance',
                                            price: 499
                                        });
                                    } else {
                                        setShowCertModal(true);
                                    }
                                }}
                                className={`px-4 py-2.5 rounded-xl text-xs font-bold uppercase tracking-widest transition-all ${
                                    subTier === 'Compliance' 
                                        ? 'bg-gradient-to-r from-[#DFBA73] to-[#C59B27] text-black font-semibold hover:opacity-90 shadow-[0_0_15px_rgba(223,186,115,0.35)]' 
                                        : 'bg-white/5 border border-white/10 text-gray-500 cursor-not-allowed'
                                }`}
                            >
                                📄 Compliance Certificate {subTier !== 'Compliance' && '🔒'}
                            </button>
                            <button 
                                onClick={handleClear}
                                className="px-4 py-2.5 rounded-xl bg-white/5 border border-white/10 text-gray-400 text-xs font-bold uppercase tracking-widest hover:bg-red-500 hover:text-white transition-all"
                            >
                                Disconnect Wallet
                            </button>
                        </div>
                    </div>

                    {/* Sub-tab navigation */}
                    <div className={`flex gap-1 bg-black/30 rounded-full p-1 border ${isPremium ? 'border-[#DFBA73]/20' : 'border-white/5'} w-fit flex-wrap transition-all`}>
                        {[
                            { id: 'overview', label: 'Wallet Health & Banks' },
                            { id: 'scanner', label: 'Secure Transfer Scan' },
                            { id: 'rules', label: 'Custom Protection Rules' },
                            { id: 'graph', label: 'My Ledger Map' },
                            { id: 'enforcement', label: 'Disputes & Compliance' },
                            ...(isPremium ? [{ id: 'ai', label: 'Premium Case Assistant' }] : []),
                            { id: 'darkweb', label: 'Dark Web Intel' },
                            { id: 'geomap', label: 'Geo Heatmap' },
                            { id: 'evidence', label: 'Evidence Locker' },
                            { id: 'upgrade', label: 'Shield Subscription' },
                        ].map(t => (
                            <button 
                                key={t.id} 
                                onClick={() => setDashTab(t.id)}
                                className={`px-5 py-2.5 rounded-full text-xs font-bold uppercase tracking-widest transition-all ${
                                    dashTab === t.id 
                                        ? isPremium 
                                            ? 'bg-gradient-to-r from-[#DFBA73] to-[#C59B27] text-black font-bold shadow-[0_0_12px_rgba(223,186,115,0.35)]' 
                                            : 'bg-[#6FFAFF] text-black' 
                                        : 'text-gray-400 hover:text-white'
                                }`}
                            >
                                {t.label}
                                {['rules', 'graph', 'enforcement', 'darkweb', 'geomap', 'evidence'].includes(t.id) && subTier === 'Free' && ' 🔒'}
                            </button>
                        ))}
                    </div>

                    {/* Sub-tab content panel */}
                    <div className="min-h-[400px]">
                        <AnimatePresence mode="wait">
                            <motion.div 
                                key={dashTab} 
                                initial={{ opacity: 0, y: 10 }} 
                                animate={{ opacity: 1, y: 0 }} 
                                exit={{ opacity: 0, y: -10 }}
                                transition={{ duration: 0.15 }}
                            >
                                {/* OVERVIEW TAB */}
                                {dashTab === 'overview' && (
                                    <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 items-start">
                                        <div className="lg:col-span-2 space-y-6">
                                            {/* Safety index gauge */}
                                            <div className={`rounded-2xl border ${isPremium ? 'border-[#DFBA73]/15 bg-gradient-to-br from-[#DFBA73]/[0.01] to-transparent' : 'border-white/10 bg-white/[0.02]'} p-6 relative`}>
                                                <h3 className={`text-xs uppercase tracking-widest ${isPremium ? 'text-[#DFBA73] font-semibold' : 'text-[#6FFAFF]'} font-bold mb-4`}>Financial Safety Index</h3>
                                                <div className="flex flex-col sm:flex-row items-center gap-6">
                                                    <div className="relative w-32 h-32 flex items-center justify-center shrink-0">
                                                        <svg className="w-full h-full transform -rotate-90" viewBox="0 0 100 100">
                                                            <circle cx="50" cy="50" r="40" stroke="rgba(255,255,255,0.05)" strokeWidth="8" fill="transparent" />
                                                            <circle 
                                                                cx="50" 
                                                                cy="50" 
                                                                r="40" 
                                                                stroke={safetyScoreColor()} 
                                                                strokeWidth="8" 
                                                                fill="transparent" 
                                                                strokeDasharray={251.2}
                                                                strokeDashoffset={251.2 - (251.2 * (100 - verified.profile.aml_risk_score)) / 100}
                                                                strokeLinecap="round"
                                                                className="transition-all duration-1000"
                                                            />
                                                        </svg>
                                                        <div className="absolute flex flex-col items-center">
                                                            <span className="text-2xl font-bold font-mono text-white">{100 - verified.profile.aml_risk_score}%</span>
                                                            <span className="text-[8px] text-gray-500 uppercase tracking-widest">Safe Rating</span>
                                                        </div>
                                                    </div>

                                                    <div className="space-y-2 text-center sm:text-left">
                                                        <div className="flex flex-wrap items-center justify-center sm:justify-start gap-2">
                                                            <span className="text-xs font-bold text-white">Registry Status:</span>
                                                            <span className="text-xs font-bold font-mono" style={{ color: safetyScoreColor() }}>
                                                                {safetyScoreText()}
                                                            </span>
                                                        </div>
                                                        <p className="text-xs text-gray-400 leading-relaxed">
                                                            {verified.profile.is_mule === 1 
                                                                ? 'Your identity matches anomalies associated with structured layering activities. Some outgoing UPI transactions may be automatically restricted by RBI safety nets.' 
                                                                : 'Your safety index is high. GNN mapping indicates clear counterparty connections. Keep your Shield subscription active to intercept outbound UPI traps.'}
                                                        </p>
                                                    </div>
                                                </div>
                                            </div>

                                            {/* Linked Banks Card */}
                                            <div className={`rounded-2xl border ${isPremium ? 'border-[#DFBA73]/15 bg-gradient-to-br from-[#DFBA73]/[0.01] to-transparent' : 'border-white/10 bg-white/[0.02]'} p-6 space-y-4`}>
                                                <div className="flex justify-between items-center">
                                                    <div>
                                                        <h3 className={`text-xs uppercase tracking-widest ${isPremium ? 'text-[#DFBA73] font-semibold' : 'text-[#6FFAFF]'} font-bold`}>My Linked Bank Wallets</h3>
                                                        {subTier === 'Free' && <span className="text-[9px] text-gray-500">Free tier limit: 1 linked account</span>}
                                                    </div>
                                                    <button 
                                                        onClick={handleLinkClick}
                                                        className={`px-3 py-1.5 rounded-lg text-[10px] font-bold uppercase tracking-widest transition-all ${
                                                            isPremium 
                                                                ? 'bg-[#DFBA73]/10 border border-[#DFBA73]/30 text-[#DFBA73] hover:bg-[#DFBA73] hover:text-black font-semibold' 
                                                                : 'bg-[#6FFAFF]/10 border border-[#6FFAFF]/30 text-[#6FFAFF] hover:bg-[#6FFAFF] hover:text-black'
                                                        }`}
                                                    >
                                                        + Link Bank Account
                                                    </button>
                                                </div>
                                                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                                                    {linkedBanks.map(bank => (
                                                        <div key={bank} className={`bg-black/30 border border-white/5 p-4 rounded-xl flex items-center justify-between transition-all ${isPremium ? 'hover:border-[#DFBA73]/30' : 'hover:border-[#6FFAFF]/20'}`}>
                                                            <div>
                                                                <span className="text-xs font-bold text-white font-mono">{bank} Bank</span>
                                                                <div className="text-[10px] text-gray-500 font-mono mt-0.5">
                                                                    ID: {bank.toUpperCase()}{verified.profile.account_id.slice(-6)}
                                                                </div>
                                                                <div className={`text-[10px] ${isPremium ? 'text-[#DFBA73]' : 'text-[#6FFAFF]'} font-mono mt-1`}>
                                                                    ₹{verified.profile.is_mule === 1 ? '14,250' : '4,82,900'} (Active Balance)
                                                                </div>
                                                            </div>
                                                            {linkedBanks.length > 1 && (
                                                                <button 
                                                                    onClick={() => unlinkBank(bank)}
                                                                    className="text-gray-600 hover:text-red-400 text-xs font-bold uppercase transition-colors"
                                                                >
                                                                    Disconnect
                                                                </button>
                                                            )}
                                                        </div>
                                                    ))}
                                                </div>
                                            </div>
                                        </div>

                                        {/* Security Alerts Feed */}
                                        <div className={`rounded-2xl border ${isPremium ? 'border-[#DFBA73]/15 bg-gradient-to-br from-[#DFBA73]/[0.01] to-transparent' : 'border-white/10 bg-white/[0.01]'} p-6 space-y-4`}>
                                            <h3 className={`text-xs uppercase tracking-widest ${isPremium ? 'text-[#DFBA73] font-semibold' : 'text-[#6FFAFF]'} font-bold`}>Live Shield Logs</h3>
                                            <div className="space-y-3">
                                                {userAlerts.map(a => (
                                                    <div key={a.alert_id} className={`bg-black/20 border ${isPremium ? 'border-[#DFBA73]/10' : 'border-white/5'} rounded-xl p-3.5 space-y-1 relative`}>
                                                        <div className="flex justify-between items-center">
                                                            <span className={`text-[8px] font-bold px-2 py-0.5 rounded-full ${a.severity === 'high' ? 'bg-red-500/10 text-red-400' : a.severity === 'medium' ? 'bg-yellow-500/10 text-yellow-400' : isPremium ? 'bg-amber-500/10 text-[#DFBA73]' : 'bg-cyan-500/10 text-cyan-400'}`}>
                                                                {a.alert_type}
                                                            </span>
                                                            <span className="text-[8px] text-gray-600 font-mono">{a.created_at.split(' ')[1]}</span>
                                                        </div>
                                                        <p className="text-[11px] text-gray-300 leading-normal font-sans">{a.message}</p>
                                                    </div>
                                                ))}
                                            </div>
                                        </div>
                                    </div>
                                )}

                                {/* SCANNER TAB */}
                                {dashTab === 'scanner' && (
                                    <div className="space-y-4">
                                        <div className={`rounded-2xl border ${isPremium ? 'border-[#DFBA73]/15 bg-black/40' : 'border-white/10 bg-black/40'} p-6`}>
                                            <h3 className={`text-xs uppercase tracking-widest ${isPremium ? 'text-[#DFBA73] font-semibold' : 'text-[#6FFAFF]'} font-bold mb-2`}>Outbound Payment Scan</h3>
                                            <p className="text-[11px] text-gray-400 mb-2">Input recipient bank information before sending UPI, deposit, or IMPS transfers to prevent mapping violations.</p>
                                            {subTier === 'Free' && (
                                                <div className="p-2 bg-yellow-500/10 border border-yellow-500/20 text-yellow-400 text-[10px] uppercase font-mono rounded-lg w-fit">
                                                    ⚠️ Free Shield Plan: Daily limit of 5 diagnostics (4/5 Scans Used)
                                                </div>
                                            )}
                                        </div>
                                        <UserPortal isNested={true} />
                                    </div>
                                )}

                                {/* CUSTOM PROTECTION RULES TAB */}
                                {dashTab === 'rules' && (
                                    <div className="space-y-6">
                                        {subTier === 'Free' ? (
                                            <div className="rounded-2xl border border-red-500/20 bg-red-500/[0.02] p-8 text-center max-w-xl mx-auto space-y-4">
                                                <span className="text-3xl">🔒</span>
                                                <h3 className="text-lg font-bold text-white font-[Rajdhani]">Custom Sentinel Guards Locked</h3>
                                                <p className="text-xs text-gray-400 leading-relaxed">
                                                    Deploying custom real-time transaction guards and automated block rules is restricted to **Pro Sentinel** and **Compliance Shield** plans.
                                                </p>
                                                <button 
                                                    onClick={() => setDashTab('upgrade')}
                                                    className={`px-6 py-2.5 rounded-xl ${isPremium ? 'bg-[#DFBA73]' : 'bg-[#6FFAFF]'} text-black text-xs font-bold uppercase tracking-widest hover:opacity-90 transition-all`}
                                                >
                                                    Upgrade Shield
                                                </button>
                                            </div>
                                        ) : (
                                            <>
                                                <div className="flex justify-between items-center">
                                                    <div>
                                                        <h3 className="text-base font-bold text-white font-[Rajdhani] tracking-wider">Custom Sentinel Guards</h3>
                                                        <p className="text-xs text-gray-500 mt-0.5">Control transaction execution thresholds matching your account profile directly.</p>
                                                    </div>
                                                    <button 
                                                        onClick={() => setShowAddRule(true)}
                                                        className={`px-4 py-2 rounded-xl ${isPremium ? 'bg-gradient-to-r from-[#DFBA73] to-[#C59B27] shadow-[0_0_12px_rgba(223,186,115,0.35)]' : 'bg-[#6FFAFF]'} text-black text-xs font-bold uppercase tracking-widest hover:opacity-90 transition-all`}
                                                    >
                                                        Add Custom Guard
                                                    </button>
                                                </div>

                                                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                                                    {customRules.map(r => (
                                                        <div key={r.id} className={`p-5 rounded-2xl border transition-all relative ${r.is_active ? isPremium ? 'border-[#DFBA73]/20 bg-[#DFBA73]/[0.01]' : 'border-white/10 bg-white/[0.02]' : 'border-white/5 bg-black/40 opacity-55'}`}>
                                                            <div className="flex justify-between items-start mb-3">
                                                                <div>
                                                                    <h4 className="text-sm font-bold text-white font-mono">{r.rule_name}</h4>
                                                                    <span className="text-[9px] uppercase tracking-widest text-gray-500 font-mono">
                                                                        If {r.field} {r.operator} {r.threshold}
                                                                    </span>
                                                                </div>
                                                                <div className="flex gap-2 items-center">
                                                                    <button 
                                                                        onClick={() => toggleRuleActive(r.id)}
                                                                        className={`px-2 py-0.5 rounded text-[8px] font-bold uppercase tracking-widest ${r.is_active ? isPremium ? 'bg-amber-500/10 text-[#DFBA73] border border-amber-500/30' : 'bg-green-500/10 text-green-400 border border-green-500/30' : 'bg-gray-500/10 text-gray-400 border border-gray-500/20'}`}
                                                                    >
                                                                        {r.is_active ? 'Active' : 'Disabled'}
                                                                    </button>
                                                                    <button 
                                                                        onClick={() => deleteRule(r.id)}
                                                                        className="text-gray-600 hover:text-red-400 text-xs font-bold"
                                                                    >
                                                                        ✕
                                                                    </button>
                                                                </div>
                                                            </div>
                                                            <div className="flex justify-between items-center pt-2 border-t border-white/5">
                                                                <span className="text-[9px] uppercase tracking-widest text-gray-600 font-bold">Severity Action</span>
                                                                <span className={`text-[8px] font-bold uppercase font-mono px-2 py-0.5 rounded-full ${r.severity === 'high' ? 'bg-red-500/15 text-red-400 border border-red-500/20' : 'bg-yellow-500/15 text-yellow-400 border border-yellow-500/20'}`}>
                                                                    {r.severity} Alert
                                                                </span>
                                                            </div>
                                                        </div>
                                                    ))}
                                                </div>
                                            </>
                                        )}
                                    </div>
                                )}

                                {/* GRAPH TAB */}
                                {dashTab === 'graph' && (
                                    <div className="space-y-4">
                                        {subTier === 'Free' ? (
                                            <div className="rounded-2xl border border-red-500/20 bg-red-500/[0.02] p-8 text-center max-w-xl mx-auto space-y-4">
                                                <span className="text-3xl">🔒</span>
                                                <h3 className="text-lg font-bold text-white font-[Rajdhani]">Ledger Graph Locked</h3>
                                                <p className="text-xs text-gray-400 leading-relaxed">
                                                    Viewing interactive transaction node tracing and GNN community mapping is restricted to **Pro Shield** and **Compliance** tier users.
                                                </p>
                                                <button 
                                                    onClick={() => setDashTab('upgrade')}
                                                    className={`px-6 py-2.5 rounded-xl ${isPremium ? 'bg-[#DFBA73]' : 'bg-[#6FFAFF]'} text-black text-xs font-bold uppercase tracking-widest hover:opacity-90 transition-all`}
                                                >
                                                    Upgrade Shield
                                                </button>
                                            </div>
                                        ) : (
                                            <NetworkExplorer isNested={true} />
                                        )}
                                    </div>
                                )}

                                {/* ENFORCEMENT TAB */}
                                {dashTab === 'enforcement' && (
                                    <div className="space-y-4">
                                        {subTier === 'Free' ? (
                                            <div className="rounded-2xl border border-red-500/20 bg-red-500/[0.02] p-8 text-center max-w-xl mx-auto space-y-4">
                                                <span className="text-3xl">🔒</span>
                                                <h3 className="text-lg font-bold text-white font-[Rajdhani]">Compliance Reports Locked</h3>
                                                <p className="text-xs text-gray-400 leading-relaxed">
                                                    Dispute filing, RBI compliance brief generation, and automated audit logs are restricted to **Pro Shield** and **Compliance** tier users.
                                                </p>
                                                <button 
                                                    onClick={() => setDashTab('upgrade')}
                                                    className="px-6 py-2.5 rounded-xl bg-[#6FFAFF] text-black text-xs font-bold uppercase tracking-widest hover:opacity-90 transition-all"
                                                >
                                                    Upgrade Shield
                                                </button>
                                            </div>
                                        ) : (
                                            <EnforcementPortal isNested={true} />
                                        )}
                                    </div>
                                )}

                                {/* AI ASSISTANT TAB (PREMIUM ONLY) */}
                                {dashTab === 'ai' && isPremium && (
                                    <div className="h-[550px] flex flex-col border border-[#DFBA73]/20 rounded-2xl overflow-hidden bg-black/60 shadow-[0_0_20px_rgba(223,186,115,0.1)]">
                                        <div className="p-4 bg-gradient-to-r from-black via-[#1A140A] to-black border-b border-[#DFBA73]/20 flex items-center gap-3">
                                            <div className="w-10 h-10 rounded-full bg-[#DFBA73]/10 border border-[#DFBA73]/30 flex items-center justify-center shrink-0">
                                                <Bot size={20} className="text-[#DFBA73]" />
                                            </div>
                                            <div>
                                                <h3 className="text-lg font-[Rajdhani] font-bold text-white uppercase tracking-wider flex items-center gap-2">
                                                    Shield Sentinel AI <span className="text-[10px] px-2 py-0.5 rounded-full bg-[#DFBA73]/20 text-[#DFBA73] tracking-widest border border-[#DFBA73]/30">GROQ POWERED</span>
                                                </h3>
                                                <p className="text-xs text-gray-400 font-mono">Personalized AI forensic verification and ledger analysis.</p>
                                            </div>
                                        </div>
                                        
                                        <div className="flex-1 overflow-y-auto p-6 space-y-6 scrollbar-thin scrollbar-thumb-[#DFBA73]/20">
                                            {aiMessages.map((msg, i) => (
                                                <div key={i} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                                                    <div className={`max-w-[85%] rounded-2xl p-4 text-sm leading-relaxed ${
                                                        msg.role === 'user' 
                                                            ? 'bg-gradient-to-br from-[#DFBA73] to-[#C59B27] text-black font-medium shadow-[0_4px_15px_rgba(223,186,115,0.2)] rounded-tr-sm' 
                                                            : 'bg-black/60 border border-[#DFBA73]/20 text-gray-300 rounded-tl-sm'
                                                    }`}>
                                                        {msg.role === 'assistant' && (
                                                            <div className="flex items-center gap-2 mb-2 text-[#DFBA73] text-[10px] uppercase tracking-widest font-bold">
                                                                <Bot size={12} /> Shield AI
                                                            </div>
                                                        )}
                                                        <div className="whitespace-pre-wrap">{msg.content}</div>
                                                    </div>
                                                </div>
                                            ))}
                                            {aiLoading && (
                                                <div className="flex justify-start">
                                                    <div className="max-w-[85%] rounded-2xl p-4 bg-black/60 border border-[#DFBA73]/20 rounded-tl-sm flex items-center gap-2">
                                                        <div className="w-2 h-2 rounded-full bg-[#DFBA73] animate-pulse"></div>
                                                        <div className="w-2 h-2 rounded-full bg-[#DFBA73] animate-pulse delay-75"></div>
                                                        <div className="w-2 h-2 rounded-full bg-[#DFBA73] animate-pulse delay-150"></div>
                                                    </div>
                                                </div>
                                            )}
                                        </div>

                                        <div className="p-4 bg-black/80 border-t border-[#DFBA73]/20">
                                            <form onSubmit={handleAiSubmit} className="flex gap-3">
                                                <input 
                                                    type="text" 
                                                    value={aiInput}
                                                    onChange={e => setAiInput(e.target.value)}
                                                    placeholder="Ask about your risk score, or verify recent compliance logs..."
                                                    className="flex-1 bg-black/40 border border-white/10 focus:border-[#DFBA73]/50 rounded-xl px-4 py-3 text-white text-sm outline-none transition-colors"
                                                />
                                                <button 
                                                    type="submit" 
                                                    disabled={aiLoading || !aiInput.trim()}
                                                    className="bg-[#DFBA73] hover:bg-[#F5E2B3] text-black disabled:opacity-50 disabled:cursor-not-allowed px-6 rounded-xl font-bold uppercase tracking-widest text-xs transition-colors flex items-center gap-2"
                                                >
                                                    Ask AI <Send size={14} />
                                                </button>
                                            </form>
                                        </div>
                                    </div>
                                )}

                                {/* DARK WEB MONITOR TAB */}
                                {dashTab === 'darkweb' && (
                                    <div className="space-y-4">
                                        {subTier === 'Free' ? (
                                            <div className="rounded-2xl border border-red-500/20 bg-red-500/[0.02] p-8 text-center max-w-xl mx-auto space-y-4">
                                                <span className="text-3xl">🔒</span>
                                                <h3 className="text-lg font-bold text-white font-[Rajdhani]">Dark Web Intelligence Locked</h3>
                                                <p className="text-xs text-gray-400 leading-relaxed">Real-time dark web monitoring for mule recruitment, credential leaks, and phishing kits requires Pro Shield or higher.</p>
                                                <button onClick={() => setDashTab('upgrade')} className={`px-6 py-2.5 rounded-xl ${isPremium ? 'bg-[#DFBA73]' : 'bg-[#6FFAFF]'} text-black text-xs font-bold uppercase tracking-widest`}>Upgrade Shield</button>
                                            </div>
                                        ) : (
                                            <DarkWebMonitor isPremium={isPremium} />
                                        )}
                                    </div>
                                )}

                                {/* GEO HEATMAP TAB */}
                                {dashTab === 'geomap' && (
                                    <div className="space-y-4">
                                        {subTier === 'Free' ? (
                                            <div className="rounded-2xl border border-red-500/20 bg-red-500/[0.02] p-8 text-center max-w-xl mx-auto space-y-4">
                                                <span className="text-3xl">🔒</span>
                                                <h3 className="text-lg font-bold text-white font-[Rajdhani]">Geolocation Intel Locked</h3>
                                                <p className="text-xs text-gray-400 leading-relaxed">Interactive fraud geolocation heatmap and IP threat tracking requires Pro Shield or higher.</p>
                                                <button onClick={() => setDashTab('upgrade')} className={`px-6 py-2.5 rounded-xl ${isPremium ? 'bg-[#DFBA73]' : 'bg-[#6FFAFF]'} text-black text-xs font-bold uppercase tracking-widest`}>Upgrade Shield</button>
                                            </div>
                                        ) : (
                                            <GeoHeatmap isPremium={isPremium} />
                                        )}
                                    </div>
                                )}

                                {/* EVIDENCE LOCKER TAB */}
                                {dashTab === 'evidence' && (
                                    <div className="space-y-4">
                                        {subTier === 'Free' ? (
                                            <div className="rounded-2xl border border-red-500/20 bg-red-500/[0.02] p-8 text-center max-w-xl mx-auto space-y-4">
                                                <span className="text-3xl">🔒</span>
                                                <h3 className="text-lg font-bold text-white font-[Rajdhani]">Evidence Locker Locked</h3>
                                                <p className="text-xs text-gray-400 leading-relaxed">Blockchain-anchored forensic evidence storage with chain of custody requires Pro Shield or higher.</p>
                                                <button onClick={() => setDashTab('upgrade')} className={`px-6 py-2.5 rounded-xl ${isPremium ? 'bg-[#DFBA73]' : 'bg-[#6FFAFF]'} text-black text-xs font-bold uppercase tracking-widest`}>Upgrade Shield</button>
                                            </div>
                                        ) : (
                                            <EvidenceLocker isPremium={isPremium} />
                                        )}
                                    </div>
                                )}

                                {/* SUBSCRIPTION UPGRADE TAB */}
                                {dashTab === 'upgrade' && (
                                    <div className="space-y-6">
                                        <div className="text-center max-w-2xl mx-auto space-y-2">
                                            <h2 className="text-2xl font-bold font-[Rajdhani] text-white tracking-wider">DETECTRA PERSONAL PROTECTION</h2>
                                            <p className="text-xs text-gray-400 leading-relaxed">
                                                Protect your personal accounts from accidental involvement in digital fraud. Upgrade to active Shield Sentinel protection to receive immediate money routing alerts.
                                            </p>
                                        </div>

                                        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                                            {/* Free Plan */}
                                            <div className={`rounded-2xl border p-6 space-y-4 flex flex-col justify-between ${subTier === 'Free' ? 'border-[#6FFAFF] bg-[#6FFAFF]/[0.02]' : 'border-white/10 bg-white/[0.01]'}`}>
                                                <div className="space-y-3">
                                                    <div>
                                                        <span className="text-xs text-gray-500 block">TIER 1</span>
                                                        <h3 className="text-lg font-bold text-white font-[Rajdhani]">FREE SHIELD</h3>
                                                    </div>
                                                    <div className="text-xl font-bold font-mono text-white">₹0 <span className="text-xs text-gray-500">/ forever</span></div>
                                                    <p className="text-xs text-gray-400 leading-relaxed">Basic status checking and manual recipient verification scanning.</p>
                                                    <ul className="text-[11px] text-gray-500 space-y-1.5 font-mono">
                                                        <li>✓ Single Bank Profile View</li>
                                                        <li>✓ 5 Manual scans daily</li>
                                                        <li>✗ GNN Network Map</li>
                                                        <li>✗ Legal Compliance Certs</li>
                                                    </ul>
                                                </div>
                                                <button 
                                                    onClick={() => changeSubscription('Free')}
                                                    disabled={subTier === 'Free'}
                                                    className="w-full py-2.5 rounded-xl bg-white/5 border border-white/10 text-gray-400 text-xs font-bold uppercase hover:bg-white/10 transition-all disabled:opacity-40"
                                                >
                                                    {subTier === 'Free' ? 'Active' : 'Downgrade'}
                                                </button>
                                            </div>

                                            {/* Pro Plan */}
                                            <div className={`rounded-2xl border p-6 space-y-4 flex flex-col justify-between transition-all duration-300 relative overflow-hidden ${
                                                subTier === 'Pro' 
                                                    ? 'border-[#DFBA73] bg-[#DFBA73]/[0.03] shadow-[0_0_20px_rgba(223,186,115,0.25)]' 
                                                    : 'border-white/10 bg-white/[0.01] hover:border-[#DFBA73]/40 hover:bg-[#DFBA73]/[0.01]'
                                            }`}>
                                                {subTier === 'Pro' && (
                                                    <div className="absolute top-0 right-0 bg-[#DFBA73] text-black text-[8px] font-bold px-3 py-1 rounded-bl-xl uppercase tracking-widest">
                                                        Active Plan
                                                    </div>
                                                )}
                                                <div className="space-y-3">
                                                    <div>
                                                        <span className={`text-xs block font-bold font-mono ${subTier === 'Pro' ? 'text-white' : 'text-[#DFBA73]'}`}>TIER 2</span>
                                                        <h3 className="text-lg font-bold text-white font-[Rajdhani] tracking-wider">PRO SENTINEL</h3>
                                                    </div>
                                                    <div className="text-xl font-bold font-mono text-[#DFBA73]">₹199 <span className="text-xs text-gray-500">/ month</span></div>
                                                    <p className="text-xs text-gray-400 leading-relaxed">Continuous protection sentinel monitoring outbound/inbound transaction trails.</p>
                                                    <ul className="text-[11px] text-gray-400 space-y-1.5 font-mono">
                                                        <li>✓ Unlimited Linked Banks</li>
                                                        <li>✓ Interactive GNN Relation Map</li>
                                                        <li>✓ Real-Time Webhook Alert notifications</li>
                                                        <li className="text-gray-600">✗ Legal Compliance Certs</li>
                                                    </ul>
                                                </div>
                                                <button 
                                                    onClick={() => startCheckout('PRO SENTINEL', 199, 'Pro')}
                                                    className={`w-full py-2.5 rounded-xl text-black text-xs font-bold uppercase tracking-widest transition-all ${
                                                        subTier === 'Pro' 
                                                            ? 'bg-gradient-to-r from-[#DFBA73] to-[#C59B27] shadow-[0_0_15px_rgba(223,186,115,0.3)]' 
                                                            : 'bg-white/10 text-white hover:bg-gradient-to-r hover:from-[#DFBA73] hover:to-[#C59B27] hover:text-black'
                                                    }`}
                                                >
                                                    {subTier === 'Pro' ? 'Active' : 'Subscribe Pro'}
                                                </button>
                                            </div>

                                            {/* Compliance Plan */}
                                            <div className={`rounded-2xl border p-6 space-y-4 flex flex-col justify-between transition-all duration-300 relative overflow-hidden ${
                                                subTier === 'Compliance' 
                                                    ? 'border-[#C59B27] bg-[#DFBA73]/[0.04] shadow-[0_0_30px_rgba(223,186,115,0.35)]' 
                                                    : 'border-white/10 bg-white/[0.01] hover:border-[#C59B27]/50 hover:bg-[#DFBA73]/[0.01]'
                                            }`}>
                                                <div className="absolute top-0 right-0 bg-gradient-to-r from-[#DFBA73] to-[#C59B27] text-black text-[8px] font-bold px-3 py-1 rounded-bl-xl uppercase tracking-widest animate-pulse">
                                                    {subTier === 'Compliance' ? 'Active Plan' : 'Most Popular'}
                                                </div>
                                                <div className="space-y-3">
                                                    <div>
                                                        <span className="text-xs text-amber-400 block font-bold font-mono">TIER 3</span>
                                                        <h3 className="text-lg font-bold text-white font-[Rajdhani] tracking-wider">COMPLIANCE SHIELD</h3>
                                                    </div>
                                                    <div className="text-xl font-bold font-mono text-amber-400">₹499 <span className="text-xs text-gray-500">/ month</span></div>
                                                    <p className="text-xs text-gray-400 leading-relaxed">Full legal audit defense trails confirming safe source of funds.</p>
                                                    <ul className="text-[11px] text-gray-400 space-y-1.5 font-mono">
                                                        <li>✓ All Pro Sentinel features</li>
                                                        <li>✓ Certified PMLA Compliance Brief</li>
                                                        <li>✓ Downloadable Legal Audit Report</li>
                                                        <li>✓ RBI Regulatory Interpreters</li>
                                                    </ul>
                                                </div>
                                                <button 
                                                    onClick={() => startCheckout('COMPLIANCE SHIELD', 499, 'Compliance')}
                                                    className={`w-full py-2.5 rounded-xl text-black text-xs font-bold uppercase tracking-widest transition-all ${
                                                        subTier === 'Compliance' 
                                                            ? 'bg-gradient-to-r from-[#DFBA73] via-[#F5E2B3] to-[#C59B27] shadow-[0_0_20px_rgba(223,186,115,0.5)]' 
                                                            : 'bg-white/10 text-white hover:bg-gradient-to-r hover:from-[#DFBA73] hover:to-[#C59B27] hover:text-black'
                                                    }`}
                                                >
                                                    {subTier === 'Compliance' ? 'Active' : 'Subscribe Compliance'}
                                                </button>
                                            </div>
                                        </div>
                                    </div>
                                )}
                            </motion.div>
                        </AnimatePresence>
                    </div>
                </div>
            )}

            {/* UPGRADE WARNING PROMO MODAL */}
            {upgradeWarning && (
                <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/85 backdrop-blur-sm px-4">
                    <div className="w-full max-w-md bg-black/95 border border-yellow-500/30 rounded-2xl p-6 space-y-5 relative">
                        <button onClick={() => setUpgradeWarning(null)} className="absolute top-4 right-4 text-gray-500 hover:text-white">✕</button>
                        <div className="text-center space-y-2">
                            <span className="text-3xl">🔒</span>
                            <h3 className="text-lg font-bold font-[Rajdhani] text-white uppercase tracking-wider">{upgradeWarning.title}</h3>
                            <p className="text-xs text-gray-400 leading-relaxed">{upgradeWarning.desc}</p>
                        </div>
                        <div className="flex gap-3 pt-2">
                            <button 
                                onClick={() => {
                                    setUpgradeWarning(null);
                                    startCheckout(
                                        upgradeWarning.requiredTier === 'Pro' ? 'PRO SENTINEL' : 'COMPLIANCE SHIELD',
                                        upgradeWarning.price,
                                        upgradeWarning.requiredTier
                                    );
                                }}
                                className="flex-1 py-3 rounded-xl bg-gradient-to-r from-yellow-500 to-amber-500 text-black text-xs font-bold uppercase tracking-widest hover:opacity-90 transition-all"
                            >
                                Unlock for ₹{upgradeWarning.price}
                            </button>
                            <button 
                                onClick={() => setUpgradeWarning(null)}
                                className="flex-1 py-3 rounded-xl bg-white/5 border border-white/10 text-gray-400 text-xs font-bold uppercase hover:bg-white/10 transition-all"
                            >
                                Cancel
                            </button>
                        </div>
                    </div>
                </div>
            )}

            {/* CUSTOM RULE ADD MODAL */}
            {showAddRule && (
                <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/85 backdrop-blur-sm px-4">
                    <div className="w-full max-w-md bg-black/95 border border-white/10 rounded-2xl p-6 space-y-4 relative">
                        <button onClick={() => setShowAddRule(false)} className="absolute top-4 right-4 text-gray-500 hover:text-white">✕</button>
                        <h3 className="text-lg font-bold font-[Rajdhani] text-white uppercase tracking-wider">Add Custom Guard Rule</h3>
                        <form onSubmit={addCustomRule} className="space-y-4 text-xs">
                            <div>
                                <label className="block text-gray-500 mb-1">Rule Name</label>
                                <input value={newRuleName} onChange={e => setNewRuleName(e.target.value)} placeholder="e.g. Unknown Merchant Block"
                                    className="w-full bg-black border border-white/10 rounded-xl px-4 py-2.5 text-white" />
                            </div>
                            <div className="grid grid-cols-2 gap-3">
                                <div>
                                    <label className="block text-gray-500 mb-1">Field</label>
                                    <select value={newRuleField} onChange={e => setNewRuleField(e.target.value)} className="w-full bg-black border border-white/10 rounded-xl px-3 py-2.5 text-white">
                                        <option value="amount">Transaction Amount</option>
                                        <option value="counterparty">Counterparty ID</option>
                                    </select>
                                </div>
                                <div>
                                    <label className="block text-gray-500 mb-1">Operator</label>
                                    <select value={newRuleOperator} onChange={e => setNewRuleOperator(e.target.value)} className="w-full bg-black border border-white/10 rounded-xl px-3 py-2.5 text-white">
                                        <option value=">">&gt;</option>
                                        <option value="<">&lt;</option>
                                        <option value="==">equals</option>
                                        <option value="not_in">not whitelist</option>
                                    </select>
                                </div>
                            </div>
                            <div>
                                <label className="block text-gray-500 mb-1">Threshold Value</label>
                                <input value={newRuleThreshold} onChange={e => setNewRuleThreshold(e.target.value)} placeholder="e.g. 50000 or whitelist"
                                    className="w-full bg-black border border-white/10 rounded-xl px-4 py-2.5 text-white font-mono" />
                            </div>
                            <div>
                                <label className="block text-gray-500 mb-1">Severity Level</label>
                                <select value={newRuleSeverity} onChange={e => setNewRuleSeverity(e.target.value)} className="w-full bg-black border border-white/10 rounded-xl px-3 py-2.5 text-white">
                                    <option value="low">Low Alert</option>
                                    <option value="medium">Medium Warning</option>
                                    <option value="high">Critical Block</option>
                                </select>
                            </div>
                            <button type="submit" className="w-full py-3 rounded-xl bg-[#6FFAFF] text-black font-bold uppercase tracking-widest hover:opacity-90">
                                Deploy Guard Rule
                            </button>
                        </form>
                    </div>
                </div>
            )}

            {/* CHECKOUT & PAYMENT MODAL */}
            {showCheckout && targetPlan && (() => {
                const isTargetPremium = targetPlan.name === 'PRO SENTINEL' || targetPlan.name === 'COMPLIANCE SHIELD';
                return (
                    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/90 backdrop-blur-sm px-4">
                        <div className={`w-full max-w-lg bg-black/95 border ${isTargetPremium ? 'border-[#DFBA73]/25' : 'border-white/10'} rounded-2xl p-6 space-y-6 relative overflow-hidden transition-all duration-500`}>
                            {isTargetPremium && (
                                <div className="absolute inset-0 pointer-events-none overflow-hidden rounded-2xl">
                                    <div className="absolute top-[-50%] left-[-50%] w-[200%] h-[200%] bg-[radial-gradient(circle_at_center,rgba(223,186,115,0.03)_0,transparent_50%)] animate-[spin_40s_linear_infinite]" />
                                </div>
                            )}
                            <div className={`absolute top-0 left-0 right-0 h-0.5 bg-gradient-to-r ${isTargetPremium ? 'from-[#DFBA73] via-[#C59B27]' : 'from-[#6FFAFF] via-cyan-500'} to-transparent`} />
                            
                            {!checkoutProcessing && !checkoutSuccess ? (
                                <>
                                    <button onClick={() => setShowCheckout(false)} className="absolute top-4 right-4 text-gray-500 hover:text-white">✕</button>
                                    
                                    <div>
                                        <span className="text-[10px] text-gray-500 uppercase tracking-widest font-mono">SECURE GATEWAY CHECKOUT</span>
                                        <h3 className="text-xl font-bold font-[Rajdhani] text-white tracking-wider uppercase">Upgrade to {targetPlan.name}</h3>
                                        <p className={`text-xs ${isTargetPremium ? 'text-[#DFBA73]' : 'text-[#6FFAFF]'} font-mono mt-1`}>Due Now: ₹{targetPlan.price} / month</p>
                                    </div>

                                    {/* Payment Method Selection */}
                                    <div className="flex gap-1.5 bg-black/40 p-1 border border-white/5 rounded-xl">
                                        {[
                                            { id: 'card', label: 'Credit/Debit Card' },
                                            { id: 'upi', label: 'UPI / QR Scan' },
                                            { id: 'netbanking', label: 'Net Banking' }
                                        ].map(m => (
                                            <button 
                                                key={m.id}
                                                onClick={() => setPaymentMethod(m.id)}
                                                className={`flex-1 py-2 rounded-lg text-[10px] font-bold uppercase tracking-wider transition-all ${
                                                    paymentMethod === m.id 
                                                        ? isTargetPremium 
                                                            ? 'bg-[#DFBA73]/10 text-[#DFBA73] border border-[#DFBA73]/30 font-semibold shadow-[0_0_8px_rgba(223,186,115,0.15)]' 
                                                            : 'bg-white/10 text-white border border-white/10' 
                                                        : 'text-gray-500 hover:text-gray-300'
                                                }`}
                                            >
                                                {m.label}
                                            </button>
                                        ))}
                                    </div>

                                    {/* Form Fields based on payment method */}
                                    <div className="space-y-4">
                                        {paymentMethod === 'card' && (
                                            <div className="space-y-3.5 text-xs">
                                                <div>
                                                    <label className="block text-gray-500 mb-1 font-bold">Cardholder Name</label>
                                                    <input 
                                                        value={cardHolder} 
                                                        onChange={e => setCardHolder(e.target.value)}
                                                        placeholder="John Doe"
                                                        className={`w-full bg-black/40 border border-white/10 rounded-xl px-4 py-2.5 text-white focus:outline-none transition-colors ${isTargetPremium ? 'focus:border-[#DFBA73]/40' : 'focus:border-[#6FFAFF]/40'}`} 
                                                    />
                                                </div>
                                                <div>
                                                    <label className="block text-gray-500 mb-1 font-bold">Card Number</label>
                                                    <input 
                                                        value={cardNumber} 
                                                        onChange={e => setCardNumber(e.target.value.replace(/\D/g, '').replace(/(.{4})/g, '$1 ').trim())}
                                                        maxLength="19"
                                                        placeholder="4532 7182 9304 8821"
                                                        className={`w-full bg-black/40 border border-white/10 rounded-xl px-4 py-2.5 text-white font-mono focus:outline-none transition-colors ${isTargetPremium ? 'focus:border-[#DFBA73]/40' : 'focus:border-[#6FFAFF]/40'}`} 
                                                    />
                                                </div>
                                                <div className="grid grid-cols-2 gap-3">
                                                    <div>
                                                        <label className="block text-gray-500 mb-1 font-bold">Expiry Date</label>
                                                        <input 
                                                            value={cardExpiry} 
                                                            onChange={e => setCardExpiry(e.target.value)}
                                                            placeholder="MM/YY"
                                                            maxLength="5"
                                                            className={`w-full bg-black/40 border border-white/10 rounded-xl px-4 py-2.5 text-white font-mono focus:outline-none transition-colors ${isTargetPremium ? 'focus:border-[#DFBA73]/40' : 'focus:border-[#6FFAFF]/40'}`} 
                                                        />
                                                    </div>
                                                    <div>
                                                        <label className="block text-gray-500 mb-1 font-bold">CVV</label>
                                                        <input 
                                                            type="password"
                                                            value={cardCvv} 
                                                            onChange={e => setCardCvv(e.target.value.replace(/\D/g, ''))}
                                                            maxLength="3"
                                                            placeholder="•••"
                                                            className={`w-full bg-black/40 border border-white/10 rounded-xl px-4 py-2.5 text-white font-mono focus:outline-none transition-colors ${isTargetPremium ? 'focus:border-[#DFBA73]/40' : 'focus:border-[#6FFAFF]/40'}`} 
                                                        />
                                                    </div>
                                                </div>
                                            </div>
                                        )}

                                        {paymentMethod === 'upi' && (
                                            <div className={`flex flex-col items-center justify-center p-6 bg-black/30 border ${isTargetPremium ? 'border-[#DFBA73]/20' : 'border-white/5'} rounded-2xl text-center space-y-4`}>
                                                {/* Mock QR code SVG */}
                                                <svg className="w-32 h-32 text-white p-2 bg-white rounded-lg" viewBox="0 0 100 100">
                                                    <rect width="100" height="100" fill="white" />
                                                    <path d="M10 10h20v20h-20zM15 15h10v10h-10zM10 70h20v20h-20zM15 75h10v10h-10zM70 10h20v20h-20zM75 15h10v10h-10z" fill="black" />
                                                    <path d="M35 15h10v10h-10zM50 25h10v10h-10zM35 45h20v10h-20zM70 45h10v10h-10zM55 70h15v15h-15z" fill="black" />
                                                </svg>
                                                <div className="space-y-1">
                                                    <span className="text-[11px] text-gray-300 font-bold block">Scan QR Code via BHIM/UPI App</span>
                                                    <span className="text-[9px] text-gray-500 font-mono">Merchant: DETECTRA_SHIELD@sbi</span>
                                                </div>
                                            </div>
                                        )}

                                        {paymentMethod === 'netbanking' && (
                                            <div className="space-y-2 text-xs">
                                                <label className="block text-gray-500 font-bold">Select Bank Portal</label>
                                                <select className={`w-full bg-black border border-white/10 rounded-xl px-4 py-2.5 text-white focus:outline-none ${isTargetPremium ? 'focus:border-[#DFBA73]/40' : 'focus:border-[#6FFAFF]/40'}`}>
                                                    <option>State Bank of India (SBI)</option>
                                                    <option>HDFC Bank</option>
                                                    <option>ICICI Bank</option>
                                                    <option>Axis Bank</option>
                                                </select>
                                            </div>
                                        )}
                                    </div>

                                    <button 
                                        onClick={handlePay}
                                        className={`w-full py-4 rounded-xl text-black text-xs font-bold uppercase tracking-widest transition-all flex justify-center items-center gap-2 ${
                                            isTargetPremium 
                                                ? 'bg-gradient-to-r from-[#DFBA73] via-[#F5E2B3] to-[#C59B27] hover:opacity-90 shadow-[0_0_15px_rgba(223,186,115,0.3)]' 
                                                : 'bg-gradient-to-r from-[#6FFAFF] to-cyan-500 hover:opacity-90'
                                        }`}
                                    >
                                        Authorize Payment &amp; Deploy Shield
                                    </button>
                                </>
                            ) : checkoutProcessing ? (
                                /* SLEEK PROCESSING LOADER */
                                <div className="flex flex-col items-center justify-center py-16 text-center space-y-6">
                                    <div className={`w-12 h-12 rounded-full border-2 ${isTargetPremium ? 'border-t-[#DFBA73] border-[#DFBA73]/10' : 'border-t-[#6FFAFF] border-white/5'} animate-spin`} />
                                    <div className="space-y-2">
                                        <span className={`text-xs uppercase tracking-[0.25em] ${isTargetPremium ? 'text-[#DFBA73]' : 'text-[#6FFAFF]'} font-bold`}>PROCESSING PAYMENT</span>
                                        <p className="text-[11px] text-gray-400 font-mono max-w-sm">{checkoutProgressText}</p>
                                    </div>
                                </div>
                            ) : (
                                /* GLOWING PAYMENT SUCCESS SCREEN */
                                <div className="flex flex-col items-center justify-center py-10 text-center space-y-6">
                                    <motion.div 
                                        initial={{ scale: 0 }} 
                                        animate={{ scale: 1 }} 
                                        className={`w-16 h-16 rounded-full flex items-center justify-center text-2xl font-bold ${
                                            isTargetPremium 
                                                ? 'bg-[#DFBA73]/10 border-2 border-[#DFBA73] text-[#DFBA73] shadow-[0_0_20px_rgba(223,186,115,0.3)]' 
                                                : 'bg-green-500/10 border-2 border-green-500 text-green-400 shadow-[0_0_20px_rgba(34,197,94,0.3)]'
                                        }`}
                                    >
                                        ✓
                                    </motion.div>

                                    <div className="space-y-2">
                                        <span className={`text-[10px] ${isTargetPremium ? 'text-[#DFBA73]' : 'text-green-400'} font-bold uppercase tracking-widest font-mono`}>SHIELD ACTIVATED SUCCESSFULLY</span>
                                        <h3 className={`text-2xl font-bold font-[Rajdhani] tracking-wider ${isTargetPremium ? 'text-[#DFBA73] bg-gradient-to-r from-[#DFBA73] via-[#F5E2B3] to-[#C59B27] bg-clip-text text-transparent' : 'text-white'}`}>UPGRADE SECURED</h3>
                                        <p className="text-xs text-gray-400 max-w-xs leading-relaxed">
                                            Your billing verification is complete. Advanced GNN Mapping &amp; custom alerts have been successfully deployed.
                                        </p>
                                    </div>

                                    <div className={`w-full bg-black/40 border ${isTargetPremium ? 'border-[#DFBA73]/10' : 'border-white/5'} rounded-2xl p-4 text-left font-mono text-[10px] space-y-2 text-gray-400`}>
                                        <div className="flex justify-between">
                                            <span>PLAN ENROLLED:</span>
                                            <span className="text-white font-bold">{targetPlan.name}</span>
                                        </div>
                                        <div className="flex justify-between">
                                            <span>TRANSACTION HASH:</span>
                                            <span className="text-white font-bold">{mockTxHash}</span>
                                        </div>
                                        <div className="flex justify-between">
                                            <span>BILLING DATE:</span>
                                            <span className="text-white font-bold font-sans">2026-06-05</span>
                                        </div>
                                    </div>

                                    <button 
                                        onClick={() => { setShowCheckout(false); setDashTab('overview'); }}
                                        className={`w-full py-3.5 rounded-xl text-xs font-bold uppercase transition-all ${
                                            isTargetPremium 
                                                ? 'bg-[#DFBA73]/10 border border-[#DFBA73]/30 text-[#DFBA73] hover:bg-[#DFBA73] hover:text-black font-semibold' 
                                                : 'bg-white/5 border border-white/10 text-gray-300 hover:bg-white/10'
                                        }`}
                                    >
                                        Access Premium Dashboard
                                    </button>
                                </div>
                            )}
                        </div>
                    </div>
                );
            })()}

            {/* CONNECT BANK MODAL */}
            {showLinkModal && (
                <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-sm px-4">
                    <div className="w-full max-w-md bg-black/90 border border-white/10 rounded-2xl p-6 space-y-4 relative">
                        <button 
                            onClick={() => setShowLinkModal(false)}
                            className="absolute top-4 right-4 text-gray-500 hover:text-white"
                        >
                            ✕
                        </button>
                        <h3 className="text-lg font-bold font-[Rajdhani] text-white uppercase tracking-wider">Link Bank Account</h3>
                        <p className="text-xs text-gray-400 leading-relaxed">Select a bank to securely link transaction ledgers connected to Aadhaar: {verified.profile.aadhaar}</p>
                        
                        <div className="space-y-3">
                            <div>
                                <label className="block text-[9px] uppercase tracking-widest text-gray-500 mb-1">Select Bank</label>
                                <select 
                                    value={newBank} 
                                    onChange={e => setNewBank(e.target.value)}
                                    className="w-full bg-black border border-white/10 rounded-xl px-4 py-3 text-white text-sm focus:outline-none focus:border-[#6FFAFF]/60 cursor-pointer appearance-none"
                                >
                                    <option value="HDFC">HDFC Bank</option>
                                    <option value="AXIS">Axis Bank</option>
                                    <option value="PNB">Punjab National Bank</option>
                                    <option value="BOM">Bank of Maharashtra</option>
                                </select>
                            </div>

                            <button 
                                onClick={linkNewBank}
                                className="w-full py-3 rounded-xl bg-[#6FFAFF] text-black text-xs font-bold uppercase tracking-widest hover:opacity-90 transition-all"
                            >
                                Securely Link Ledger
                            </button>
                        </div>
                    </div>
                </div>
            )}

            {/* PMLA CERTIFICATE MODAL */}
            {showCertModal && (
                <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/95 backdrop-blur-sm px-4 overflow-y-auto">
                    <div className="w-full max-w-2xl bg-black border border-yellow-500/30 rounded-2xl p-8 space-y-6 relative my-8 print:border-none print:bg-white print:text-black">
                        <button 
                            onClick={() => setShowCertModal(false)}
                            className="absolute top-6 right-6 text-gray-500 hover:text-white print:hidden"
                        >
                            ✕
                        </button>

                        <div className="text-center space-y-2">
                            <span className="text-3xl">🏛️</span>
                            <h2 className="text-xl font-bold font-[Rajdhani] text-yellow-400 tracking-widest uppercase">RBI PMLA Safe-Harbor Certificate</h2>
                            <p className="text-[10px] text-gray-500 uppercase tracking-widest font-mono">DETECTRA COMPLIANCE REGISTRY – VERIFICATION HASH: {verified.profile.account_id}-{verified.profile.aadhaar.slice(-4)}</p>
                        </div>

                        <div className="border-t border-b border-white/10 py-6 space-y-4 text-xs font-mono leading-relaxed text-gray-300">
                            <div>
                                <span className="text-gray-500 block uppercase text-[9px] tracking-widest">Certified Party</span>
                                <span className="text-sm font-bold text-white">{verified.profile.name}</span>
                            </div>
                            <div className="grid grid-cols-2 gap-4">
                                <div>
                                    <span className="text-gray-500 block uppercase text-[9px] tracking-widest">Aadhaar Identification</span>
                                    <span className="text-white">XXXX XXXX {verified.profile.aadhaar.slice(-4)}</span>
                                </div>
                                <div>
                                    <span className="text-gray-500 block uppercase text-[9px] tracking-widest">GNN safety Index</span>
                                    <span className="text-green-400 font-bold">{100 - verified.profile.aml_risk_score}% Secure</span>
                                </div>
                            </div>
                            <div>
                                <span className="text-gray-500 block uppercase text-[9px] tracking-widest">PMLA Audit Confirmation</span>
                                <p className="text-gray-400 text-[11px]">
                                    We confirm that this customer profile does not exhibit any GNN-based clustering anomalies or topological layering indices. All mapped transfer pathways from {linkedBanks.join(', ')} conform to RBI circular PMLA-2002 regulatory guidelines.
                                </p>
                            </div>
                        </div>

                        <div className="flex justify-between items-center text-[9px] text-gray-600 font-mono">
                            <span>ISSUE DATE: 2026-06-05</span>
                            <span>DETECTRA FORENSIC SERVICE ID: DE-8205</span>
                        </div>

                        <div className="flex gap-3 print:hidden">
                            <button 
                                onClick={() => window.print()}
                                className="flex-1 py-3 rounded-xl bg-yellow-500 text-black text-xs font-bold uppercase tracking-widest hover:opacity-90 transition-all"
                            >
                                Print Official Copy
                            </button>
                            <button 
                                onClick={() => setShowCertModal(false)}
                                className="flex-1 py-3 rounded-xl bg-white/5 border border-white/10 text-gray-400 text-xs font-bold uppercase hover:bg-white/10 transition-all"
                            >
                                Close
                            </button>
                        </div>
                    </div>
                </div>
            )}
        </div>
    );
}
