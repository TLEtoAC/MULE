import React, { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { FileText, AlertTriangle, BarChart2, Shield, Send, ChevronDown, ChevronUp } from 'lucide-react';
import PageShell from '../../components/ui/PageShell';
import StatCard from '../../components/ui/StatCard';

const API = 'http://localhost:5001';

function TabBtn({ active, onClick, children }) {
  return (
    <button
      onClick={onClick}
      className={`px-5 py-2 text-xs font-[Inter] uppercase tracking-widest rounded-full transition-all border ${
        active
          ? 'bg-[#6FFAFF]/10 border-[#6FFAFF]/40 text-[#6FFAFF]'
          : 'border-white/10 text-gray-500 hover:text-white hover:border-white/20'
      }`}
    >
      {children}
    </button>
  );
}

function GlassPanel({ children, className = '' }) {
  return (
    <div className={`bg-black/40 border border-white/10 rounded-2xl p-5 ${className}`}>
      {children}
    </div>
  );
}

// ── Policy Feed ───────────────────────────────────────────────────────────────
function PolicyFeed() {
  const [docs, setDocs] = useState([]);
  const [search, setSearch] = useState('');

  useEffect(() => {
    fetch(`${API}/api/rbi/docs`)
      .then(r => r.json())
      .then(d => setDocs(d.docs || []))
      .catch(() => setDocs(FALLBACK_DOCS));
  }, []);

  const filtered = docs.filter(d =>
    d.title.toLowerCase().includes(search.toLowerCase()) ||
    d.category.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="space-y-4">
      <input
        value={search}
        onChange={e => setSearch(e.target.value)}
        placeholder="Search documents..."
        className="w-full bg-black/40 border border-white/10 rounded-xl px-4 py-2.5 text-sm text-white placeholder-gray-600 focus:outline-none focus:border-[#6FFAFF]/40"
      />
      <div className="grid gap-3">
        {(filtered.length ? filtered : FALLBACK_DOCS).map((doc, i) => (
          <motion.div
            key={i}
            initial={{ opacity: 0, x: -10 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ delay: i * 0.05 }}
            className="flex items-start gap-4 p-4 bg-black/30 border border-white/5 rounded-xl hover:border-[#6FFAFF]/20 transition-all group"
          >
            <div className="w-10 h-10 rounded-lg bg-[#6FFAFF]/10 border border-[#6FFAFF]/20 flex items-center justify-center shrink-0">
              <FileText size={16} className="text-[#6FFAFF]" />
            </div>
            <div className="flex-1 min-w-0">
              <div className="flex items-center gap-2 flex-wrap">
                <span className="text-sm font-semibold text-white truncate">{doc.title}</span>
                <span className="text-[9px] px-2 py-0.5 rounded-full bg-[#6FFAFF]/10 border border-[#6FFAFF]/20 text-[#6FFAFF] uppercase tracking-widest shrink-0">{doc.category}</span>
              </div>
              <p className="text-xs text-gray-500 mt-1">AML/KYC Regulatory Document · FIU-IND / RBI</p>
            </div>
          </motion.div>
        ))}
      </div>
    </div>
  );
}

const FALLBACK_DOCS = [
  { title: 'AML CFT Guidelines 2023', category: 'AML/KYC' },
  { title: 'KYC Master Direction 2016', category: 'KYC' },
  { title: 'PMLA 2002 Reporting Obligations', category: 'Regulatory' },
  { title: 'FIU-IND SAR Filing Guidelines', category: 'SAR' },
  { title: 'FATF Recommendation 16 Wire Transfers', category: 'International' },
];

// ── Compliance Score ──────────────────────────────────────────────────────────
function ComplianceScore() {
  const [data, setData] = useState(null);

  useEffect(() => {
    fetch(`${API}/api/rbi/compliance-score`)
      .then(r => r.json())
      .then(setData)
      .catch(() => {});
  }, []);

  const score = data?.globalScore ?? 82;
  const color = score >= 80 ? '#6FFAFF' : score >= 60 ? '#f59e0b' : '#ef4444';

  return (
    <div className="space-y-6">
      {/* Global Score Ring */}
      <GlassPanel className="flex flex-col items-center py-8">
        <div className="relative w-36 h-36">
          <svg className="w-full h-full -rotate-90" viewBox="0 0 100 100">
            <circle cx="50" cy="50" r="42" fill="none" stroke="rgba(255,255,255,0.05)" strokeWidth="8" />
            <motion.circle
              cx="50" cy="50" r="42" fill="none"
              stroke={color} strokeWidth="8"
              strokeLinecap="round"
              strokeDasharray={`${2 * Math.PI * 42}`}
              initial={{ strokeDashoffset: 2 * Math.PI * 42 }}
              animate={{ strokeDashoffset: 2 * Math.PI * 42 * (1 - score / 100) }}
              transition={{ duration: 1.5, ease: 'easeOut' }}
              style={{ filter: `drop-shadow(0 0 6px ${color})` }}
            />
          </svg>
          <div className="absolute inset-0 flex flex-col items-center justify-center">
            <span className="text-3xl font-[Rajdhani] font-bold" style={{ color }}>{score}%</span>
            <span className="text-[9px] text-gray-500 uppercase tracking-widest">Global</span>
          </div>
        </div>
        <p className="text-sm text-gray-400 mt-4">System-wide AML Compliance Score</p>
      </GlassPanel>

      {/* Bank-wise scores */}
      <div className="space-y-2">
        <h3 className="text-xs uppercase tracking-widest text-gray-500 mb-3">Bank-wise Compliance</h3>
        {(data?.bankScores ?? FALLBACK_BANK_SCORES).slice(0, 8).map((b, i) => {
          const c = b.score >= 80 ? '#6FFAFF' : b.score >= 60 ? '#f59e0b' : '#ef4444';
          return (
            <div key={i} className="flex items-center gap-3">
              <span className="text-xs text-gray-400 w-44 truncate">{b.bank}</span>
              <div className="flex-1 h-1.5 bg-white/5 rounded-full overflow-hidden">
                <motion.div
                  initial={{ width: 0 }}
                  animate={{ width: `${b.score}%` }}
                  transition={{ duration: 1, delay: i * 0.05 }}
                  className="h-full rounded-full"
                  style={{ background: c, boxShadow: `0 0 6px ${c}` }}
                />
              </div>
              <span className="text-xs font-bold w-12 text-right" style={{ color: c }}>{b.score}%</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

const FALLBACK_BANK_SCORES = [
  { bank: 'State Bank of India', score: 91 },
  { bank: 'HDFC Bank', score: 88 },
  { bank: 'ICICI Bank', score: 85 },
  { bank: 'Axis Bank', score: 79 },
  { bank: 'Punjab National Bank', score: 72 },
  { bank: 'Bank of Baroda', score: 68 },
  { bank: 'Yes Bank', score: 61 },
  { bank: 'IndusInd Bank', score: 83 },
];

// ── Threshold Monitor ─────────────────────────────────────────────────────────
function ThresholdMonitor() {
  const [alerts, setAlerts] = useState([]);

  useEffect(() => {
    fetch(`${API}/api/rbi/threshold-alerts`)
      .then(r => r.json())
      .then(d => setAlerts(d.alerts || []))
      .catch(() => setAlerts(FALLBACK_ALERTS));
  }, []);

  const severityColor = { critical: '#ef4444', high: '#f59e0b', medium: '#6FFAFF', low: '#22c55e' };

  return (
    <div className="space-y-3">
      {(alerts.length ? alerts : FALLBACK_ALERTS).map((alert, i) => (
        <motion.div
          key={i}
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: i * 0.08 }}
          className="flex items-start gap-4 p-4 bg-black/30 border rounded-xl transition-all"
          style={{ borderColor: `${severityColor[alert.severity]}30` }}
        >
          <AlertTriangle size={18} style={{ color: severityColor[alert.severity] }} className="shrink-0 mt-0.5" />
          <div className="flex-1">
            <div className="flex items-center gap-2 mb-1">
              <span className="text-xs font-bold uppercase tracking-widest" style={{ color: severityColor[alert.severity] }}>{alert.severity}</span>
              <span className="text-[10px] text-gray-500 uppercase tracking-widest">{alert.type?.replace(/_/g, ' ')}</span>
            </div>
            <p className="text-sm text-gray-300">{alert.description}</p>
            {alert.count && <p className="text-xs text-gray-600 mt-1">Count: {alert.count}</p>}
          </div>
        </motion.div>
      ))}
    </div>
  );
}

const FALLBACK_ALERTS = [
  { type: 'structuring', description: '47 transactions near ₹10L CTR threshold detected', severity: 'high', count: 47 },
  { type: 'large_suspicious', description: '12 mule transactions above ₹10L reporting threshold', severity: 'critical', count: 12 },
  { type: 'high_velocity', description: '23 accounts with >20 transactions in a single day', severity: 'high', count: 23 },
  { type: 'rapid_layering', description: 'Repeated fund layering pattern across 8 chains', severity: 'medium', count: 8 },
];

// ── Ask RBI Brain ─────────────────────────────────────────────────────────────
function AskRBI() {
  const [question, setQuestion] = useState('');
  const [answer, setAnswer] = useState('');
  const [sources, setSources] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const SAMPLE_QUESTIONS = [
    'What is the CTR threshold under PMLA 2002?',
    'When must a bank file a Suspicious Transaction Report?',
    'What are the KYC norms for high-risk accounts?',
    'Explain structuring and how it violates RBI guidelines.',
  ];

  const ask = async () => {
    if (!question.trim()) return;
    setLoading(true);
    setAnswer('');
    setError('');
    try {
      const res = await fetch(`${API}/api/rbi/ask`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question }),
      });
      const data = await res.json();
      if (data.error) setError(data.error);
      else { setAnswer(data.answer); setSources(data.sources || []); }
    } catch {
      setError('Cannot reach backend. Is it running on port 5001?');
    }
    setLoading(false);
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2 mb-2">
        {SAMPLE_QUESTIONS.map((q, i) => (
          <button key={i} onClick={() => setQuestion(q)}
            className="text-[10px] px-3 py-1.5 rounded-full border border-white/10 text-gray-400 hover:border-[#6FFAFF]/30 hover:text-[#6FFAFF] transition-all">
            {q}
          </button>
        ))}
      </div>

      <div className="flex gap-3">
        <input
          value={question}
          onChange={e => setQuestion(e.target.value)}
          onKeyDown={e => e.key === 'Enter' && ask()}
          placeholder="Ask a compliance question..."
          className="flex-1 bg-black/40 border border-white/10 rounded-xl px-4 py-3 text-sm text-white placeholder-gray-600 focus:outline-none focus:border-[#6FFAFF]/40"
        />
        <button
          onClick={ask}
          disabled={loading || !question.trim()}
          className="px-5 py-3 bg-[#6FFAFF]/10 border border-[#6FFAFF]/30 rounded-xl text-[#6FFAFF] text-xs font-bold uppercase tracking-widest hover:bg-[#6FFAFF] hover:text-black transition-all disabled:opacity-30 flex items-center gap-2"
        >
          <Send size={14} />
          {loading ? 'Thinking...' : 'Ask'}
        </button>
      </div>

      <AnimatePresence>
        {error && (
          <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="p-3 rounded-xl border border-red-500/30 bg-red-500/10">
            <p className="text-red-400 text-sm">⚠ {error}</p>
          </motion.div>
        )}
        {answer && (
          <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }}
            className="p-5 bg-black/40 border border-[#6FFAFF]/20 rounded-2xl space-y-3">
            <div className="flex items-center gap-2 mb-2">
              <Shield size={14} className="text-[#6FFAFF]" />
              <span className="text-[10px] uppercase tracking-widest text-[#6FFAFF]/70">RBI Brain Response</span>
            </div>
            <p className="text-sm text-gray-300 leading-relaxed">{answer}</p>
            {sources.length > 0 && (
              <div className="pt-3 border-t border-white/5">
                <p className="text-[10px] text-gray-600 uppercase tracking-widest mb-1">Sources</p>
                <div className="flex flex-wrap gap-2">
                  {sources.map((s, i) => (
                    <span key={i} className="text-[10px] px-2 py-1 rounded-full bg-white/5 border border-white/10 text-gray-400">{s}</span>
                  ))}
                </div>
              </div>
            )}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

// ── Main ──────────────────────────────────────────────────────────────────────
export default function RBIBrain() {
  const [tab, setTab] = useState('policy');

  const TABS = [
    { id: 'policy', label: 'Policy Feed', icon: <FileText size={13} /> },
    { id: 'compliance', label: 'Compliance Score', icon: <BarChart2 size={13} /> },
    { id: 'threshold', label: 'Threshold Monitor', icon: <AlertTriangle size={13} /> },
    { id: 'ask', label: 'Ask RBI Brain', icon: <Shield size={13} /> },
  ];

  return (
    <PageShell
      badge="Central Intelligence"
      title="RBI"
      titleHighlight="BRAIN"
      subtitle="Regulatory intelligence hub — policy feed, compliance scoring, threshold monitoring, and AI-powered compliance Q&A grounded in local legal documents."
    >
      {/* Tab Bar */}
      <div className="flex flex-wrap gap-2 mb-8">
        {TABS.map(t => (
          <TabBtn key={t.id} active={tab === t.id} onClick={() => setTab(t.id)}>
            <span className="flex items-center gap-1.5">{t.icon}{t.label}</span>
          </TabBtn>
        ))}
      </div>

      <AnimatePresence mode="wait">
        <motion.div
          key={tab}
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: -12 }}
          transition={{ duration: 0.25 }}
        >
          {tab === 'policy' && <PolicyFeed />}
          {tab === 'compliance' && <ComplianceScore />}
          {tab === 'threshold' && <ThresholdMonitor />}
          {tab === 'ask' && <AskRBI />}
        </motion.div>
      </AnimatePresence>
    </PageShell>
  );
}
