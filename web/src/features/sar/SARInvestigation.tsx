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
const API = 'http://localhost:5001';

function SARCard({chain, onEdit}: {chain: SARChain; onEdit: (text:string)=>void}) {
  const {meta,sar}=chain;
  return <section className="border border-white/10 rounded-2xl p-5 mb-5">
    <h3 className="font-semibold">Path {meta.chain_id} · {meta.total_nodes} parties · {meta.gt_mule_nodes} flagged</h3>
    <p className="my-3 text-sm text-slate-400">
      Total across payments {meta.total_flow_amount.toLocaleString()} · {meta.time_span_hours.toFixed(2)} hours ·
      Highest owner score {(meta.mule_score*100).toFixed(2)}% · Flagged share of owners {(meta.mule_ratio*100).toFixed(1)}%
    </p>
    <textarea aria-label={'Draft for path '+meta.chain_id} rows={14} value={sar} onChange={e=>onEdit(e.target.value)}
      className="no-print bg-black/40 border border-white/20 p-4 rounded-lg w-full text-slate-200 leading-relaxed text-sm"/>
    <div className="hidden print:block whitespace-pre-wrap break-words">{sar}</div>
  </section>;
}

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
  const [accountId, setAccountId] = useState(sessionStorage.getItem('subject') || '');
  const [phase, setPhase] = useState<'idle' | 'loading' | 'result' | 'error'>('idle');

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
        const res = await fetch(`${API}/sar/status/${jid}`);
        const data = await res.json();
        if (!res.ok) {
          stopPolling(); setErrorMsg(data.error || 'Draft unavailable'); setPhase('error');
        } else if (data.status === 'complete') {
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
      const res = await fetch(`${API}/sar/generate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ jobId: sessionStorage.getItem('run'), accountId: accountId.trim() }),
      });
      const data = await res.json();
      if (!res.ok) {
        setErrorMsg(data.error || 'Failed to start SAR generation');
        setPhase('error');
        return;
      }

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
          nav, canvas, #root > div > div.fixed { display: none !important; }
          #root * { color: black !important; background: white !important; overflow: visible !important; }
          #sar-report { width: 100%; }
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
            Generating a draft sends account aliases, transfer statistics and retrieved legal excerpts to Groq. Review the evidence and citations before use.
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
                  Generate SAR draft
                </button>
              </div>

              {accountId.trim() && <a href="#flows" className="inline-block mt-4 text-sm text-teal-200"
                onClick={()=>sessionStorage.setItem('flowAccount',accountId.trim())}>Review payment evidence →</a>}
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
              <div className="flex flex-wrap gap-3 items-center justify-between mb-6 no-print">
                <div>
                  <div className="text-[10px] uppercase tracking-[0.3em] text-[#6FFAFF]/60 mb-1">Draft ready for human review</div>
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
                    Print / Save PDF
                  </button>
                  <button
                    onClick={handleReset}
                    className="px-5 py-2 rounded-xl bg-white/5 border border-white/10 text-gray-400 text-[10px] font-bold uppercase tracking-widest hover:bg-white/10 transition-all"
                  >
                    New Query
                  </button>
                </div>
              </div>

              <p className="text-sm text-slate-300 mb-5 no-print">Edit each draft below. Verify the facts and citations before exporting. Save a PDF before leaving this page to keep your edits.</p>
              <div id="sar-report" ref={reportRef}>
                {/* Print-only report title */}
                <div className="hidden print:block mb-6">
                  <h1 className="text-2xl font-bold">Suspicious Activity Report · Draft</h1>
                  <p className="text-sm mt-1">Account Under Investigation: <strong>{result.account_id}</strong></p>
                  <p className="text-sm">Total Chains: {result.total_chains}</p>
                  <p className="text-xs text-gray-500 mt-1">Generated: {new Date().toLocaleString()}</p>
                  <hr className="my-4" />
                </div>

                {result.chains.map((chain, i) => (
                  <SARCard key={chain.meta.chain_id} chain={chain} onEdit={text=>setResult({...result,
                    chains:result.chains.map((c,k)=>k===i?{...c,sar:text}:c)})} />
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
                { step: '01', label: 'CSV Sync', desc: 'Selected upload’s transaction paths are loaded into the RAG engine' },
                { step: '02', label: 'RAG Retrieval', desc: 'Relevant AML legal documents (RBI guidelines, AML frameworks) are retrieved as context' },
                { step: '03', label: 'LLM Analysis', desc: 'Groq classifies the chain and generates a structured SAR report' },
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
