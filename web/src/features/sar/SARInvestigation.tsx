import React, { useState, useCallback, useRef, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';

// ── Types ─────────────────────────────────────────────────────────────────────
interface ChainMeta {
  chain_index: number;
  total_chains: number;
  chain_id: string;
  cluster_label: string;
  mule_score: number;
  mule_ratio: number;
  total_nodes: number;
  gt_mule_nodes: number;
  total_flow_amount: number;
  time_span_hours: number;
  is_mule_cluster: boolean;
  confirmed_mule_chain: boolean;
}

interface SARChain {
  meta: ChainMeta;
  sar: string;
}

interface SARResult {
  account_id: string;
  total_chains: number;
  chains: SARChain[];
}

// ── Helpers ────────────────────────────────────────────────────────────────────
const API = import.meta.env.VITE_API_URL ?? 'http://localhost:5001';

function classifyType(sarText: string): 'Layering' | 'Smurfing' | 'LowRisk' {
  const t = sarText.toLowerCase();
  if (t.includes('layering')) return 'Layering';
  if (t.includes('smurfing')) return 'Smurfing';
  return 'LowRisk';
}

function parseSection(text: string, heading: string): string | null {
  // Match numbered sections like "1. Summary" or "**1. Summary**"
  const escapedHeading = heading.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const re = new RegExp(
    `(?:\\*{0,2}\\d+\\.\\s*${escapedHeading}\\*{0,2})[\\s\\S]*?(?=\\n\\*{0,2}\\d+\\.|$)`,
    'i'
  );
  const m = text.match(re);
  if (!m) return null;
  return m[0].replace(/^\*{0,2}\d+\.\s*[^\n]+\*{0,2}\n?/, '').trim();
}

function MarkdownText({ text }: { text: string }) {
  // Very lightweight markdown: bold, bullets
  const lines = text.split('\n');
  return (
    <>
      {lines.map((line, i) => {
        // Bold
        const bold = line.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');
        // Bullet
        const isBullet = /^[\-\*•]\s/.test(line.trim());
        return isBullet ? (
          <li
            key={i}
            className="ml-4 list-none flex gap-2 text-sm leading-relaxed text-gray-300"
          >
            <span className="text-[#6FFAFF] mt-1 shrink-0">▸</span>
            <span dangerouslySetInnerHTML={{ __html: bold.replace(/^[\-\*•]\s/, '') }} />
          </li>
        ) : line.trim() ? (
          <p
            key={i}
            className="text-sm leading-relaxed text-gray-300 mb-1"
            dangerouslySetInnerHTML={{ __html: bold }}
          />
        ) : (
          <div key={i} className="h-2" />
        );
      })}
    </>
  );
}

// ── SAR Report Card ────────────────────────────────────────────────────────────
function SARCard({ chain, index }: { chain: SARChain; index: number }) {
  const { meta, sar } = chain;
  const type = classifyType(sar);
  const [expanded, setExpanded] = useState(index === 0);

  const typeColors: Record<string, string> = {
    Layering: 'text-red-400 border-red-500/40 bg-red-500/10',
    Smurfing: 'text-orange-400 border-orange-500/40 bg-orange-500/10',
    LowRisk: 'text-green-400 border-green-500/40 bg-green-500/10',
  };

  const riskMatch = sar.match(/risk level[:\s]*\*{0,2}(high|medium|low)\*{0,2}/i);
  const riskLevel = riskMatch ? riskMatch[1].toUpperCase() : (meta.mule_score > 0.7 ? 'HIGH' : meta.mule_score > 0.4 ? 'MEDIUM' : 'LOW');

  const riskBadge = {
    HIGH: 'bg-red-500/20 text-red-400 border-red-500/40',
    MEDIUM: 'bg-orange-500/20 text-orange-400 border-orange-500/40',
    LOW: 'bg-green-500/20 text-green-400 border-green-500/40',
  }[riskLevel] ?? 'bg-gray-500/20 text-gray-400 border-gray-500/40';

  const SECTIONS = ['Summary', 'Account Role in Chain', 'Suspicious Indicators', 'Network Description', 'Risk Level', 'Legal Violations'];

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: index * 0.12 }}
      className="border border-white/10 rounded-2xl overflow-hidden bg-white/[0.02] backdrop-blur-sm mb-5"
    >
      {/* Card Header */}
      <button
        onClick={() => setExpanded(e => !e)}
        className="w-full text-left px-6 py-4 flex items-center justify-between hover:bg-white/[0.03] transition-colors"
      >
        <div className="flex items-center gap-4">
          <span className="text-xs font-mono text-[#6FFAFF]/60">CHAIN {meta.chain_index}/{meta.total_chains}</span>
          <span className="text-sm font-bold font-[Rajdhani] tracking-widest text-white">ID #{meta.chain_id}</span>
          <span className={`text-[10px] font-bold uppercase tracking-widest px-2 py-0.5 rounded-full border ${typeColors[type]}`}>
            {type}
          </span>
          <span className={`text-[10px] font-bold uppercase tracking-widest px-2 py-0.5 rounded-full border ${riskBadge}`}>
            {riskLevel} RISK
          </span>
        </div>
        <span className="text-[#6FFAFF]/50 text-lg">{expanded ? '▲' : '▼'}</span>
      </button>

      <AnimatePresence initial={false}>
        {expanded && (
          <motion.div
            initial={{ height: 0 }}
            animate={{ height: 'auto' }}
            exit={{ height: 0 }}
            transition={{ duration: 0.3 }}
            className="overflow-hidden"
          >
            <div className="px-6 pb-6 border-t border-white/5">
              {/* Stats Grid */}
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 py-4">
                {[
                  { label: 'Mule Score', value: meta.mule_score.toFixed(4) },
                  { label: 'Mule Ratio', value: (meta.mule_ratio * 100).toFixed(1) + '%' },
                  { label: 'Total Nodes', value: meta.total_nodes },
                  { label: 'Mule Nodes', value: meta.gt_mule_nodes },
                  { label: 'Flow Amount', value: '₹' + meta.total_flow_amount.toLocaleString('en-IN', { maximumFractionDigits: 0 }) },
                  { label: 'Time Span', value: meta.time_span_hours.toFixed(1) + ' hrs' },
                  { label: 'Mule Cluster', value: meta.is_mule_cluster ? 'YES' : 'NO' },
                  { label: 'Confirmed Chain', value: meta.confirmed_mule_chain ? 'YES' : 'NO' },
                ].map(stat => (
                  <div key={stat.label} className="bg-black/30 rounded-xl px-3 py-2.5 border border-white/5">
                    <div className="text-[9px] uppercase tracking-widest text-gray-500 mb-1">{stat.label}</div>
                    <div className="text-sm font-bold font-[Rajdhani] text-[#6FFAFF]">{stat.value}</div>
                  </div>
                ))}
              </div>

              {/* SAR Sections */}
              <div className="space-y-4 mt-2">
                {SECTIONS.map(section => {
                  const content = parseSection(sar, section);
                  return content ? (
                    <div key={section} className="border border-white/5 rounded-xl p-4 bg-black/20">
                      <h4 className="text-[11px] font-bold uppercase tracking-[0.2em] text-[#6FFAFF] mb-3 print:text-black">
                        {section}
                      </h4>
                      <MarkdownText text={content} />
                    </div>
                  ) : null;
                })}

                {/* Fallback: full text if section parsing yielded nothing */}
                {SECTIONS.every(s => !parseSection(sar, s)) && (
                  <div className="border border-white/5 rounded-xl p-4 bg-black/20">
                    <MarkdownText text={sar} />
                  </div>
                )}
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </motion.div>
  );
}

// ── Loading Animation ──────────────────────────────────────────────────────────
function SARLoader({ accountId }: { accountId: string }) {
  const [dots, setDots] = useState('');
  useEffect(() => {
    const iv = setInterval(() => setDots(d => (d.length >= 3 ? '' : d + '.')), 500);
    return () => clearInterval(iv);
  }, []);

  return (
    <div className="flex flex-col items-center justify-center py-24 gap-6">
      <div className="relative w-20 h-20">
        <div className="absolute inset-0 rounded-full border-2 border-[#6FFAFF]/20 animate-ping" />
        <div className="absolute inset-2 rounded-full border-2 border-[#6FFAFF]/40 animate-ping [animation-delay:0.3s]" />
        <div className="absolute inset-4 rounded-full border-2 border-[#6FFAFF] animate-pulse" />
        <div className="absolute inset-0 flex items-center justify-center">
          <span className="text-[#6FFAFF] text-xs font-bold">SAR</span>
        </div>
      </div>
      <div className="text-center">
        <p className="text-[#6FFAFF] font-[Rajdhani] font-bold text-lg tracking-widest">
          ANALYZING {accountId.toUpperCase()}
        </p>
        <p className="text-gray-500 text-xs mt-1">
          Running RAG chain · Retrieving legal context{dots}
        </p>
        <p className="text-gray-600 text-[10px] mt-1">This may take 1–3 minutes</p>
      </div>
    </div>
  );
}

// ── Main Component ─────────────────────────────────────────────────────────────
export default function SARInvestigation() {
  const [accountId, setAccountId] = useState('');
  const [phase, setPhase] = useState<'idle' | 'loading' | 'result' | 'error'>('idle');
  const [jobId, setJobId] = useState<string | null>(null);
  const [result, setResult] = useState<SARResult | null>(null);
  const [errorMsg, setErrorMsg] = useState('');
  const pollingRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const reportRef = useRef<HTMLDivElement>(null);

  const stopPolling = useCallback(() => {
    if (pollingRef.current) {
      clearInterval(pollingRef.current);
      pollingRef.current = null;
    }
  }, []);

  const startPolling = useCallback((jid: string) => {
    stopPolling();
    pollingRef.current = setInterval(async () => {
      try {
        const res = await fetch(`${API}/api/sar/status/${jid}`);
        const data = await res.json();
        if (data.status === 'complete') {
          stopPolling();
          setResult(data.output);
          setPhase('result');
        } else if (data.status === 'error') {
          stopPolling();
          setErrorMsg(data.error || 'Unknown error from SAR engine');
          setPhase('error');
        }
      } catch {
        // Network glitch, keep polling
      }
    }, 2500);
  }, [stopPolling]);

  const handleGenerate = useCallback(async () => {
    if (!accountId.trim()) return;
    setPhase('loading');
    setResult(null);
    setErrorMsg('');
    try {
      const res = await fetch(`${API}/api/sar/generate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ accountId: accountId.trim() }),
      });
      const data = await res.json();
      if (!res.ok) {
        setErrorMsg(data.error || 'Failed to start SAR generation');
        setPhase('error');
        return;
      }
      setJobId(data.jobId);
      startPolling(data.jobId);
    } catch (e) {
      setErrorMsg('Cannot reach the backend. Is it running on port 5001?');
      setPhase('error');
    }
  }, [accountId, startPolling]);

  const handleReset = () => {
    stopPolling();
    setPhase('idle');
    setResult(null);
    setErrorMsg('');
    setJobId(null);
  };

  const handleDownloadPDF = () => {
    window.print();
  };

  // Cleanup polling on unmount
  useEffect(() => () => stopPolling(), [stopPolling]);

  return (
    <>
      {/* Print-only styles */}
      <style>{`
        @media print {
          body * { visibility: hidden !important; }
          #sar-report, #sar-report * { visibility: visible !important; }
          #sar-report { position: fixed; top: 0; left: 0; width: 100%; background: white !important; color: black !important; padding: 2rem; }
          .no-print { display: none !important; }
        }
      `}</style>

      <div className="min-h-screen pt-28 pb-16 px-4 md:px-8 max-w-5xl mx-auto">

        {/* Page Header */}
        <div className="mb-10 no-print">
          <div className="flex items-center gap-3 mb-2">
            <div className="w-8 h-[2px] bg-[#6FFAFF]" />
            <span className="text-[10px] uppercase tracking-[0.4em] text-[#6FFAFF]/70 font-[Inter]">Suspicious Activity Report</span>
          </div>
          <h1 className="text-4xl md:text-5xl font-[Rajdhani] font-bold tracking-wider text-white">
            SAR <span className="text-[#6FFAFF]">INVESTIGATION</span>
          </h1>
          <p className="text-sm text-gray-500 mt-2 max-w-xl">
            Enter an Account ID to generate a comprehensive Suspicious Activity Report using
            AI-powered RAG analysis of confirmed mule chains and AML regulatory context.
          </p>
        </div>

        {/* Input Panel */}
        <AnimatePresence mode="wait">
          {(phase === 'idle' || phase === 'error') && (
            <motion.div
              key="input"
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -12 }}
              className="rounded-2xl border border-white/10 bg-white/[0.03] p-6 mb-8 backdrop-blur-sm no-print"
            >
              <label className="block text-[10px] uppercase tracking-[0.3em] text-[#6FFAFF]/60 mb-3">
                Account ID
              </label>
              <div className="flex flex-col sm:flex-row gap-3">
                <input
                  type="text"
                  value={accountId}
                  onChange={e => setAccountId(e.target.value)}
                  onKeyDown={e => e.key === 'Enter' && handleGenerate()}
                  placeholder="e.g.  A4522"
                  className="flex-1 bg-black/40 border border-white/10 rounded-xl px-5 py-3 text-white placeholder-gray-600 text-sm font-mono focus:outline-none focus:border-[#6FFAFF]/60 transition-colors"
                />
                <button
                  onClick={handleGenerate}
                  disabled={!accountId.trim()}
                  className="px-7 py-3 rounded-xl bg-[#6FFAFF]/10 border border-[#6FFAFF]/30 text-[#6FFAFF] text-xs font-bold uppercase tracking-widest hover:bg-[#6FFAFF] hover:text-black transition-all disabled:opacity-30 disabled:cursor-not-allowed whitespace-nowrap"
                >
                  Generate SAR Report
                </button>
              </div>

              {phase === 'error' && (
                <motion.div
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  className="mt-4 p-3 rounded-xl border border-red-500/30 bg-red-500/10"
                >
                  <p className="text-red-400 text-sm font-mono">⚠ {errorMsg}</p>
                </motion.div>
              )}
            </motion.div>
          )}

          {/* Loading Phase */}
          {phase === 'loading' && (
            <motion.div
              key="loading"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="no-print"
            >
              <SARLoader accountId={accountId} />
            </motion.div>
          )}

          {/* Result Phase */}
          {phase === 'result' && result && (
            <motion.div
              key="result"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
            >
              {/* Result header / toolbar */}
              <div className="flex items-center justify-between mb-6 no-print">
                <div>
                  <div className="text-[10px] uppercase tracking-[0.3em] text-[#6FFAFF]/60 mb-1">Report Generated</div>
                  <h2 className="text-2xl font-[Rajdhani] font-bold text-white tracking-wider">
                    Account: <span className="text-[#6FFAFF]">{result.account_id}</span>
                    <span className="text-sm text-gray-500 ml-3 tracking-normal font-normal">
                      · {result.total_chains} chain{result.total_chains !== 1 ? 's' : ''} found
                    </span>
                  </h2>
                </div>
                <div className="flex gap-3">
                  <button
                    onClick={handleDownloadPDF}
                    className="px-5 py-2 rounded-xl bg-[#6FFAFF]/10 border border-[#6FFAFF]/30 text-[#6FFAFF] text-[10px] font-bold uppercase tracking-widest hover:bg-[#6FFAFF] hover:text-black transition-all"
                  >
                    ↓ Download PDF
                  </button>
                  <button
                    onClick={handleReset}
                    className="px-5 py-2 rounded-xl bg-white/5 border border-white/10 text-gray-400 text-[10px] font-bold uppercase tracking-widest hover:bg-white/10 transition-all"
                  >
                    New Query
                  </button>
                </div>
              </div>

              {/* Printable report area */}
              <div id="sar-report" ref={reportRef}>
                {/* Print-only report title */}
                <div className="hidden print:block mb-6">
                  <h1 className="text-2xl font-bold">Suspicious Activity Report</h1>
                  <p className="text-sm mt-1">Account Under Investigation: <strong>{result.account_id}</strong></p>
                  <p className="text-sm">Total Chains: {result.total_chains}</p>
                  <p className="text-xs text-gray-500 mt-1">Generated: {new Date().toLocaleString()}</p>
                  <hr className="my-4" />
                </div>

                {result.chains.map((chain, i) => (
                  <SARCard key={chain.meta.chain_id} chain={chain} index={i} />
                ))}
              </div>
            </motion.div>
          )}
        </AnimatePresence>

        {/* How it works footer note */}
        {phase === 'idle' && (
          <div className="mt-6 p-4 rounded-xl border border-white/5 bg-white/[0.01] no-print">
            <p className="text-[10px] uppercase tracking-widest text-gray-600 mb-2">How it works</p>
            <div className="flex flex-col sm:flex-row gap-4">
              {[
                { step: '01', label: 'CSV Sync', desc: 'Latest BGLR confirmed mule chains are loaded into the RAG engine' },
                { step: '02', label: 'RAG Retrieval', desc: 'Relevant AML legal documents (RBI guidelines, AML frameworks) are retrieved as context' },
                { step: '03', label: 'LLM Analysis', desc: 'Gemini 2.5 Flash classifies the chain and generates a structured SAR report' },
              ].map(item => (
                <div key={item.step} className="flex gap-3 flex-1">
                  <span className="text-[#6FFAFF]/30 font-[Rajdhani] font-bold text-2xl leading-none">{item.step}</span>
                  <div>
                    <p className="text-xs font-bold text-white/50 uppercase tracking-widest mb-0.5">{item.label}</p>
                    <p className="text-[11px] text-gray-600 leading-relaxed">{item.desc}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </>
  );
}
