import React, { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Building2, TrendingUp, AlertTriangle, ChevronDown, BarChart2, Shield } from 'lucide-react';
import PageShell from '../../components/ui/PageShell';
import StatCard from '../../components/ui/StatCard';

const API = 'http://localhost:5001';

const RISK_COLOR = { low: '#22c55e', medium: '#f59e0b', high: '#f97316', critical: '#ef4444' };

function GlassPanel({ children, className = '' }) {
  return <div className={`bg-black/40 border border-white/10 rounded-2xl p-5 ${className}`}>{children}</div>;
}

function SectionLabel({ children }) {
  return <p className="text-[10px] uppercase tracking-[0.3em] text-gray-500 mb-3">{children}</p>;
}

// ── Bank Selector ─────────────────────────────────────────────────────────────
function BankSelector({ banks, selected, onSelect }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="relative">
      <button
        onClick={() => setOpen(o => !o)}
        className="flex items-center gap-3 px-5 py-3 bg-black/40 border border-white/10 rounded-xl text-sm text-white hover:border-[#6FFAFF]/30 transition-all min-w-[260px]"
      >
        <Building2 size={15} className="text-[#6FFAFF]" />
        <span className="flex-1 text-left">{selected === 'all' ? 'All Banks (Regulator View)' : selected}</span>
        <ChevronDown size={14} className={`text-gray-400 transition-transform ${open ? 'rotate-180' : ''}`} />
      </button>
      <AnimatePresence>
        {open && (
          <motion.div
            initial={{ opacity: 0, y: -8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
            className="absolute top-full mt-2 left-0 w-full bg-[#0a0a0a] border border-white/10 rounded-xl overflow-hidden z-50 shadow-2xl"
          >
            {['all', ...banks].map(b => (
              <button
                key={b}
                onClick={() => { onSelect(b); setOpen(false); }}
                className={`w-full text-left px-5 py-2.5 text-sm transition-colors hover:bg-white/5 ${selected === b ? 'text-[#6FFAFF]' : 'text-gray-300'}`}
              >
                {b === 'all' ? 'All Banks (Regulator View)' : b}
              </button>
            ))}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

// ── Trend Sparkline ───────────────────────────────────────────────────────────
function Sparkline({ data }) {
  if (!data || data.length < 2) return null;
  const vals = data.map(d => d.count || 0);
  const max = Math.max(...vals, 1);
  const w = 200, h = 40;
  const pts = vals.map((v, i) => `${(i / (vals.length - 1)) * w},${h - (v / max) * h}`).join(' ');
  return (
    <svg width={w} height={h} className="opacity-70">
      <polyline points={pts} fill="none" stroke="#6FFAFF" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

// ── Main ──────────────────────────────────────────────────────────────────────
export default function Banks() {
  const [banks, setBanks] = useState([]);
  const [selected, setSelected] = useState('all');
  const [summary, setSummary] = useState(null);
  const [exposure, setExposure] = useState(null);
  const [trend, setTrend] = useState([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    fetch(`${API}/api/banks/list`)
      .then(r => r.json())
      .then(d => setBanks(d.banks || FALLBACK_BANKS))
      .catch(() => setBanks(FALLBACK_BANKS));
  }, []);

  useEffect(() => {
    setLoading(true);
    const bankParam = encodeURIComponent(selected);
    Promise.all([
      fetch(`${API}/api/banks/${bankParam}/summary`).then(r => r.json()).catch(() => null),
      fetch(`${API}/api/banks/${bankParam}/exposure`).then(r => r.json()).catch(() => null),
      fetch(`${API}/api/banks/${bankParam}/trend`).then(r => r.json()).catch(() => null),
    ]).then(([s, e, t]) => {
      setSummary(s || FALLBACK_SUMMARY);
      setExposure(e || FALLBACK_EXPOSURE);
      setTrend(t?.trend || []);
      setLoading(false);
    });
  }, [selected]);

  const s = summary || FALLBACK_SUMMARY;
  const e = exposure || FALLBACK_EXPOSURE;
  const compColor = s.complianceScore >= 80 ? '#6FFAFF' : s.complianceScore >= 60 ? '#f59e0b' : '#ef4444';

  return (
    <PageShell
      badge="Bank Intelligence Layer"
      title="BANK"
      titleHighlight="MONITOR"
      subtitle="Bank-level mule exposure, branch risk analysis, counterpart mapping, and compliance scoring."
    >
      {/* Bank Selector */}
      <div className="flex items-center gap-4 mb-8 flex-wrap">
        <BankSelector banks={banks} selected={selected} onSelect={setSelected} />
        {selected !== 'all' && (
          <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }}
            className="flex items-center gap-2 px-4 py-2 rounded-full bg-[#6FFAFF]/10 border border-[#6FFAFF]/20">
            <div className="w-2 h-2 rounded-full bg-[#6FFAFF] animate-pulse" />
            <span className="text-xs text-[#6FFAFF] font-bold uppercase tracking-widest">Bank View Active</span>
          </motion.div>
        )}
      </div>

      <AnimatePresence mode="wait">
        <motion.div key={selected} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.3 }}>
          {/* Stats Row */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
            <StatCard label="Total Accounts" value={s.totalAccounts?.toLocaleString() ?? '—'} delay={0} />
            <StatCard label="Flagged Mule Accounts" value={s.flaggedMuleAccounts?.toLocaleString() ?? '—'} color="#ef4444" delay={0.05} />
            <StatCard label="Suspicious Volume" value={`₹${((s.suspiciousTransactionVolume || 0) / 1e6).toFixed(1)}M`} color="#f59e0b" delay={0.1} />
            <StatCard label="Compliance Score" value={`${s.complianceScore ?? '—'}%`} color={compColor} delay={0.15} />
          </div>

          <div className="grid md:grid-cols-2 gap-6 mb-6">
            {/* Entry vs Exit */}
            <GlassPanel>
              <SectionLabel>Chain Role</SectionLabel>
              <div className="flex gap-6">
                <div className="flex-1 text-center p-4 rounded-xl bg-green-500/5 border border-green-500/20">
                  <div className="text-2xl font-[Rajdhani] font-bold text-green-400">{e.entryPointCount ?? 0}</div>
                  <div className="text-[10px] text-gray-500 uppercase tracking-widest mt-1">Entry Point</div>
                  <div className="text-[10px] text-gray-600 mt-0.5">Funds received</div>
                </div>
                <div className="flex-1 text-center p-4 rounded-xl bg-red-500/5 border border-red-500/20">
                  <div className="text-2xl font-[Rajdhani] font-bold text-red-400">{e.exitPointCount ?? 0}</div>
                  <div className="text-[10px] text-gray-500 uppercase tracking-widest mt-1">Exit Point</div>
                  <div className="text-[10px] text-gray-600 mt-0.5">Funds dispersed</div>
                </div>
              </div>
            </GlassPanel>

            {/* Flagged Activity Trend */}
            <GlassPanel>
              <SectionLabel>Flagged Activity Trend</SectionLabel>
              {trend.length > 0 ? (
                <div className="flex flex-col gap-2">
                  <Sparkline data={trend} />
                  <div className="flex justify-between text-[10px] text-gray-600">
                    <span>{trend[0]?.month}</span>
                    <span>{trend[trend.length - 1]?.month}</span>
                  </div>
                </div>
              ) : (
                <p className="text-xs text-gray-600">No trend data available</p>
              )}
            </GlassPanel>
          </div>

          <div className="grid md:grid-cols-2 gap-6">
            {/* Top Risky Branches */}
            <GlassPanel>
              <SectionLabel>Top Risky Branches</SectionLabel>
              <div className="space-y-2">
                {(e.riskyBranches?.length ? e.riskyBranches : FALLBACK_BRANCHES).map((b, i) => (
                  <div key={i} className="flex items-center justify-between py-2 border-b border-white/5 last:border-0">
                    <span className="text-sm text-gray-300">{b.branch}</span>
                    <span className="text-xs font-bold text-red-400">{b.flaggedAccounts} flagged</span>
                  </div>
                ))}
              </div>
            </GlassPanel>

            {/* Top Counterpart Banks */}
            <GlassPanel>
              <SectionLabel>Top Counterpart Banks</SectionLabel>
              <div className="space-y-2">
                {(e.counterpartBanks?.length ? e.counterpartBanks : FALLBACK_COUNTERPARTS).map((b, i) => (
                  <div key={i} className="flex items-center justify-between py-2 border-b border-white/5 last:border-0">
                    <span className="text-sm text-gray-300">{b.bank}</span>
                    <span className="text-xs text-[#6FFAFF]">{b.txCount} transactions</span>
                  </div>
                ))}
              </div>
            </GlassPanel>
          </div>
        </motion.div>
      </AnimatePresence>
    </PageShell>
  );
}

const FALLBACK_BANKS = ['State Bank of India','HDFC Bank','ICICI Bank','Axis Bank','Punjab National Bank','Bank of Baroda','Canara Bank','Kotak Mahindra Bank','IndusInd Bank','Yes Bank'];
const FALLBACK_SUMMARY = { totalAccounts: 1240, flaggedMuleAccounts: 87, suspiciousTransactionVolume: 42500000, openCases: 34, complianceScore: 79 };
const FALLBACK_EXPOSURE = { entryPointCount: 312, exitPointCount: 198, riskyBranches: [], counterpartBanks: [] };
const FALLBACK_BRANCHES = [{ branch: 'Main Branch', flaggedAccounts: 23 }, { branch: 'City Branch', flaggedAccounts: 18 }, { branch: 'Commercial Branch', flaggedAccounts: 14 }];
const FALLBACK_COUNTERPARTS = [{ bank: 'HDFC Bank', txCount: 142 }, { bank: 'ICICI Bank', txCount: 98 }, { bank: 'Axis Bank', txCount: 76 }];
