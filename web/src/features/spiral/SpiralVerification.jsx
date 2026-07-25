import React, { useState } from 'react';
import { Search, ShieldAlert, ShieldCheck, Activity, AlertTriangle, ArrowRight, CornerDownRight } from 'lucide-react';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:5001';

export default function SpiralVerification() {
  const [accountId, setAccountId] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [result, setResult] = useState(null);

  const handleVerify = async (e) => {
    e.preventDefault();
    if (!accountId.trim()) return;

    setLoading(true);
    setError(null);
    setResult(null);

    try {
      const response = await fetch(`${API_BASE_URL}/spiral/verify`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ accountId: accountId.trim() })
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error || 'Failed to verify account');
      }

      setResult(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen pt-32 pb-24 px-6 max-w-6xl mx-auto">
      {/* Header */}
      <div className="mb-12">
        <h1 className="text-4xl font-[Rajdhani] font-bold text-white mb-2 uppercase tracking-widest flex items-center gap-3">
          <Activity className="text-[#6FFAFF] w-8 h-8" />
          Spiral Tracking Verification
        </h1>
        <p className="text-[#6FFAFF]/60 font-[Inter] text-sm uppercase tracking-widest">
          Verify BFS layer expansion and network verdicts on-the-fly
        </p>
      </div>

      {/* Input Section */}
      <div className="glass p-6 rounded-2xl border border-white/10 mb-8 shadow-[0_0_30px_rgba(0,0,0,0.5)]">
        <form onSubmit={handleVerify} className="flex gap-4 items-center">
          <div className="relative flex-1">
            <Search className="absolute left-4 top-1/2 -translate-y-1/2 w-5 h-5 text-white/40" />
            <input
              type="text"
              value={accountId}
              onChange={(e) => setAccountId(e.target.value)}
              placeholder="Enter Account ID (e.g. AGG1_F00045) to set as seed..."
              className="w-full bg-black/40 border border-white/10 rounded-xl py-4 pl-12 pr-4 text-white placeholder-white/30 font-[Inter] focus:outline-none focus:border-[#6FFAFF]/50 transition-colors"
            />
          </div>
          <button
            type="submit"
            disabled={loading || !accountId.trim()}
            className="bg-[#6FFAFF]/10 border border-[#6FFAFF]/30 text-[#6FFAFF] hover:bg-[#6FFAFF] hover:text-black font-bold uppercase tracking-widest py-4 px-8 rounded-xl transition-all disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {loading ? 'Running...' : 'Run Tracker'}
          </button>
        </form>
        {error && (
          <div className="mt-4 p-4 bg-red-500/10 border border-red-500/30 rounded-lg text-red-400 text-sm flex items-center gap-2">
            <AlertTriangle className="w-4 h-4" />
            {error}
          </div>
        )}
      </div>

      {/* Results Section */}
      {result && (
        <div className="animate-in fade-in slide-in-from-bottom-8 duration-500">
          
          {/* Verdict Banner */}
          <div className={`p-6 rounded-2xl border mb-8 flex items-center justify-between ${
            result.verdict === 'MULE' 
              ? 'bg-red-500/10 border-red-500/30' 
              : 'bg-emerald-500/10 border-emerald-500/30'
          }`}>
            <div className="flex items-center gap-4">
              {result.verdict === 'MULE' ? (
                <div className="w-16 h-16 rounded-full bg-red-500/20 flex items-center justify-center border border-red-500/30 shadow-[0_0_20px_rgba(239,68,68,0.2)]">
                  <ShieldAlert className="w-8 h-8 text-red-500" />
                </div>
              ) : (
                <div className="w-16 h-16 rounded-full bg-emerald-500/20 flex items-center justify-center border border-emerald-500/30 shadow-[0_0_20px_rgba(16,185,129,0.2)]">
                  <ShieldCheck className="w-8 h-8 text-emerald-500" />
                </div>
              )}
              <div>
                <h2 className={`text-2xl font-[Rajdhani] font-bold uppercase tracking-widest mb-1 ${
                  result.verdict === 'MULE' ? 'text-red-500' : 'text-emerald-500'
                }`}>
                  {result.verdict} NETWORK
                </h2>
                <p className="text-white/60 text-sm font-[Inter]">
                  {result.reason}
                </p>
              </div>
            </div>
            <div className="text-right">
              <div className="text-white/40 text-xs uppercase tracking-widest mb-1">Seed Node</div>
              <div className="font-mono text-lg text-white">{result.accountId}</div>
            </div>
          </div>

          {/* Spirals */}
          <div className="space-y-6">
            <h3 className="text-xl font-[Rajdhani] font-bold text-white uppercase tracking-widest mb-4">
              Layer Expansion Analysis
            </h3>
            
            {result.spirals.map((spiral, idx) => (
              <div key={idx} className="relative glass p-6 rounded-2xl border border-white/5">
                {idx > 0 && (
                  <div className="absolute -top-6 left-12 h-6 w-px bg-white/10" />
                )}
                
                <div className="flex items-start gap-6">
                  {/* Spiral Number Badge */}
                  <div className={`shrink-0 w-12 h-12 rounded-xl flex items-center justify-center text-xl font-bold font-[Rajdhani] ${
                    spiral.hasMule 
                      ? 'bg-red-500/20 text-red-500 border border-red-500/30' 
                      : 'bg-emerald-500/20 text-emerald-500 border border-emerald-500/30'
                  }`}>
                    L{spiral.depth}
                  </div>
                  
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-3 mb-4">
                      <span className="text-white/80 font-[Inter] text-sm uppercase tracking-widest font-semibold">
                        Spiral Depth {spiral.depth}
                      </span>
                      <span className={`text-[10px] uppercase tracking-widest px-2 py-1 rounded-full ${
                        spiral.hasMule ? 'bg-red-500/20 text-red-400' : 'bg-emerald-500/20 text-emerald-400'
                      }`}>
                        {spiral.hasMule ? 'Has Mule' : 'All Clean'}
                      </span>
                    </div>

                    <div className="flex flex-wrap gap-2">
                      {spiral.nodes.map((node, nIdx) => (
                        <div 
                          key={nIdx}
                          className={`flex items-center gap-2 px-3 py-1.5 rounded-lg border text-sm font-mono ${
                            node.isMule 
                              ? 'bg-red-500/10 border-red-500/30 text-red-200' 
                              : 'bg-white/5 border-white/10 text-white/70'
                          }`}
                        >
                          {node.accountId}
                          {node.isMule ? (
                            <span className="text-[10px] text-red-500 font-bold bg-red-500/20 px-1 rounded">M</span>
                          ) : (
                            <span className="text-[10px] text-emerald-500 font-bold bg-emerald-500/20 px-1 rounded">C</span>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>

        </div>
      )}
    </div>
  );
}
