import React, { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { FileText, Gavel, AlertTriangle, Send, ChevronDown, Eye } from 'lucide-react';
import PageShell from '../../components/ui/PageShell';
import StatCard from '../../components/ui/StatCard';

const API = 'http://localhost:5001';

const STATUS_COLOR = { open: '#6FFAFF', under_review: '#f59e0b', escalated: '#ef4444', closed: '#22c55e' };
const SEV_COLOR = { critical: '#ef4444', high: '#f97316', medium: '#f59e0b', low: '#22c55e' };

function GlassPanel({ children, className = '' }) {
  return <div className={`bg-black/40 border border-white/10 rounded-2xl p-5 ${className}`}>{children}</div>;
}

function Badge({ label, color }) {
  return (
    <span className="text-[9px] font-bold px-2 py-0.5 rounded-full border uppercase tracking-widest"
      style={{ color, borderColor: `${color}40`, background: `${color}15` }}>
      {label}
    </span>
  );
}

// ── SAR Queue ─────────────────────────────────────────────────────────────────
function SARQueue() {
  const [queue, setQueue] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetch(`${API}/api/enforcement/sar-queue`)
      .then(r => r.json())
      .then(d => { setQueue(d.queue || []); setLoading(false); })
      .catch(() => { setQueue(FALLBACK_SAR); setLoading(false); });
  }, []);

  return (
    <div className="space-y-3">
      {loading ? (
        <div className="flex justify-center py-12">
          <div className="w-8 h-8 rounded-full border-2 border-[#6FFAFF]/30 border-t-[#6FFAFF] animate-spin" />
        </div>
      ) : (
        (queue.length ? queue : FALLBACK_SAR).map((sar, i) => (
          <motion.div
            key={sar.sar_id || i}
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: i * 0.04 }}
            className="flex items-center gap-4 p-4 bg-black/30 border border-white/5 rounded-xl hover:border-white/15 transition-all"
          >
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
        ))
      )}
    </div>
  );
}

// ── Case Tracker ──────────────────────────────────────────────────────────────
function CaseTracker() {
  const [cases, setCases] = useState([]);
  const [statusFilter, setStatusFilter] = useState('');
  const [selected, setSelected] = useState(null);
  const [detail, setDetail] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const url = statusFilter
      ? `${API}/api/enforcement/cases?status=${statusFilter}`
      : `${API}/api/enforcement/cases`;
    fetch(url)
      .then(r => r.json())
      .then(d => { setCases(d.cases || []); setLoading(false); })
      .catch(() => { setCases(FALLBACK_CASES); setLoading(false); });
  }, [statusFilter]);

  const openDetail = (chainId) => {
    setSelected(chainId);
    fetch(`${API}/api/enforcement/cases/${chainId}`)
      .then(r => r.json())
      .then(setDetail)
      .catch(() => {});
  };

  const STATUS_TABS = ['', 'open', 'under_review', 'escalated', 'closed'];

  return (
    <div className="space-y-4">
      {/* Status Filter */}
      <div className="flex flex-wrap gap-2">
        {STATUS_TABS.map(s => (
          <button key={s} onClick={() => setStatusFilter(s)}
            className={`px-4 py-1.5 text-xs rounded-full border uppercase tracking-widest transition-all ${
              statusFilter === s ? 'bg-[#6FFAFF]/10 border-[#6FFAFF]/40 text-[#6FFAFF]' : 'border-white/10 text-gray-500 hover:text-white'
            }`}>
            {s || 'All'}
          </button>
        ))}
      </div>

      <div className="grid md:grid-cols-[1fr_400px] gap-4">
        {/* Case List */}
        <div className="space-y-2 overflow-y-auto" style={{ maxHeight: '65vh' }}>
          {loading ? (
            <div className="flex justify-center py-12">
              <div className="w-8 h-8 rounded-full border-2 border-[#6FFAFF]/30 border-t-[#6FFAFF] animate-spin" />
            </div>
          ) : (
            (cases.length ? cases : FALLBACK_CASES).map((c, i) => {
              const cid = c.chain_id ?? c.chainId ?? i;
              const status = c.case_status || 'open';
              const severity = c.alert_severity || c.chain_risk_score > 0.8 ? 'critical' : 'high';
              return (
                <motion.button
                  key={cid}
                  initial={{ opacity: 0, x: -8 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: i * 0.03 }}
                  onClick={() => openDetail(cid)}
                  className={`w-full text-left p-4 rounded-xl border transition-all ${
                    selected === cid ? 'border-[#6FFAFF]/40 bg-[#6FFAFF]/5' : 'border-white/5 hover:border-white/15 bg-black/20'
                  }`}
                >
                  <div className="flex items-center justify-between mb-1.5">
                    <span className="text-sm font-bold text-white font-[Rajdhani]">Chain #{cid}</span>
                    <div className="flex gap-1.5">
                      <Badge label={status.replace('_',' ')} color={STATUS_COLOR[status] || '#6FFAFF'} />
                      <Badge label={typeof severity === 'string' ? severity : 'high'} color={SEV_COLOR[typeof severity === 'string' ? severity : 'high'] || '#f97316'} />
                    </div>
                  </div>
                  <p className="text-xs text-gray-500 truncate">{c.suspicion_reason || c.typology || 'Suspicious chain detected'}</p>
                  {c.total_amount && (
                    <p className="text-xs text-[#6FFAFF] mt-1">₹{parseFloat(c.total_amount).toLocaleString('en-IN', { maximumFractionDigits: 0 })}</p>
                  )}
                </motion.button>
              );
            })
          )}
        </div>

        {/* Case Detail */}
        <AnimatePresence mode="wait">
          {selected && detail ? (
            <motion.div key={selected} initial={{ opacity: 0, x: 10 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0 }}>
              <CaseDetailPanel detail={detail} />
            </motion.div>
          ) : (
            <div className="flex flex-col items-center justify-center h-48 text-gray-600 bg-black/20 rounded-2xl border border-white/5">
              <Eye size={24} className="mb-2 opacity-30" />
              <p className="text-xs">Select a case to view details</p>
            </div>
          )}
        </AnimatePresence>
      </div>
    </div>
  );
}

// ── Case Detail Panel ─────────────────────────────────────────────────────────
function CaseDetailPanel({ detail }) {
  const [groqOutput, setGroqOutput] = useState('');
  const [groqLoading, setGroqLoading] = useState(false);
  const [groqType, setGroqType] = useState('');

  const chain = detail.chainInfo || {};
  const sar = detail.sarInfo || {};

  const callGroq = async (type) => {
    setGroqLoading(true);
    setGroqType(type);
    setGroqOutput('');
    const endpoint = type === 'summary' ? 'generate-summary' : 'generate-escalation';
    try {
      const res = await fetch(`${API}/api/enforcement/${endpoint}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ caseData: chain }),
      });
      const data = await res.json();
      setGroqOutput(data.summary || data.escalation || data.error || 'No output');
    } catch {
      setGroqOutput('Cannot reach backend.');
    }
    setGroqLoading(false);
  };

  return (
    <div className="bg-black/40 border border-white/10 rounded-2xl p-5 space-y-4 overflow-y-auto" style={{ maxHeight: '65vh' }}>
      <h3 className="text-base font-[Rajdhani] font-bold text-white">Chain #{detail.chainId}</h3>

      {/* Chain Info */}
      <div className="grid grid-cols-2 gap-2">
        {[
          ['Typology', chain.typology || '—'],
          ['Risk Score', parseFloat(chain.chain_risk_score || 0).toFixed(3)],
          ['Total Amount', chain.total_amount ? `₹${parseFloat(chain.total_amount).toLocaleString('en-IN', { maximumFractionDigits: 0 })}` : '—'],
          ['Case Status', (chain.case_status || '—').replace('_',' ')],
          ['Chain Length', chain.chain_length || '—'],
          ['Linked Banks', chain.linked_banks ? String(chain.linked_banks).split('|').length + ' banks' : '—'],
        ].map(([k, v]) => (
          <div key={k} className="bg-black/30 rounded-lg p-2.5 border border-white/5">
            <div className="text-[9px] uppercase tracking-widest text-gray-500">{k}</div>
            <div className="text-xs font-bold text-[#6FFAFF] mt-0.5 truncate">{v}</div>
          </div>
        ))}
      </div>

      {/* SAR Info */}
      {sar.sar_id && (
        <div className="p-3 bg-[#6FFAFF]/5 border border-[#6FFAFF]/20 rounded-xl">
          <p className="text-[10px] uppercase tracking-widest text-[#6FFAFF] mb-1">SAR on File</p>
          <p className="text-xs text-gray-300">{sar.sar_id} · {sar.status}</p>
          <p className="text-xs text-gray-500 mt-0.5">{sar.report_reason}</p>
        </div>
      )}

      {/* Groq Actions */}
      <div>
        <p className="text-[10px] uppercase tracking-widest text-gray-500 mb-2">AI Enforcement Assistant</p>
        <div className="flex gap-2 flex-wrap">
          <button onClick={() => callGroq('summary')} disabled={groqLoading}
            className="px-3 py-1.5 text-[10px] rounded-lg border border-[#6FFAFF]/30 text-[#6FFAFF] hover:bg-[#6FFAFF]/10 transition-all disabled:opacity-40 uppercase tracking-widest">
            {groqLoading && groqType === 'summary' ? 'Generating...' : 'Investigator Summary'}
          </button>
          <button onClick={() => callGroq('escalation')} disabled={groqLoading}
            className="px-3 py-1.5 text-[10px] rounded-lg border border-red-500/30 text-red-400 hover:bg-red-500/10 transition-all disabled:opacity-40 uppercase tracking-widest">
            {groqLoading && groqType === 'escalation' ? 'Generating...' : 'Escalation Note'}
          </button>
        </div>
        <AnimatePresence>
          {groqOutput && (
            <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }}
              className="mt-3 p-3 bg-black/40 border border-white/10 rounded-xl">
              <p className="text-[10px] uppercase tracking-widest text-gray-500 mb-2">{groqType === 'summary' ? 'Investigator Summary' : 'Escalation Note'}</p>
              <p className="text-xs text-gray-300 leading-relaxed">{groqOutput}</p>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </div>
  );
}

// ── Main ──────────────────────────────────────────────────────────────────────
export default function Enforcement() {
  const [tab, setTab] = useState('cases');

  return (
    <PageShell
      badge="Enforcement Intelligence"
      title="ENFORCEMENT"
      titleHighlight="CENTER"
      subtitle="Case tracking, SAR queue management, evidence bundles, and AI-powered investigator tools."
    >
      <div className="flex gap-2 mb-8 flex-wrap">
        {[['cases', 'Case Tracker', <Gavel size={13} />], ['sar', 'SAR Queue', <FileText size={13} />]].map(([id, label, icon]) => (
          <button key={id} onClick={() => setTab(id)}
            className={`flex items-center gap-1.5 px-5 py-2 text-xs font-[Inter] uppercase tracking-widest rounded-full border transition-all ${
              tab === id ? 'bg-[#6FFAFF]/10 border-[#6FFAFF]/40 text-[#6FFAFF]' : 'border-white/10 text-gray-500 hover:text-white'
            }`}>
            {icon}{label}
          </button>
        ))}
      </div>

      <AnimatePresence mode="wait">
        <motion.div key={tab} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}>
          {tab === 'cases' && <CaseTracker />}
          {tab === 'sar' && <SARQueue />}
        </motion.div>
      </AnimatePresence>
    </PageShell>
  );
}

const FALLBACK_SAR = [
  { sar_id: 'SAR-2024-0001', chain_id: 1, report_reason: 'Rapid fund movement with no business justification', severity: 'critical', status: 'submitted', generated_date: '2024-06-15' },
  { sar_id: 'SAR-2024-0002', chain_id: 2, report_reason: 'Structuring pattern to avoid CTR', severity: 'high', status: 'draft', generated_date: '2024-06-18' },
  { sar_id: 'SAR-2024-0003', chain_id: 3, report_reason: 'Circular fund flow detected', severity: 'high', status: 'acknowledged', generated_date: '2024-06-20' },
  { sar_id: 'SAR-2024-0004', chain_id: 4, report_reason: 'Multiple counterparties in short time window', severity: 'medium', status: 'closed', generated_date: '2024-06-22' },
];

const FALLBACK_CASES = [
  { chain_id: 1, case_status: 'open', alert_severity: 'critical', suspicion_reason: 'Rapid fund movement', total_amount: 2450000, typology: 'layering' },
  { chain_id: 2, case_status: 'under_review', alert_severity: 'high', suspicion_reason: 'Structuring pattern', total_amount: 1820000, typology: 'fan-out' },
  { chain_id: 3, case_status: 'escalated', alert_severity: 'critical', suspicion_reason: 'Circular flow detected', total_amount: 3100000, typology: 'circular-flow' },
  { chain_id: 4, case_status: 'closed', alert_severity: 'medium', suspicion_reason: 'Unusual velocity', total_amount: 980000, typology: 'rapid-pass-through' },
];
