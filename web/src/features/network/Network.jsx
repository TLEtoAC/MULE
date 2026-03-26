import React, { useState, useEffect, useRef, useCallback } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { GitBranch, Search, ChevronRight, AlertTriangle, Layers,
         Share2, Activity, Zap, Map, User } from 'lucide-react';
import PageShell from '../../components/ui/PageShell';
import ForceGraph2D from 'react-force-graph-2d';
import { Tooltip, ResponsiveContainer, XAxis, YAxis, CartesianGrid,
         ScatterChart, Scatter, Cell } from 'recharts';

const API = 'http://localhost:5001';

const RISK_COLOR = {
  'high': '#ef4444', 'high risk': '#ef4444', 'critical': '#dc2626',
  'medium': '#f59e0b', 'medium risk': '#f59e0b',
  'low': '#6FFAFF', 'safe': '#22c55e',
};
const riskColor = (r) => RISK_COLOR[(r || '').toLowerCase()] || '#6FFAFF';

const TYPOLOGY_COLOR = {
  'fan-in': '#6FFAFF', 'fan-out': '#f59e0b', 'layering': '#ef4444',
  'rapid-pass-through': '#a855f7', 'circular-flow': '#22c55e',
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
      style={{ color, borderColor: `${color}40`, background: `${color}15` }}>{label}</span>
  );
}

// ── Force Graph Tab ───────────────────────────────────────────────────────────
function ForceGraphTab() {
  const [graphData, setGraphData] = useState({ nodes: [], links: [] });
  const [stats, setStats] = useState(null);
  const [selectedNode, setSelectedNode] = useState(null);
  const [deepdive, setDeepdive] = useState(null);
  const [bankFilter, setBankFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const fgRef = useRef();

  useEffect(() => {
    setLoading(true);
    const url = bankFilter
      ? `${API}/api/network/graph-data?limit=250&bank=${bankFilter}`
      : `${API}/api/network/graph-data?limit=250`;
    Promise.all([
      fetch(url).then(r => r.json()),
      fetch(`${API}/api/network/stats`).then(r => r.json()),
    ]).then(([gd, st]) => {
      setGraphData({ nodes: gd.nodes || [], links: gd.edges || [] });
      setStats(st);
      setLoading(false);
    }).catch(() => setLoading(false));
  }, [bankFilter]);

  const handleNodeClick = useCallback((node) => {
    setSelectedNode(node);
    fetch(`${API}/api/network/account-deepdive/${node.id}`)
      .then(r => r.json()).then(setDeepdive).catch(() => {});
  }, []);

  const BANKS = ['', 'SBI', 'HDFC', 'AXIS', 'PNB', 'BOM'];

  return (
    <div className="space-y-4">
      {/* Stats row */}
      {stats && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          {[
            { label: 'Total Accounts', value: stats.totalAccounts?.toLocaleString() },
            { label: 'High Risk', value: stats.highRisk?.toLocaleString(), danger: true },
            { label: 'Total Volume', value: `₹${((stats.totalVolume || 0) / 1e7).toFixed(1)}Cr` },
            { label: 'Banks Loaded', value: stats.banks?.length || 0 },
          ].map(s => (
            <div key={s.label} className="bg-black/30 border border-white/5 rounded-xl p-3">
              <div className="text-[9px] uppercase tracking-widest text-gray-500 mb-1">{s.label}</div>
              <div className="text-lg font-bold font-[Rajdhani]" style={{ color: s.danger ? '#ef4444' : '#6FFAFF' }}>{s.value}</div>
            </div>
          ))}
        </div>
      )}

      {/* Bank filter */}
      <div className="flex gap-2 flex-wrap">
        {BANKS.map(b => (
          <button key={b} onClick={() => setBankFilter(b)}
            className={`px-4 py-1.5 text-xs rounded-full border uppercase tracking-widest transition-all ${
              bankFilter === b ? 'bg-[#6FFAFF]/10 border-[#6FFAFF]/40 text-[#6FFAFF]' : 'border-white/10 text-gray-500 hover:text-white'
            }`}>{b || 'All Banks'}</button>
        ))}
      </div>

      <div className="grid md:grid-cols-[1fr_320px] gap-4">
        {/* Graph */}
        <div className="bg-black/60 border border-white/10 rounded-2xl overflow-hidden" style={{ height: 520 }}>
          {loading ? (
            <div className="flex items-center justify-center h-full">
              <div className="w-10 h-10 rounded-full border-2 border-[#6FFAFF]/30 border-t-[#6FFAFF] animate-spin" />
            </div>
          ) : (
            <ForceGraph2D
              ref={fgRef}
              graphData={graphData}
              width={undefined}
              height={520}
              backgroundColor="transparent"
              nodeLabel={n => `${n.name} (${n.bank}) — ${n.risk}`}
              nodeColor={n => riskColor(n.risk)}
              nodeRelSize={4}
              linkColor={() => 'rgba(111,250,255,0.15)'}
              linkWidth={1}
              onNodeClick={handleNodeClick}
              nodeCanvasObject={(node, ctx, globalScale) => {
                const r = node.isFlagged ? 6 : 4;
                ctx.beginPath();
                ctx.arc(node.x, node.y, r, 0, 2 * Math.PI);
                ctx.fillStyle = riskColor(node.risk);
                ctx.fill();
                if (node.isFlagged) {
                  ctx.strokeStyle = '#ef4444';
                  ctx.lineWidth = 1.5;
                  ctx.stroke();
                }
              }}
            />
          )}
        </div>

        {/* Deep-dive panel */}
        <AnimatePresence mode="wait">
          {selectedNode && deepdive ? (
            <motion.div key={selectedNode.id} initial={{ opacity: 0, x: 10 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0 }}>
              <AccountDeepDive data={deepdive} />
            </motion.div>
          ) : (
            <div className="flex flex-col items-center justify-center h-48 bg-black/20 border border-white/5 rounded-2xl text-gray-600">
              <User size={24} className="mb-2 opacity-30" />
              <p className="text-xs">Click a node to inspect</p>
            </div>
          )}
        </AnimatePresence>
      </div>

      {/* Legend */}
      <div className="flex gap-4 flex-wrap text-[10px] text-gray-500">
        {[['High Risk', '#ef4444'], ['Medium Risk', '#f59e0b'], ['Low Risk', '#6FFAFF'], ['Safe', '#22c55e']].map(([l, c]) => (
          <div key={l} className="flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-full" style={{ background: c }} />
            {l}
          </div>
        ))}
      </div>
    </div>
  );
}

// ── Account Deep Dive ─────────────────────────────────────────────────────────
function AccountDeepDive({ data }) {
  const riskCol = riskColor(data.riskCategory);
  return (
    <div className="bg-black/40 border border-white/10 rounded-2xl p-4 space-y-3 overflow-y-auto" style={{ maxHeight: 520 }}>
      <div className="flex items-start justify-between">
        <div>
          <div className="text-sm font-bold font-[Rajdhani] text-white">{data.name}</div>
          <div className="text-[10px] text-gray-500">{data.accountId} · {data.bank}</div>
        </div>
        <span className="text-[9px] font-bold px-2 py-0.5 rounded-full border uppercase tracking-widest"
          style={{ color: riskCol, borderColor: `${riskCol}40`, background: `${riskCol}15` }}>
          {data.riskCategory}
        </span>
      </div>
      <div className="grid grid-cols-2 gap-2">
        {[
          ['City', data.city], ['Type', data.accountType],
          ['Status', data.accountStatus], ['KYC', data.kycLevel],
          ['Transactions', data.totalTransactions],
          ['Net Flow', `₹${(data.netFlow || 0).toLocaleString('en-IN', { maximumFractionDigits: 0 })}`],
        ].map(([k, v]) => (
          <div key={k} className="bg-black/30 rounded-lg p-2 border border-white/5">
            <div className="text-[9px] uppercase tracking-widest text-gray-500">{k}</div>
            <div className="text-xs font-bold text-[#6FFAFF] mt-0.5 truncate">{v}</div>
          </div>
        ))}
      </div>
      {data.recentTransactions?.length > 0 && (
        <div>
          <div className="text-[9px] uppercase tracking-widest text-gray-500 mb-2">Recent Transactions</div>
          <div className="space-y-1.5">
            {data.recentTransactions.slice(0, 5).map((tx, i) => (
              <div key={i} className="flex items-center justify-between text-xs p-2 bg-black/20 rounded-lg border border-white/5">
                <span className="text-gray-400">{String(tx.transaction_timestamp || '').slice(0, 10)}</span>
                <span className={tx.TxnType === 'Credit' ? 'text-green-400' : 'text-red-400'}>
                  {tx.TxnType === 'Credit' ? '+' : '-'}₹{Number(tx.Amount || 0).toLocaleString('en-IN', { maximumFractionDigits: 0 })}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

// ── Cross-Bank Flow (Sankey-style) ────────────────────────────────────────────
function CrossBankFlow() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetch(`${API}/api/network/cross-bank-flow`)
      .then(r => r.json()).then(d => { setData(d); setLoading(false); })
      .catch(() => setLoading(false));
  }, []);

  if (loading) return <div className="flex justify-center py-20"><div className="w-8 h-8 rounded-full border-2 border-[#6FFAFF]/30 border-t-[#6FFAFF] animate-spin" /></div>;
  if (!data?.links?.length) return <div className="text-center text-gray-500 py-20 text-sm">No cross-bank flow data available</div>;

  const maxVol = Math.max(...data.links.map(l => l.value));

  return (
    <div className="space-y-4">
      <p className="text-xs text-gray-500">Showing top inter-bank transaction flows by volume</p>
      <div className="space-y-2">
        {data.links.map((link, i) => {
          const pct = (link.value / maxVol) * 100;
          const isHighRisk = link.count > 50;
          return (
            <motion.div key={i} initial={{ opacity: 0, x: -10 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: i * 0.03 }}
              className="p-3 bg-black/30 border border-white/5 rounded-xl">
              <div className="flex items-center justify-between mb-2">
                <div className="flex items-center gap-2 text-xs">
                  <span className="px-2 py-0.5 rounded bg-[#6FFAFF]/10 border border-[#6FFAFF]/20 text-[#6FFAFF] font-bold">{link.sourceBank}</span>
                  <ChevronRight size={12} className="text-gray-600" />
                  <span className="px-2 py-0.5 rounded bg-white/5 border border-white/10 text-gray-300 font-bold">{link.targetBank}</span>
                </div>
                <div className="text-right">
                  <div className="text-xs font-bold text-white">₹{(link.value / 1e7).toFixed(2)}Cr</div>
                  <div className="text-[10px] text-gray-500">{link.count} txns</div>
                </div>
              </div>
              <div className="h-1.5 bg-white/5 rounded-full overflow-hidden">
                <motion.div initial={{ width: 0 }} animate={{ width: `${pct}%` }} transition={{ duration: 0.8, delay: i * 0.03 }}
                  className="h-full rounded-full" style={{ background: isHighRisk ? '#ef4444' : '#6FFAFF' }} />
              </div>
            </motion.div>
          );
        })}
      </div>
    </div>
  );
}

// ── Velocity Heatmap ──────────────────────────────────────────────────────────
const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

function VelocityHeatmap() {
  const [data, setData] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetch(`${API}/api/network/velocity-heatmap`)
      .then(r => r.json()).then(d => { setData(d.data || []); setLoading(false); })
      .catch(() => setLoading(false));
  }, []);

  if (loading) return <div className="flex justify-center py-20"><div className="w-8 h-8 rounded-full border-2 border-[#6FFAFF]/30 border-t-[#6FFAFF] animate-spin" /></div>;

  const maxCount = Math.max(...data.map(d => d.count), 1);
  const grid = {};
  data.forEach(d => { grid[`${d.dow}_${d.hour}`] = d; });

  return (
    <div className="space-y-4">
      <p className="text-xs text-gray-500">Transaction frequency by day of week and hour — darker = more activity</p>
      <div className="overflow-x-auto">
        <div className="min-w-[640px]">
          {/* Hour labels */}
          <div className="flex mb-1 ml-10">
            {Array.from({ length: 24 }, (_, h) => (
              <div key={h} className="flex-1 text-center text-[8px] text-gray-600">{h % 6 === 0 ? `${h}h` : ''}</div>
            ))}
          </div>
          {/* Grid */}
          {DAYS.map((day, dow) => (
            <div key={dow} className="flex items-center mb-1">
              <div className="w-10 text-[10px] text-gray-500 text-right pr-2 shrink-0">{day}</div>
              {Array.from({ length: 24 }, (_, h) => {
                const cell = grid[`${dow}_${h}`];
                const intensity = cell ? cell.count / maxCount : 0;
                const alpha = 0.05 + intensity * 0.95;
                return (
                  <div key={h} className="flex-1 h-6 rounded-sm mx-px cursor-pointer group relative"
                    style={{ background: `rgba(111,250,255,${alpha})` }}
                    title={cell ? `${day} ${h}:00 — ${cell.count} txns` : ''}>
                    {cell && (
                      <div className="absolute bottom-full left-1/2 -translate-x-1/2 mb-1 bg-black/90 border border-white/10 rounded px-2 py-1 text-[9px] text-white whitespace-nowrap opacity-0 group-hover:opacity-100 pointer-events-none z-10">
                        {day} {h}:00 · {cell.count} txns · ₹{(cell.volume / 1e5).toFixed(1)}L
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          ))}
          {/* Gradient legend */}
          <div className="flex items-center gap-2 mt-3 ml-10">
            <span className="text-[9px] text-gray-600">Low</span>
            <div className="flex-1 h-2 rounded-full" style={{ background: 'linear-gradient(90deg, rgba(111,250,255,0.05), rgba(111,250,255,1))' }} />
            <span className="text-[9px] text-gray-600">High</span>
          </div>
        </div>
      </div>
    </div>
  );
}

// ── Path Finder ───────────────────────────────────────────────────────────────
function PathFinder() {
  const [src, setSrc] = useState('');
  const [dst, setDst] = useState('');
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const find = async () => {
    if (!src || !dst) return;
    setLoading(true); setError(''); setResult(null);
    try {
      const res = await fetch(`${API}/api/network/path-finder`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ source: src, target: dst }),
      });
      const data = await res.json();
      if (data.error) setError(data.error);
      else setResult(data);
    } catch { setError('Cannot reach backend'); }
    setLoading(false);
  };

  return (
    <div className="space-y-5 max-w-2xl">
      <p className="text-xs text-gray-500">Find all transaction paths between two account IDs (max 5 hops)</p>
      <div className="grid grid-cols-2 gap-3">
        <div>
          <label className="text-[10px] uppercase tracking-widest text-gray-500 block mb-1.5">Source Account ID</label>
          <input value={src} onChange={e => setSrc(e.target.value)} placeholder="e.g. SBI1000"
            className="w-full bg-black/40 border border-white/10 rounded-xl px-4 py-2.5 text-sm text-white placeholder-gray-600 focus:outline-none focus:border-[#6FFAFF]/40" />
        </div>
        <div>
          <label className="text-[10px] uppercase tracking-widest text-gray-500 block mb-1.5">Target Account ID</label>
          <input value={dst} onChange={e => setDst(e.target.value)} placeholder="e.g. HDFC1234"
            className="w-full bg-black/40 border border-white/10 rounded-xl px-4 py-2.5 text-sm text-white placeholder-gray-600 focus:outline-none focus:border-[#6FFAFF]/40" />
        </div>
      </div>
      <button onClick={find} disabled={loading || !src || !dst}
        className="px-6 py-2.5 text-xs font-bold uppercase tracking-widest rounded-full border border-[#6FFAFF]/40 text-[#6FFAFF] hover:bg-[#6FFAFF]/10 transition-all disabled:opacity-40">
        {loading ? 'Searching...' : 'Find Paths'}
      </button>
      {error && <p className="text-sm text-red-400">{error}</p>}
      {result && (
        <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-3">
          {result.found ? (
            result.paths.map((path, i) => (
              <div key={i} className="p-4 bg-black/30 border border-[#6FFAFF]/20 rounded-xl">
                <div className="text-[10px] uppercase tracking-widest text-[#6FFAFF] mb-2">Path {i + 1} · {result.hops[i]} hop{result.hops[i] !== 1 ? 's' : ''}</div>
                <div className="flex flex-wrap items-center gap-1">
                  {path.map((node, j) => (
                    <React.Fragment key={j}>
                      <span className="text-xs px-2 py-1 rounded-lg border border-white/10 bg-white/5 text-gray-300">{node}</span>
                      {j < path.length - 1 && <ChevronRight size={12} className="text-gray-600" />}
                    </React.Fragment>
                  ))}
                </div>
              </div>
            ))
          ) : (
            <div className="p-4 bg-yellow-500/5 border border-yellow-500/20 rounded-xl text-sm text-yellow-400">
              No path found between these accounts within 5 hops.
            </div>
          )}
        </motion.div>
      )}
    </div>
  );
}

// ── Chain Explorer (preserved from original) ──────────────────────────────────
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
        <input value={search} onChange={e => setSearch(e.target.value)} placeholder="Search chain ID or typology..."
          className="w-full bg-black/40 border border-white/10 rounded-xl pl-9 pr-4 py-2 text-xs text-white placeholder-gray-600 focus:outline-none focus:border-[#6FFAFF]/40" />
      </div>
      <div className="flex-1 overflow-y-auto space-y-1.5 pr-1" style={{ maxHeight: '60vh' }}>
        {filtered.slice(0, 80).map((c, i) => {
          const cid = c.chain_id ?? c.chainId ?? i;
          const typology = c.typology || c.dominantFlow || 'layering';
          const score = parseFloat(c.chain_risk_score ?? c.muleScore ?? 0.7);
          const isSelected = selected === cid;
          return (
            <motion.button key={cid} initial={{ opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: i * 0.02 }}
              onClick={() => onSelect(cid)}
              className={`w-full text-left p-3 rounded-xl border transition-all ${isSelected ? 'border-[#6FFAFF]/40 bg-[#6FFAFF]/5' : 'border-white/5 hover:border-white/15 bg-black/20'}`}>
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

function ChainDetail({ chainId }) {
  const [detail, setDetail] = useState(null);
  const [loading, setLoading] = useState(false);
  useEffect(() => {
    if (!chainId) return;
    setLoading(true);
    fetch(`${API}/api/network/chains/${chainId}`).then(r => r.json()).then(d => { setDetail(d); setLoading(false); }).catch(() => setLoading(false));
  }, [chainId]);
  if (!chainId) return <div className="flex flex-col items-center justify-center h-64 text-gray-600"><GitBranch size={32} className="mb-3 opacity-30" /><p className="text-sm">Select a chain to drill down</p></div>;
  if (loading) return <div className="flex items-center justify-center h-64"><div className="w-8 h-8 rounded-full border-2 border-[#6FFAFF]/30 border-t-[#6FFAFF] animate-spin" /></div>;
  if (!detail) return <p className="text-sm text-gray-500">No data found for chain #{chainId}</p>;
  const meta = detail.chainMeta || {}; const mule = detail.muleInfo || {}; const summary = detail.summary || {}; const paths = detail.paths || []; const txs = detail.transactions || [];
  const typology = meta.typology || summary.dominantFlow || 'layering'; const typColor = TYPOLOGY_COLOR[typology] || '#6FFAFF';
  return (
    <div className="space-y-4">
      <div className="flex items-start justify-between flex-wrap gap-3">
        <div>
          <h3 className="text-xl font-[Rajdhani] font-bold text-white">Chain #{chainId}</h3>
          <div className="flex items-center gap-2 mt-1">
            <span className="text-xs px-2 py-0.5 rounded-full border font-bold" style={{ color: typColor, borderColor: `${typColor}40`, background: `${typColor}15` }}>{typology}</span>
            <span className="text-xs text-gray-500">{TYPOLOGY_DESC[typology] || ''}</span>
          </div>
        </div>
        {meta.chain_risk_score && <RiskBadge score={parseFloat(meta.chain_risk_score)} />}
      </div>
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        {[['Chain Length', meta.chain_length ?? summary.totalNodes ?? '—'], ['Total Amount', `₹${((parseFloat(meta.total_amount || summary.totalFlowAmount || 0)) / 1e5).toFixed(1)}L`], ['Risk Score', parseFloat(meta.chain_risk_score ?? mule.muleScore ?? 0).toFixed(3)], ['Case Status', (meta.case_status || 'open').toUpperCase()]].map(s => (
          <div key={s[0]} className="bg-black/30 rounded-xl p-3 border border-white/5">
            <div className="text-[9px] uppercase tracking-widest text-gray-500 mb-1">{s[0]}</div>
            <div className="text-sm font-bold font-[Rajdhani] text-[#6FFAFF]">{s[1]}</div>
          </div>
        ))}
      </div>
      {paths.length > 0 && (
        <div>
          <p className="text-[10px] uppercase tracking-widest text-gray-500 mb-2">Transaction Path</p>
          <div className="flex flex-wrap items-center gap-1">
            {paths.slice(0, 10).map((p, i) => (
              <React.Fragment key={i}>
                <span className={`text-xs px-2 py-1 rounded-lg border ${p.src_is_seed_mule ? 'border-red-500/40 bg-red-500/10 text-red-300' : 'border-white/10 bg-white/5 text-gray-300'}`}>{p.src || p.source}</span>
                <ChevronRight size={12} className="text-gray-600" />
                {i === paths.length - 1 && <span className={`text-xs px-2 py-1 rounded-lg border ${p.dst_is_seed_mule ? 'border-red-500/40 bg-red-500/10 text-red-300' : 'border-white/10 bg-white/5 text-gray-300'}`}>{p.dst || p.target}</span>}
              </React.Fragment>
            ))}
          </div>
        </div>
      )}
      {txs.length > 0 && txs[0].suspicion_reason && (
        <div className="p-3 bg-yellow-500/5 border border-yellow-500/20 rounded-xl flex gap-3">
          <AlertTriangle size={15} className="text-yellow-400 shrink-0 mt-0.5" />
          <div><p className="text-[10px] uppercase tracking-widest text-yellow-400 mb-1">Suspicion Reason</p><p className="text-sm text-gray-300">{txs[0].suspicion_reason}</p></div>
        </div>
      )}
    </div>
  );
}

function TypologyOverview({ typologies }) {
  const FALLBACK = [{ name: 'layering', count: 42 }, { name: 'fan-out', count: 31 }, { name: 'fan-in', count: 28 }, { name: 'rapid-pass-through', count: 19 }, { name: 'circular-flow', count: 12 }];
  return (
    <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
      {(typologies.length ? typologies : FALLBACK).map((t, i) => {
        const color = TYPOLOGY_COLOR[t.name] || '#6FFAFF';
        return (
          <motion.div key={t.name} initial={{ opacity: 0, scale: 0.95 }} animate={{ opacity: 1, scale: 1 }} transition={{ delay: i * 0.08 }}
            className="p-4 bg-black/40 border rounded-2xl hover:scale-[1.02] transition-transform" style={{ borderColor: `${color}30` }}>
            <div className="text-2xl font-[Rajdhani] font-bold mb-1" style={{ color }}>{t.count}</div>
            <div className="text-xs font-bold uppercase tracking-widest mb-1" style={{ color }}>{t.name}</div>
            <div className="text-[10px] text-gray-500">{TYPOLOGY_DESC[t.name] || ''}</div>
          </motion.div>
        );
      })}
    </div>
  );
}

// ── Main Network Component ────────────────────────────────────────────────────
export default function Network() {
  const [chains, setChains] = useState([]);
  const [typologies, setTypologies] = useState([]);
  const [selectedChain, setSelectedChain] = useState(null);
  const [tab, setTab] = useState('graph');

  useEffect(() => {
    fetch(`${API}/api/network/chains`).then(r => r.json()).then(d => setChains(d.chains || [])).catch(() => {});
    fetch(`${API}/api/network/typologies`).then(r => r.json()).then(d => setTypologies(d.typologies || [])).catch(() => {});
  }, []);

  const TABS = [
    ['graph', 'Live Graph', <Activity size={13} />],
    ['crossbank', 'Cross-Bank Flow', <Share2 size={13} />],
    ['heatmap', 'Velocity Heatmap', <Map size={13} />],
    ['pathfinder', 'Path Finder', <Zap size={13} />],
    ['chains', 'Chain Explorer', <GitBranch size={13} />],
    ['typologies', 'Typologies', <Layers size={13} />],
  ];

  return (
    <PageShell badge="Mule Network Graph" title="NETWORK" titleHighlight="ANALYSIS" subtitle="Live graph, cross-bank flows, velocity heatmap, path finder, and chain drill-down.">
      <div className="flex gap-2 mb-6 flex-wrap">
        {TABS.map(([id, label, icon]) => (
          <button key={id} onClick={() => setTab(id)}
            className={`flex items-center gap-1.5 px-4 py-2 text-xs font-[Inter] uppercase tracking-widest rounded-full border transition-all ${tab === id ? 'bg-[#6FFAFF]/10 border-[#6FFAFF]/40 text-[#6FFAFF]' : 'border-white/10 text-gray-500 hover:text-white'}`}>
            {icon}{label}
          </button>
        ))}
      </div>
      <AnimatePresence mode="wait">
        <motion.div key={tab} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: 0.2 }}>
          {tab === 'graph' && <ForceGraphTab />}
          {tab === 'crossbank' && <CrossBankFlow />}
          {tab === 'heatmap' && <VelocityHeatmap />}
          {tab === 'pathfinder' && <PathFinder />}
          {tab === 'chains' && (
            <div className="grid md:grid-cols-[320px_1fr] gap-6">
              <div className="bg-black/40 border border-white/10 rounded-2xl p-4">
                <p className="text-[10px] uppercase tracking-widest text-gray-500 mb-3">{chains.length} chains loaded</p>
                <ChainList chains={chains} onSelect={setSelectedChain} selected={selectedChain} />
              </div>
              <div className="bg-black/40 border border-white/10 rounded-2xl p-5"><ChainDetail chainId={selectedChain} /></div>
            </div>
          )}
          {tab === 'typologies' && <TypologyOverview typologies={typologies} />}
        </motion.div>
      </AnimatePresence>
    </PageShell>
  );
}
