import React, { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { FileText, Gavel, AlertTriangle, Send, Eye, Shield,
         LogIn, Clock, Download, User, CheckCircle, XCircle,
         ChevronRight, Calendar, TrendingUp, Package } from 'lucide-react';
import PageShell from '../../components/ui/PageShell';

const API = 'http://localhost:5001';
const STATUS_COLOR = { open: '#6FFAFF', under_review: '#f59e0b', escalated: '#ef4444', closed: '#22c55e' };
const SEV_COLOR = { critical: '#ef4444', high: '#f97316', medium: '#f59e0b', low: '#22c55e' };
const RISK_COLOR = { 'high': '#ef4444', 'high risk': '#ef4444', 'critical': '#dc2626', 'medium': '#f59e0b', 'medium risk': '#f59e0b', 'low': '#6FFAFF', 'safe': '#22c55e' };
const riskColor = r => RISK_COLOR[(r || '').toLowerCase()] || '#6FFAFF';

function Badge({ label, color }) {
  return (
    <span className="text-[9px] font-bold px-2 py-0.5 rounded-full border uppercase tracking-widest"
      style={{ color, borderColor: `${color}40`, background: `${color}15` }}>{label}</span>
  );
}

// ── User Login Gate ───────────────────────────────────────────────────────────
function UserLoginGate({ onLogin }) {
  const [accountId, setAccountId] = useState('');
  const [aadhaar, setAadhaar] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const handleLogin = async (e) => {
    e.preventDefault();
    setError(''); setLoading(true);
    try {
      const res = await fetch(`${API}/api/enforcement/user-login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ accountId, aadhaar: aadhaar.replace(/\s/g, '') }),
      });
      const data = await res.json();
      if (!res.ok) { setError(data.error || 'Verification failed'); }
      else { onLogin(data); }
    } catch { setError('Cannot reach server. Please try again.'); }
    setLoading(false);
  };

  return (
    <div className="min-h-[70vh] flex items-center justify-center">
      <motion.div initial={{ opacity: 0, scale: 0.96, y: 16 }} animate={{ opacity: 1, scale: 1, y: 0 }} transition={{ duration: 0.4 }}
        className="w-full max-w-md">
        <div className="bg-black/40 border border-white/10 rounded-2xl p-8">
          {/* Header */}
          <div className="text-center mb-8">
            <div className="w-14 h-14 rounded-2xl bg-[#6FFAFF]/08 border border-[#6FFAFF]/25 flex items-center justify-center mx-auto mb-4"
              style={{ boxShadow: '0 0 24px rgba(111,250,255,0.15)' }}>
              <Shield size={28} color="#6FFAFF" />
            </div>
            <h2 className="text-xl font-[Rajdhani] font-bold uppercase tracking-widest text-white mb-1">Citizen Enforcement Portal</h2>
            <p className="text-xs text-gray-500">Verify your identity to view your account risk status and enforcement actions</p>
          </div>

          <form onSubmit={handleLogin} className="space-y-5">
            <div>
              <label className="text-[10px] uppercase tracking-widest text-gray-500 block mb-2">Account ID</label>
              <input value={accountId} onChange={e => setAccountId(e.target.value)} placeholder="e.g. SBI1000 or HDFC2345" required
                className="w-full bg-black/40 border border-white/10 rounded-xl px-4 py-3 text-sm text-white placeholder-gray-600 focus:outline-none focus:border-[#6FFAFF]/40 transition-colors" />
            </div>
            <div>
              <label className="text-[10px] uppercase tracking-widest text-gray-500 block mb-2">Aadhaar Number</label>
              <input value={aadhaar} onChange={e => setAadhaar(e.target.value)} placeholder="XXXX XXXX XXXX" required maxLength={14}
                className="w-full bg-black/40 border border-white/10 rounded-xl px-4 py-3 text-sm text-white placeholder-gray-600 focus:outline-none focus:border-[#6FFAFF]/40 transition-colors" />
              <p className="text-[10px] text-gray-600 mt-1.5">Your Aadhaar is used only for verification and is never stored</p>
            </div>

            {error && (
              <motion.div initial={{ opacity: 0, y: -4 }} animate={{ opacity: 1, y: 0 }}
                className="flex items-center gap-2 p-3 bg-red-500/08 border border-red-500/20 rounded-xl text-sm text-red-400">
                <XCircle size={14} className="shrink-0" /> {error}
              </motion.div>
            )}

            <button type="submit" disabled={loading}
              className="w-full flex items-center justify-center gap-2 py-3 text-xs font-bold uppercase tracking-widest rounded-xl border border-[#6FFAFF]/30 text-[#6FFAFF] hover:bg-[#6FFAFF]/10 transition-all disabled:opacity-40"
              style={{ background: loading ? 'rgba(111,250,255,0.05)' : '' }}>
              {loading ? <><span className="w-4 h-4 border-2 border-[#6FFAFF]/30 border-t-[#6FFAFF] rounded-full animate-spin" />Verifying...</> : <><LogIn size={15} />Verify & Access</>}
            </button>
          </form>

          <div className="mt-6 pt-5 border-t border-white/5 text-center text-[10px] text-gray-600">
            Secured · Data from RBI-regulated sources · No data is stored
          </div>
        </div>
      </motion.div>
    </div>
  );
}

// ── User Risk Dashboard ───────────────────────────────────────────────────────
function UserRiskDashboard({ session, onLogout }) {
  const [profile, setProfile] = useState(null);
  const [loading, setLoading] = useState(true);
  const [tab, setTab] = useState('overview');

  useEffect(() => {
    fetch(`${API}/api/enforcement/user-profile/${session.accountId}`)
      .then(r => r.json()).then(d => { setProfile(d); setLoading(false); })
      .catch(() => setLoading(false));
  }, [session.accountId]);

  if (loading) return <div className="flex justify-center py-20"><div className="w-10 h-10 rounded-full border-2 border-[#6FFAFF]/30 border-t-[#6FFAFF] animate-spin" /></div>;
  if (!profile) return <div className="text-center text-gray-500 py-20">Could not load profile</div>;

  const rc = riskColor(profile.riskCategory);
  const isHighRisk = ['high', 'high risk', 'critical'].includes((profile.riskCategory || '').toLowerCase());

  return (
    <div className="space-y-6">
      {/* Header bar */}
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-[#6FFAFF]/08 border border-[#6FFAFF]/20 flex items-center justify-center">
            <User size={18} color="#6FFAFF" />
          </div>
          <div>
            <div className="text-base font-bold font-[Rajdhani] text-white">{profile.name}</div>
            <div className="text-xs text-gray-500">{session.maskedAadhaar} · {profile.bank} · {profile.accountId}</div>
          </div>
        </div>
        <div className="flex items-center gap-3">
          <span className="text-[10px] font-bold px-3 py-1 rounded-full border uppercase tracking-widest"
            style={{ color: rc, borderColor: `${rc}40`, background: `${rc}12` }}>{profile.riskCategory}</span>
          <button onClick={onLogout} className="text-xs text-gray-500 hover:text-white border border-white/10 rounded-full px-3 py-1 transition-colors">Sign out</button>
        </div>
      </div>

      {/* SAR Deadline Alert */}
      {profile.sarDeadline && (
        <motion.div initial={{ opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }}
          className={`flex items-center gap-3 p-4 rounded-xl border ${profile.sarDaysLeft <= 2 ? 'bg-red-500/08 border-red-500/30' : 'bg-yellow-500/08 border-yellow-500/30'}`}>
          <Clock size={18} className={profile.sarDaysLeft <= 2 ? 'text-red-400' : 'text-yellow-400'} />
          <div>
            <div className={`text-sm font-bold ${profile.sarDaysLeft <= 2 ? 'text-red-400' : 'text-yellow-400'}`}>
              SAR Filing Deadline: {profile.sarDeadline}
            </div>
            <div className="text-xs text-gray-400 mt-0.5">
              {profile.sarDaysLeft > 0 ? `${profile.sarDaysLeft} day${profile.sarDaysLeft !== 1 ? 's' : ''} remaining` : 'OVERDUE'} — RBI mandates SAR within 7 days of suspicious activity detection
            </div>
          </div>
        </motion.div>
      )}

      {/* Tabs */}
      <div className="flex gap-2 flex-wrap">
        {[['overview', 'Overview'], ['transactions', 'Transactions'], ['alerts', 'Alerts'], ['evidence', 'Evidence Bundle'], ['timeline', 'Timeline']].map(([id, label]) => (
          <button key={id} onClick={() => setTab(id)}
            className={`px-4 py-1.5 text-xs rounded-full border uppercase tracking-widest transition-all ${tab === id ? 'bg-[#6FFAFF]/10 border-[#6FFAFF]/40 text-[#6FFAFF]' : 'border-white/10 text-gray-500 hover:text-white'}`}>
            {label}
          </button>
        ))}
      </div>

      <AnimatePresence mode="wait">
        <motion.div key={tab} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: 0.2 }}>
          {tab === 'overview' && <UserOverview profile={profile} />}
          {tab === 'transactions' && <UserTransactions transactions={profile.transactions} />}
          {tab === 'alerts' && <UserAlerts alerts={profile.alerts} />}
          {tab === 'evidence' && <EvidenceBundle profile={profile} />}
          {tab === 'timeline' && <EscalationTimeline profile={profile} />}
        </motion.div>
      </AnimatePresence>
    </div>
  );
}

function UserOverview({ profile }) {
  const rc = riskColor(profile.riskCategory);
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        {[
          { label: 'Total Transactions', value: profile.totalTransactions, color: '#6FFAFF' },
          { label: 'Total Credit', value: `₹${(profile.totalCredit / 1e5).toFixed(1)}L`, color: '#22c55e' },
          { label: 'Total Debit', value: `₹${(profile.totalDebit / 1e5).toFixed(1)}L`, color: '#ef4444' },
          { label: 'Net Flow', value: `₹${((profile.netFlow || 0) / 1e5).toFixed(1)}L`, color: profile.netFlow >= 0 ? '#22c55e' : '#ef4444' },
        ].map(s => (
          <div key={s.label} className="bg-black/30 border border-white/5 rounded-xl p-4 relative overflow-hidden">
            <div className="absolute top-0 left-0 right-0 h-0.5" style={{ background: `linear-gradient(90deg, ${s.color}, transparent)` }} />
            <div className="text-[9px] uppercase tracking-widest text-gray-500 mb-1">{s.label}</div>
            <div className="text-xl font-bold font-[Rajdhani]" style={{ color: s.color }}>{s.value}</div>
          </div>
        ))}
      </div>
      <div className="grid md:grid-cols-2 gap-4">
        <div className="bg-black/30 border border-white/5 rounded-xl p-4 space-y-3">
          <div className="text-[10px] uppercase tracking-widest text-gray-500">Account Details</div>
          {[['Bank', profile.bank], ['Account Type', profile.accountType], ['Status', profile.accountStatus], ['Branch', profile.branchCode], ['City', `${profile.city}, ${profile.state}`], ['Occupation', profile.occupation], ['KYC Level', profile.kycLevel], ['KYC Refresh Due', profile.kycRefreshDue], ['Account Opened', profile.accountOpenDate], ['Last Transaction', profile.lastTransactionDate]].map(([k, v]) => (
            <div key={k} className="flex justify-between text-xs border-b border-white/3 pb-2 last:border-0 last:pb-0">
              <span className="text-gray-500">{k}</span>
              <span className="text-white font-medium">{v || '—'}</span>
            </div>
          ))}
        </div>
        <div className="bg-black/30 border border-white/5 rounded-xl p-4">
          <div className="text-[10px] uppercase tracking-widest text-gray-500 mb-3">Risk Assessment</div>
          <div className="flex items-center gap-3 mb-4">
            <div className="w-16 h-16 rounded-full border-4 flex items-center justify-center" style={{ borderColor: rc }}>
              <span className="text-xs font-bold font-[Rajdhani]" style={{ color: rc }}>{profile.riskCategory?.toUpperCase()}</span>
            </div>
            <div>
              <div className="text-sm font-bold text-white">{profile.riskCategory} Risk</div>
              <div className="text-xs text-gray-500 mt-0.5">Based on transaction patterns and KYC status</div>
            </div>
          </div>
          {profile.alerts?.length > 0 && (
            <div className="p-3 bg-red-500/05 border border-red-500/20 rounded-xl">
              <div className="text-[10px] uppercase tracking-widest text-red-400 mb-1">{profile.alerts.length} Active Alert{profile.alerts.length !== 1 ? 's' : ''}</div>
              <div className="text-xs text-gray-400">{profile.alerts[0]?.message}</div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

function UserTransactions({ transactions }) {
  if (!transactions?.length) return <div className="text-center text-gray-500 py-12 text-sm">No transactions found</div>;
  return (
    <div className="space-y-2">
      {transactions.map((tx, i) => {
        const isCredit = tx.TxnType === 'Credit';
        return (
          <motion.div key={i} initial={{ opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: i * 0.03 }}
            className="flex items-center gap-4 p-3 bg-black/30 border border-white/5 rounded-xl hover:border-white/10 transition-all">
            <div className={`w-8 h-8 rounded-lg flex items-center justify-center shrink-0 ${isCredit ? 'bg-green-500/10 border border-green-500/20' : 'bg-red-500/10 border border-red-500/20'}`}>
              <TrendingUp size={14} className={isCredit ? 'text-green-400' : 'text-red-400 rotate-180'} />
            </div>
            <div className="flex-1 min-w-0">
              <div className="text-xs font-medium text-white truncate">{tx.transaction_id || '—'}</div>
              <div className="text-[10px] text-gray-500">{String(tx.transaction_timestamp || '').slice(0, 16)} · {tx.payment_system || '—'}</div>
            </div>
            <div className="text-right shrink-0">
              <div className={`text-sm font-bold font-[Rajdhani] ${isCredit ? 'text-green-400' : 'text-red-400'}`}>
                {isCredit ? '+' : '-'}₹{Number(tx.Amount || 0).toLocaleString('en-IN', { maximumFractionDigits: 0 })}
              </div>
              <div className="text-[10px] text-gray-500">{tx.TxnType}</div>
            </div>
          </motion.div>
        );
      })}
    </div>
  );
}

function UserAlerts({ alerts }) {
  if (!alerts?.length) return (
    <div className="flex flex-col items-center justify-center py-16 text-gray-600">
      <CheckCircle size={32} className="mb-3 opacity-30" />
      <p className="text-sm">No alerts on your account</p>
    </div>
  );
  return (
    <div className="space-y-3">
      {alerts.map((a, i) => (
        <motion.div key={i} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.05 }}
          className="flex gap-3 p-4 rounded-xl border" style={{ background: `${SEV_COLOR[a.severity] || '#f59e0b'}08`, borderColor: `${SEV_COLOR[a.severity] || '#f59e0b'}25` }}>
          <AlertTriangle size={16} style={{ color: SEV_COLOR[a.severity] || '#f59e0b' }} className="shrink-0 mt-0.5" />
          <div>
            <div className="text-sm font-bold text-white">{a.message}</div>
            <div className="text-xs text-gray-400 mt-0.5">{String(a.timestamp || '').slice(0, 16)}</div>
          </div>
          <Badge label={a.severity} color={SEV_COLOR[a.severity] || '#f59e0b'} />
        </motion.div>
      ))}
    </div>
  );
}

function EvidenceBundle({ profile }) {
  const [generated, setGenerated] = useState(false);
  const [bundle, setBundle] = useState(null);

  const generate = () => {
    const b = {
      generatedAt: new Date().toISOString(),
      accountId: profile.accountId,
      name: profile.name,
      bank: profile.bank,
      riskCategory: profile.riskCategory,
      totalTransactions: profile.totalTransactions,
      totalCredit: profile.totalCredit,
      totalDebit: profile.totalDebit,
      netFlow: profile.netFlow,
      alerts: profile.alerts,
      sarDeadline: profile.sarDeadline,
      recentTransactions: profile.transactions?.slice(0, 10),
    };
    setBundle(b);
    setGenerated(true);
  };

  const download = () => {
    const blob = new Blob([JSON.stringify(bundle, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url; a.download = `evidence_${profile.accountId}_${Date.now()}.json`;
    a.click(); URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-4 max-w-2xl">
      <p className="text-xs text-gray-500">Compile your account data, alerts, and transaction history into a downloadable evidence package for regulatory submission.</p>
      {!generated ? (
        <button onClick={generate}
          className="flex items-center gap-2 px-6 py-3 text-xs font-bold uppercase tracking-widest rounded-xl border border-[#6FFAFF]/30 text-[#6FFAFF] hover:bg-[#6FFAFF]/10 transition-all">
          <Package size={15} /> Generate Evidence Bundle
        </button>
      ) : (
        <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-4">
          <div className="p-4 bg-green-500/05 border border-green-500/20 rounded-xl flex items-center gap-3">
            <CheckCircle size={18} className="text-green-400 shrink-0" />
            <div>
              <div className="text-sm font-bold text-green-400">Bundle Ready</div>
              <div className="text-xs text-gray-400 mt-0.5">Generated at {new Date(bundle.generatedAt).toLocaleString('en-IN')}</div>
            </div>
          </div>
          <div className="bg-black/30 border border-white/5 rounded-xl p-4 space-y-2">
            <div className="text-[10px] uppercase tracking-widest text-gray-500 mb-3">Bundle Contents</div>
            {[['Account Profile', '✓ Included'], ['Risk Assessment', `✓ ${bundle.riskCategory}`], ['Transaction History', `✓ ${bundle.recentTransactions?.length || 0} records`], ['Active Alerts', `✓ ${bundle.alerts?.length || 0} alerts`], ['SAR Deadline', bundle.sarDeadline ? `✓ ${bundle.sarDeadline}` : '— Not applicable']].map(([k, v]) => (
              <div key={k} className="flex justify-between text-xs border-b border-white/3 pb-2 last:border-0">
                <span className="text-gray-500">{k}</span>
                <span className="text-[#6FFAFF]">{v}</span>
              </div>
            ))}
          </div>
          <button onClick={download}
            className="flex items-center gap-2 px-6 py-3 text-xs font-bold uppercase tracking-widest rounded-xl border border-[#6FFAFF]/30 text-[#6FFAFF] hover:bg-[#6FFAFF]/10 transition-all">
            <Download size={15} /> Download JSON Bundle
          </button>
        </motion.div>
      )}
    </div>
  );
}

function EscalationTimeline({ profile }) {
  const events = [
    { date: profile.accountOpenDate, label: 'Account Opened', icon: <User size={12} />, color: '#6FFAFF' },
    { date: profile.lastTransactionDate, label: 'Last Transaction Recorded', icon: <TrendingUp size={12} />, color: '#f59e0b' },
    ...(profile.alerts?.map(a => ({ date: String(a.timestamp || '').slice(0, 10), label: a.message, icon: <AlertTriangle size={12} />, color: '#ef4444' })) || []),
    ...(profile.sarDeadline ? [{ date: profile.sarDeadline, label: 'SAR Filing Deadline', icon: <Clock size={12} />, color: profile.sarDaysLeft <= 2 ? '#ef4444' : '#f59e0b' }] : []),
  ].filter(e => e.date).sort((a, b) => new Date(a.date) - new Date(b.date));

  return (
    <div className="space-y-2 max-w-xl">
      <p className="text-xs text-gray-500 mb-4">Chronological view of account events and enforcement milestones</p>
      {events.map((ev, i) => (
        <motion.div key={i} initial={{ opacity: 0, x: -10 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: i * 0.06 }}
          className="flex gap-4 items-start">
          <div className="flex flex-col items-center">
            <div className="w-7 h-7 rounded-full border flex items-center justify-center shrink-0"
              style={{ borderColor: `${ev.color}40`, background: `${ev.color}12`, color: ev.color }}>{ev.icon}</div>
            {i < events.length - 1 && <div className="w-px flex-1 mt-1" style={{ background: `${ev.color}20`, minHeight: 24 }} />}
          </div>
          <div className="pb-4">
            <div className="text-xs font-bold text-white">{ev.label}</div>
            <div className="text-[10px] text-gray-500 mt-0.5 flex items-center gap-1"><Calendar size={9} />{ev.date}</div>
          </div>
        </motion.div>
      ))}
    </div>
  );
}

// ── Analyst Tabs (SAR Queue + Case Tracker) ───────────────────────────────────
function SARQueue() {
  const [queue, setQueue] = useState([]);
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    fetch(`${API}/api/enforcement/sar-queue`).then(r => r.json())
      .then(d => { setQueue(d.queue || FALLBACK_SAR); setLoading(false); })
      .catch(() => { setQueue(FALLBACK_SAR); setLoading(false); });
  }, []);
  return (
    <div className="space-y-3">
      {loading ? <div className="flex justify-center py-12"><div className="w-8 h-8 rounded-full border-2 border-[#6FFAFF]/30 border-t-[#6FFAFF] animate-spin" /></div>
        : (queue.length ? queue : FALLBACK_SAR).map((sar, i) => (
          <motion.div key={sar.sar_id || i} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.04 }}
            className="flex items-center gap-4 p-4 bg-black/30 border border-white/5 rounded-xl hover:border-white/15 transition-all">
            <div className="w-10 h-10 rounded-lg bg-[#6FFAFF]/10 border border-[#6FFAFF]/20 flex items-center justify-center shrink-0">
              <FileText size={15} className="text-[#6FFAFF]" />
            </div>
            <div className="flex-1 min-w-0">
              <div className="flex items-center gap-2 flex-wrap mb-1">
                <span className="text-sm font-bold text-white font-[Rajdhani]">{sar.sar_id}</span>
                <Badge label={sar.severity || 'medium'} color={SEV_COLOR[sar.severity] || '#f59e0b'} />
                <Badge label={sar.status || 'draft'} color={STATUS_COLOR[sar.status] || '#6FFAFF'} />
              </div>
              <p className="text-xs text-gray-500 truncate">{sar.report_reason || 'Suspicious activity detected'}</p>
            </div>
            <div className="text-right shrink-0">
              <div className="text-xs text-gray-500">{sar.generated_date || '—'}</div>
              <div className="text-xs text-[#6FFAFF] mt-0.5">Chain #{sar.chain_id}</div>
            </div>
          </motion.div>
        ))}
    </div>
  );
}

function CaseTracker() {
  const [cases, setCases] = useState([]);
  const [statusFilter, setStatusFilter] = useState('');
  const [selected, setSelected] = useState(null);
  const [detail, setDetail] = useState(null);
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    const url = statusFilter ? `${API}/api/enforcement/cases?status=${statusFilter}` : `${API}/api/enforcement/cases`;
    fetch(url).then(r => r.json()).then(d => { setCases(d.cases || []); setLoading(false); }).catch(() => { setCases(FALLBACK_CASES); setLoading(false); });
  }, [statusFilter]);
  const openDetail = (cid) => {
    setSelected(cid);
    fetch(`${API}/api/enforcement/cases/${cid}`).then(r => r.json()).then(setDetail).catch(() => {});
  };
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2">
        {['', 'open', 'under_review', 'escalated', 'closed'].map(s => (
          <button key={s} onClick={() => setStatusFilter(s)}
            className={`px-4 py-1.5 text-xs rounded-full border uppercase tracking-widest transition-all ${statusFilter === s ? 'bg-[#6FFAFF]/10 border-[#6FFAFF]/40 text-[#6FFAFF]' : 'border-white/10 text-gray-500 hover:text-white'}`}>
            {s || 'All'}
          </button>
        ))}
      </div>
      <div className="grid md:grid-cols-[1fr_400px] gap-4">
        <div className="space-y-2 overflow-y-auto" style={{ maxHeight: '65vh' }}>
          {loading ? <div className="flex justify-center py-12"><div className="w-8 h-8 rounded-full border-2 border-[#6FFAFF]/30 border-t-[#6FFAFF] animate-spin" /></div>
            : (cases.length ? cases : FALLBACK_CASES).map((c, i) => {
              const cid = c.chain_id ?? i; const status = c.case_status || 'open';
              return (
                <motion.button key={cid} initial={{ opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: i * 0.03 }}
                  onClick={() => openDetail(cid)}
                  className={`w-full text-left p-4 rounded-xl border transition-all ${selected === cid ? 'border-[#6FFAFF]/40 bg-[#6FFAFF]/5' : 'border-white/5 hover:border-white/15 bg-black/20'}`}>
                  <div className="flex items-center justify-between mb-1.5">
                    <span className="text-sm font-bold text-white font-[Rajdhani]">Chain #{cid}</span>
                    <Badge label={status.replace('_', ' ')} color={STATUS_COLOR[status] || '#6FFAFF'} />
                  </div>
                  <p className="text-xs text-gray-500 truncate">{c.suspicion_reason || c.typology || 'Suspicious chain detected'}</p>
                  {c.total_amount && <p className="text-xs text-[#6FFAFF] mt-1">₹{parseFloat(c.total_amount).toLocaleString('en-IN', { maximumFractionDigits: 0 })}</p>}
                </motion.button>
              );
            })}
        </div>
        <AnimatePresence mode="wait">
          {selected && detail ? (
            <motion.div key={selected} initial={{ opacity: 0, x: 10 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0 }}>
              <CaseDetailPanel detail={detail} />
            </motion.div>
          ) : (
            <div className="flex flex-col items-center justify-center h-48 text-gray-600 bg-black/20 rounded-2xl border border-white/5">
              <Eye size={24} className="mb-2 opacity-30" /><p className="text-xs">Select a case to view details</p>
            </div>
          )}
        </AnimatePresence>
      </div>
    </div>
  );
}

function CaseDetailPanel({ detail }) {
  const [groqOutput, setGroqOutput] = useState(''); const [groqLoading, setGroqLoading] = useState(false); const [groqType, setGroqType] = useState('');
  const chain = detail.chainInfo || {}; const sar = detail.sarInfo || {};
  const callGroq = async (type) => {
    setGroqLoading(true); setGroqType(type); setGroqOutput('');
    const endpoint = type === 'summary' ? 'generate-summary' : 'generate-escalation';
    try {
      const res = await fetch(`${API}/api/enforcement/${endpoint}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ caseData: chain }) });
      const data = await res.json();
      setGroqOutput(data.summary || data.escalation || data.error || 'No output');
    } catch { setGroqOutput('Cannot reach backend.'); }
    setGroqLoading(false);
  };
  return (
    <div className="bg-black/40 border border-white/10 rounded-2xl p-5 space-y-4 overflow-y-auto" style={{ maxHeight: '65vh' }}>
      <h3 className="text-base font-[Rajdhani] font-bold text-white">Chain #{detail.chainId}</h3>
      <div className="grid grid-cols-2 gap-2">
        {[['Typology', chain.typology || '—'], ['Risk Score', parseFloat(chain.chain_risk_score || 0).toFixed(3)], ['Total Amount', chain.total_amount ? `₹${parseFloat(chain.total_amount).toLocaleString('en-IN', { maximumFractionDigits: 0 })}` : '—'], ['Case Status', (chain.case_status || '—').replace('_', ' ')], ['Chain Length', chain.chain_length || '—'], ['Linked Banks', chain.linked_banks ? String(chain.linked_banks).split('|').length + ' banks' : '—']].map(([k, v]) => (
          <div key={k} className="bg-black/30 rounded-lg p-2.5 border border-white/5">
            <div className="text-[9px] uppercase tracking-widest text-gray-500">{k}</div>
            <div className="text-xs font-bold text-[#6FFAFF] mt-0.5 truncate">{v}</div>
          </div>
        ))}
      </div>
      {sar.sar_id && <div className="p-3 bg-[#6FFAFF]/5 border border-[#6FFAFF]/20 rounded-xl"><p className="text-[10px] uppercase tracking-widest text-[#6FFAFF] mb-1">SAR on File</p><p className="text-xs text-gray-300">{sar.sar_id} · {sar.status}</p><p className="text-xs text-gray-500 mt-0.5">{sar.report_reason}</p></div>}
      <div>
        <p className="text-[10px] uppercase tracking-widest text-gray-500 mb-2">AI Enforcement Assistant</p>
        <div className="flex gap-2 flex-wrap">
          <button onClick={() => callGroq('summary')} disabled={groqLoading} className="px-3 py-1.5 text-[10px] rounded-lg border border-[#6FFAFF]/30 text-[#6FFAFF] hover:bg-[#6FFAFF]/10 transition-all disabled:opacity-40 uppercase tracking-widest">{groqLoading && groqType === 'summary' ? 'Generating...' : 'Investigator Summary'}</button>
          <button onClick={() => callGroq('escalation')} disabled={groqLoading} className="px-3 py-1.5 text-[10px] rounded-lg border border-red-500/30 text-red-400 hover:bg-red-500/10 transition-all disabled:opacity-40 uppercase tracking-widest">{groqLoading && groqType === 'escalation' ? 'Generating...' : 'Escalation Note'}</button>
        </div>
        <AnimatePresence>
          {groqOutput && <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} className="mt-3 p-3 bg-black/40 border border-white/10 rounded-xl"><p className="text-[10px] uppercase tracking-widest text-gray-500 mb-2">{groqType === 'summary' ? 'Investigator Summary' : 'Escalation Note'}</p><p className="text-xs text-gray-300 leading-relaxed">{groqOutput}</p></motion.div>}
        </AnimatePresence>
      </div>
    </div>
  );
}

// ── Main Enforcement Component ────────────────────────────────────────────────
export default function Enforcement() {
  const [mode, setMode] = useState('select'); // 'select' | 'user' | 'analyst'
  const [userSession, setUserSession] = useState(null);
  const [analystTab, setAnalystTab] = useState('cases');

  const handleUserLogin = (session) => { setUserSession(session); setMode('user'); };
  const handleUserLogout = () => { setUserSession(null); setMode('select'); };

  return (
    <PageShell badge="Enforcement Intelligence" title="ENFORCEMENT" titleHighlight="CENTER" subtitle="Citizen risk portal, case tracking, SAR queue, evidence bundles, and AI-powered investigator tools.">
      {mode === 'select' && (
        <div className="grid md:grid-cols-2 gap-6 max-w-2xl">
          {[
            { id: 'user', icon: <User size={28} color="#6FFAFF" />, title: 'Citizen Portal', desc: 'Verify with Aadhaar + Account ID to view your personal risk status, transaction history, and enforcement actions', color: '#6FFAFF' },
            { id: 'analyst', icon: <Gavel size={28} color="#f59e0b" />, title: 'Analyst Dashboard', desc: 'Access case tracker, SAR queue, and AI-powered enforcement tools for investigators', color: '#f59e0b' },
          ].map(opt => (
            <motion.button key={opt.id} whileHover={{ scale: 1.02 }} whileTap={{ scale: 0.98 }}
              onClick={() => setMode(opt.id)}
              className="p-6 bg-black/40 border border-white/10 rounded-2xl text-left hover:border-white/20 transition-all">
              <div className="w-12 h-12 rounded-xl flex items-center justify-center mb-4" style={{ background: `${opt.color}10`, border: `1px solid ${opt.color}25` }}>{opt.icon}</div>
              <div className="text-base font-bold font-[Rajdhani] uppercase tracking-widest text-white mb-2">{opt.title}</div>
              <p className="text-xs text-gray-500 leading-relaxed">{opt.desc}</p>
            </motion.button>
          ))}
        </div>
      )}

      {mode === 'user' && !userSession && <UserLoginGate onLogin={handleUserLogin} />}
      {mode === 'user' && userSession && <UserRiskDashboard session={userSession} onLogout={handleUserLogout} />}

      {mode === 'analyst' && (
        <div>
          <div className="flex gap-2 mb-8 flex-wrap">
            <button onClick={() => setMode('select')} className="px-4 py-1.5 text-xs rounded-full border border-white/10 text-gray-500 hover:text-white transition-all">← Back</button>
            {[['cases', 'Case Tracker', <Gavel size={13} />], ['sar', 'SAR Queue', <FileText size={13} />]].map(([id, label, icon]) => (
              <button key={id} onClick={() => setAnalystTab(id)}
                className={`flex items-center gap-1.5 px-5 py-2 text-xs font-[Inter] uppercase tracking-widest rounded-full border transition-all ${analystTab === id ? 'bg-[#6FFAFF]/10 border-[#6FFAFF]/40 text-[#6FFAFF]' : 'border-white/10 text-gray-500 hover:text-white'}`}>
                {icon}{label}
              </button>
            ))}
          </div>
          <AnimatePresence mode="wait">
            <motion.div key={analystTab} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}>
              {analystTab === 'cases' && <CaseTracker />}
              {analystTab === 'sar' && <SARQueue />}
            </motion.div>
          </AnimatePresence>
        </div>
      )}
    </PageShell>
  );
}

const FALLBACK_SAR = [
  { sar_id: 'SAR-2024-0001', chain_id: 1, report_reason: 'Rapid fund movement with no business justification', severity: 'critical', status: 'submitted', generated_date: '2024-06-15' },
  { sar_id: 'SAR-2024-0002', chain_id: 2, report_reason: 'Structuring pattern to avoid CTR', severity: 'high', status: 'draft', generated_date: '2024-06-18' },
  { sar_id: 'SAR-2024-0003', chain_id: 3, report_reason: 'Circular fund flow detected', severity: 'high', status: 'acknowledged', generated_date: '2024-06-20' },
];
const FALLBACK_CASES = [
  { chain_id: 1, case_status: 'open', suspicion_reason: 'Rapid fund movement', total_amount: 2450000, typology: 'layering' },
  { chain_id: 2, case_status: 'under_review', suspicion_reason: 'Structuring pattern', total_amount: 1820000, typology: 'fan-out' },
  { chain_id: 3, case_status: 'escalated', suspicion_reason: 'Circular flow detected', total_amount: 3100000, typology: 'circular-flow' },
];
