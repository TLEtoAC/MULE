import React, { useState, useEffect, useRef } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { GitBranch, Search, ChevronRight, AlertTriangle, Layers } from 'lucide-react';
import PageShell from '../../components/ui/PageShell';
import StatCard from '../../components/ui/StatCard';

const API = 'http://localhost:5001';

const TYPOLOGY_COLOR = {
  'fan-in': '#6FFAFF',
  'fan-out': '#f59e0b',
  'layering': '#ef4444',
  'rapid-pass-through': '#a855f7',
  'circular-flow': '#22c55e',
};

const TYPOLOGY_DESC = {
  'fan-in': 'Multiple sources funnel into one account',
  'fan-out': 'One account disperses to many recipients',
  'layering': 'Funds passed through multiple hops to obscure origin',
  'rapid-pass-through': 'Funds moved quickly with minimal hold time',
  'circular-flow': 'Funds cycle back to origin to obscure trail',
};

function GlassPanel({ children, className = '' }) {
  return <div className={`bg-black/40 border border-white/10 rounded-2xl p-5 ${className}`}>{children}</div>;
}

function RiskBadge({ score }) {
  const color = score >= 0.8 ? '#ef4444' : score >= 0.6 ? '#f59e0b' : '#6FFAFF';
  const label = score >= 0.8 ? 'CRITICAL' : score >= 0.6 ? 'HIGH' : 'MEDIUM';
  return (
    <span className="text-[9px] font-bold px-2 py-0.5 rounded-full border uppercase tracking-widest"
      style={{ color, borderColor: `${color}40`, background: `${color}15` }}>
      {label}
    </span>
  );
}

// ── Chain List ────────────────────────────────────────────────────────────────
function ChainList({ chains, onSelect, selected }) {
  const [search, setSearch] = useState('');
  const filtered = chains.filter(c =>
    String(c.chain_id || c.chainId || '').includes(search) ||
    (c.typology || '').toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="flex flex-col h-full">
      <div className="relative mb-3">
        <Search size={13} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-500" />
        <input
          value={search}
          onChange={e => setSearch(e.target.value)}
          placeholder="Search chain ID or typology..."
          className="w-full bg-black/40 border border-white/10 rounded-xl pl-9 pr-4 py-2 text-xs text-white placeholder-gray-600 focus:outline-none focus:border-[#6FFAFF]/40"
        />
      </div>
      <div className="flex-1 overflow-y-auto space-y-1.5 pr-1" style={{ maxHeight: '60vh' }}>
        {filtered.slice(0, 80).map((c, i) => {
          const cid = c.chain_id ?? c.chainId ?? i;
          const typology = c.typology || c.dominantFlow || 'layering';
          const score = parseFloat(c.chain_risk_score ?? c.muleScore ?? 0.7);
          const isSelected = selected === cid;
          return (
            <motion.button
              key={cid}
              initial={{ opacity: 0, x: -8 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: i * 0.02 }}
              onClick={() => onSelect(cid)}
              className={`w-full text-left p-3 rounded-xl border transition-all ${
                isSelected
                  ? 'border-[#6FFAFF]/40 bg-[#6FFAFF]/5'
                  : 'border-white/5 hover:border-white/15 bg-black/20'
              }`}
            >
              <div className="flex items-center justify-between mb-1">
                <span className="text-xs font-bold text-white font-[Rajdhani]">Chain #{cid}</span>
                <RiskBadge score={score} />
              </div>
              <div className="flex items-center gap-2">
                <span className="text-[10px] px-2 py-0.5 rounded-full border"
                  style={{ color: TYPOLOGY_COLOR[typology] || '#6FFAFF', borderColor: `${TYPOLOGY_COLOR[typology] || '#6FFAFF'}30`, background: `${TYPOLOGY_COLOR[typology] || '#6FFAFF'}10` }}>
                  {typology}
                </span>
                {c.chain_length && <span className="text-[10px] text-gray-500">{c.chain_length} hops</span>}
              </div>
            </motion.button>
          );
        })}
      </div>
    </div>
  );
}

// ── Chain Detail ──────────────────────────────────────────────────────────────
function ChainDetail({ chainId }) {
  const [detail, setDetail] = useState(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!chainId) return;
    setLoading(true);
    fetch(`${API}/api/network/chains/${chainId}`)
      .then(r => r.json())
      .then(d => { setDetail(d); setLoading(false); })
      .catch(() => setLoading(false));
  }, [chainId]);

  if (!chainId) return (
    <div className="flex flex-col items-center justify-center h-64 text-gray-600">
      <GitBranch size={32} className="mb-3 opacity-30" />
      <p className="text-sm">Select a chain to drill down</p>
    </div>
  );

  if (loading) return (
    <div className="flex items-center justify-center h-64">
      <div className="w-8 h-8 rounded-full border-2 border-[#6FFAFF]/30 border-t-[#6FFAFF] animate-spin" />
    </div>
  );

  if (!detail) return <p className="text-sm text-gray-500">No data found for chain #{chainId}</p>;

  const meta = detail.chainMeta || {};
  const mule = detail.muleInfo || {};
  const summary = detail.summary || {};
  const paths = detail.paths || [];
  const txs = detail.transactions || [];

  const typology = meta.typology || summary.dominantFlow || 'layering';
  const typColor = TYPOLOGY_COLOR[typology] || '#6FFAFF';

  return (
    <div className="space-y-4">
      {/* Header */}
      <div className="flex items-start justify-between flex-wrap gap-3">
        <div>
          <h3 className="text-xl font-[Rajdhani] font-bold text-white">Chain #{chainId}</h3>
          <div className="flex items-center gap-2 mt-1">
            <span className="text-xs px-2 py-0.5 rounded-full border font-bold"
              style={{ color: typColor, borderColor: `${typColor}40`, background: `${typColor}15` }}>
              {typology}
            </span>
            <span className="text-xs text-gray-500">{TYPOLOGY_DESC[typology] || ''}</span>
          </div>
        </div>
        {meta.chain_risk_score && <RiskBadge score={parseFloat(meta.chain_risk_score)} />}
      </div>

      {/* Stats */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        {[
          { label: 'Chain Length', value: meta.chain_length ?? summary.totalNodes ?? '—' },
          { label: 'Total Amount', value: `₹${((parseFloat(meta.total_amount || summary.totalFlowAmount || 0)) / 1e5).toFixed(1)}L` },
          { label: 'Risk Score', value: parseFloat(meta.chain_risk_score ?? mule.muleScore ?? 0).toFixed(3) },
          { label: 'Case Status', value: (meta.case_status || 'open').toUpperCase() },
        ].map(s => (
          <div key={s.label} className="bg-black/30 rounded-xl p-3 border border-white/5">
            <div className="text-[9px] uppercase tracking-widest text-gray-500 mb-1">{s.label}</div>
            <div className="text-sm font-bold font-[Rajdhani] text-[#6FFAFF]">{s.value}</div>
          </div>
        ))}
      </div>

      {/* Linked Banks */}
      {meta.linked_banks && (
        <div className="p-3 bg-black/30 rounded-xl border border-white/5">
          <p className="text-[10px] uppercase tracking-widest text-gray-500 mb-2">Linked Banks</p>
          <div className="flex flex-wrap gap-2">
            {String(meta.linked_banks).split('|').map((b, i) => (
              <span key={i} className="text-xs px-2 py-1 rounded-full bg-white/5 border border-white/10 text-gray-300">{b}</span>
            ))}
          </div>
        </div>
      )}

      {/* Entry / Exit */}
      {(meta.entry_account || meta.exit_account) && (
        <div className="grid grid-cols-2 gap-3">
          <div className="p-3 bg-green-500/5 border border-green-500/20 rounded-xl">
            <p className="text-[9px] uppercase tracking-widest text-green-400 mb-1">Entry Account</p>
            <p className="text-sm font-bold text-white">{meta.entry_account}</p>
          </div>
          <div className="p-3 bg-red-500/5 border border-red-500/20 rounded-xl">
            <p className="text-[9px] uppercase tracking-widest text-red-400 mb-1">Exit Account</p>
            <p className="text-sm font-bold text-white">{meta.exit_account}</p>
          </div>
        </div>
      )}

      {/* Hop Path */}
      {paths.length > 0 && (
        <div>
          <p className="text-[10px] uppercase tracking-widest text-gray-500 mb-2">Transaction Path</p>
          <div className="flex flex-wrap items-center gap-1">
            {paths.slice(0, 10).map((p, i) => (
              <React.Fragment key={i}>
                <span className={`text-xs px-2 py-1 rounded-lg border ${p.src_is_seed_mule || p.srcIsSeedMule ? 'border-red-500/40 bg-red-500/10 text-red-300' : 'border-white/10 bg-white/5 text-gray-300'}`}>
                  {p.src || p.source}
                </span>
                <ChevronRight size={12} className="text-gray-600" />
                {i === paths.length - 1 && (
                  <span className={`text-xs px-2 py-1 rounded-lg border ${p.dst_is_seed_mule || p.dstIsSeedMule ? 'border-red-500/40 bg-red-500/10 text-red-300' : 'border-white/10 bg-white/5 text-gray-300'}`}>
                    {p.dst || p.target}
                  </span>
                )}
              </React.Fragment>
            ))}
          </div>
        </div>
      )}

      {/* Suspicion Reason */}
      {txs.length > 0 && txs[0].suspicion_reason && (
        <div className="p-3 bg-yellow-500/5 border border-yellow-500/20 rounded-xl flex gap-3">
          <AlertTriangle size={15} className="text-yellow-400 shrink-0 mt-0.5" />
          <div>
            <p className="text-[10px] uppercase tracking-widest text-yellow-400 mb-1">Suspicion Reason</p>
            <p className="text-sm text-gray-300">{txs[0].suspicion_reason}</p>
            {txs[0].rbi_rule_triggered && (
              <p className="text-xs text-gray-500 mt-1">Rule: {txs[0].rbi_rule_triggered}</p>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

// ── Typology Overview ─────────────────────────────────────────────────────────
function TypologyOverview({ typologies }) {
  return (
    <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
      {(typologies.length ? typologies : FALLBACK_TYPOLOGIES).map((t, i) => {
        const color = TYPOLOGY_COLOR[t.name] || '#6FFAFF';
        return (
          <motion.div
            key={t.name}
            initial={{ opacity: 0, scale: 0.95 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ delay: i * 0.08 }}
            className="p-4 bg-black/40 border rounded-2xl hover:scale-[1.02] transition-transform"
            style={{ borderColor: `${color}30` }}
          >
            <div className="text-2xl font-[Rajdhani] font-bold mb-1" style={{ color }}>{t.count}</div>
            <div className="text-xs font-bold uppercase tracking-widest mb-1" style={{ color }}>{t.name}</div>
            <div className="text-[10px] text-gray-500">{TYPOLOGY_DESC[t.name] || ''}</div>
          </motion.div>
        );
      })}
    </div>
  );
}

const FALLBACK_TYPOLOGIES = [
  { name: 'layering', count: 42 },
  { name: 'fan-out', count: 31 },
  { name: 'fan-in', count: 28 },
  { name: 'rapid-pass-through', count: 19 },
  { name: 'circular-flow', count: 12 },
];

// ── Main ──────────────────────────────────────────────────────────────────────
export default function Network() {
  const [chains, setChains] = useState([]);
  const [typologies, setTypologies] = useState([]);
  const [selectedChain, setSelectedChain] = useState(null);
  const [tab, setTab] = useState('chains');

  useEffect(() => {
    fetch(`${API}/api/network/chains`).then(r => r.json()).then(d => setChains(d.chains || [])).catch(() => {});
    fetch(`${API}/api/network/typologies`).then(r => r.json()).then(d => setTypologies(d.typologies || [])).catch(() => {});
  }, []);

  return (
    <PageShell
      badge="Mule Network Graph"
      title="NETWORK"
      titleHighlight="ANALYSIS"
      subtitle="Chain drill-down, typology classification, and suspicious flow investigation."
    >
      {/* Tab Bar */}
      <div className="flex gap-2 mb-6">
        {[['chains', 'Chain Explorer'], ['typologies', 'Typology Overview']].map(([id, label]) => (
          <button key={id} onClick={() => setTab(id)}
            className={`px-5 py-2 text-xs font-[Inter] uppercase tracking-widest rounded-full border transition-all ${
              tab === id ? 'bg-[#6FFAFF]/10 border-[#6FFAFF]/40 text-[#6FFAFF]' : 'border-white/10 text-gray-500 hover:text-white'
            }`}>
            {label}
          </button>
        ))}
      </div>

      <AnimatePresence mode="wait">
        <motion.div key={tab} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
          {tab === 'chains' && (
            <div className="grid md:grid-cols-[320px_1fr] gap-6">
              <div className="bg-black/40 border border-white/10 rounded-2xl p-4">
                <p className="text-[10px] uppercase tracking-widest text-gray-500 mb-3">
                  {chains.length} chains loaded
                </p>
                <ChainList chains={chains} onSelect={setSelectedChain} selected={selectedChain} />
              </div>
              <div className="bg-black/40 border border-white/10 rounded-2xl p-5">
                <ChainDetail chainId={selectedChain} />
              </div>
            </div>
          )}
          {tab === 'typologies' && <TypologyOverview typologies={typologies} />}
        </motion.div>
      </AnimatePresence>
    </PageShell>
  );
}
