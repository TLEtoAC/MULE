import React from 'react';
import { motion } from 'framer-motion';
import { GitBranch, Cpu, Network, Shield, FileText, BarChart2 } from 'lucide-react';
import PageShell from '../../components/ui/PageShell';

function GlassPanel({ children, className = '' }) {
  return <div className={`bg-black/40 border border-white/10 rounded-2xl p-6 ${className}`}>{children}</div>;
}

const PIPELINE_STAGES = [
  {
    step: '01',
    name: 'Markov Chain Analysis',
    icon: <BarChart2 size={20} className="text-[#6FFAFF]" />,
    desc: 'Each account\'s transaction history is modeled as a Markov chain across 5 behavioral states (normal, sudden inflow, sudden outflow, high velocity, dormant). Steady-state probabilities reveal anomalous behavioral patterns.',
    output: 'markov_steady_states.csv',
    tech: ['Python', 'NumPy', 'Pandas'],
  },
  {
    step: '02',
    name: 'BFS Chain Expansion',
    icon: <GitBranch size={20} className="text-[#6FFAFF]" />,
    desc: 'Breadth-First Search traverses the transaction graph from seed mule accounts, expanding multi-hop chains. Captures layering, fan-in/fan-out, and circular flow patterns across the network.',
    output: 'bfs_transaction_paths.csv · bfs_chain_summary.csv',
    tech: ['NetworkX', 'BFS', 'Graph Theory'],
  },
  {
    step: '03',
    name: 'GNN Clustering & Scoring',
    icon: <Network size={20} className="text-[#6FFAFF]" />,
    desc: 'A Graph Neural Network (BGLR2) learns structural embeddings of mule chains. HDBSCAN clustering groups similar chains. Final mule scores are computed per chain with confirmed mule chain classification.',
    output: 'results/confirmed_mule_chains.csv',
    tech: ['PyTorch Geometric', 'HDBSCAN', 'GNN'],
  },
];

const TECH_STACK = [
  { category: 'ML Pipeline', items: ['Python 3.10+', 'PyTorch', 'PyTorch Geometric', 'scikit-learn', 'HDBSCAN', 'NumPy', 'Pandas'] },
  { category: 'Backend', items: ['Flask', 'Flask-CORS', 'Groq API (llama3-8b)', 'python-dotenv'] },
  { category: 'SAR Engine', items: ['LangChain', 'FAISS', 'Google Gemini 2.5 Flash', 'HuggingFace Embeddings'] },
  { category: 'Frontend', items: ['React 18', 'Vite', 'Tailwind CSS', 'Framer Motion', 'Lucide React', 'Three.js / R3F'] },
];

const LEGAL_DOCS = [
  'AML CFT Guidelines 2023',
  'KYC Master Direction 2016 (RBI)',
  'PMLA 2002 – Reporting Obligations',
  'FIU-IND SAR Filing Guidelines',
  'FATF Recommendation 16 – Wire Transfers',
];

export default function About() {
  return (
    <PageShell
      badge="About DETECTRA"
      title="PLATFORM"
      titleHighlight="OVERVIEW"
      subtitle="AI-powered money mule detection using Markov chains, BFS graph traversal, GNN clustering, and RAG-based SAR generation."
    >
      <div className="space-y-8">

        {/* Project Overview */}
        <GlassPanel>
          <div className="flex items-start gap-4">
            <div className="w-12 h-12 rounded-xl bg-[#6FFAFF]/10 border border-[#6FFAFF]/20 flex items-center justify-center shrink-0">
              <Shield size={22} className="text-[#6FFAFF]" />
            </div>
            <div>
              <h2 className="text-xl font-[Rajdhani] font-bold text-white mb-2">What is DETECTRA?</h2>
              <p className="text-sm text-gray-400 leading-relaxed max-w-3xl">
                DETECTRA is an AML (Anti-Money Laundering) intelligence platform designed to detect money mule networks in Indian banking transactions. It combines statistical anomaly detection, graph-based chain expansion, and deep learning to identify, classify, and report suspicious mule chains — from raw transaction data to FIU-IND-ready SAR reports.
              </p>
            </div>
          </div>
        </GlassPanel>

        {/* 3-Stage Pipeline */}
        <div>
          <p className="text-[10px] uppercase tracking-[0.3em] text-gray-500 mb-4">3-Stage Detection Pipeline</p>
          <div className="grid md:grid-cols-3 gap-4">
            {PIPELINE_STAGES.map((stage, i) => (
              <motion.div
                key={stage.step}
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: i * 0.1 }}
                className="bg-black/40 border border-white/10 rounded-2xl p-5 hover:border-[#6FFAFF]/30 transition-all group"
              >
                <div className="flex items-center gap-3 mb-4">
                  <span className="text-3xl font-[Rajdhani] font-bold text-[#6FFAFF]/20 group-hover:text-[#6FFAFF]/40 transition-colors">{stage.step}</span>
                  <div className="w-9 h-9 rounded-lg bg-[#6FFAFF]/10 border border-[#6FFAFF]/20 flex items-center justify-center">
                    {stage.icon}
                  </div>
                </div>
                <h3 className="text-sm font-bold text-white mb-2 font-[Rajdhani] tracking-wide">{stage.name}</h3>
                <p className="text-xs text-gray-500 leading-relaxed mb-4">{stage.desc}</p>
                <div className="pt-3 border-t border-white/5">
                  <p className="text-[9px] uppercase tracking-widest text-gray-600 mb-1">Output</p>
                  <p className="text-[10px] text-[#6FFAFF]/70 font-mono">{stage.output}</p>
                </div>
                <div className="flex flex-wrap gap-1 mt-3">
                  {stage.tech.map(t => (
                    <span key={t} className="text-[9px] px-2 py-0.5 rounded-full bg-white/5 border border-white/10 text-gray-400">{t}</span>
                  ))}
                </div>
              </motion.div>
            ))}
          </div>
        </div>

        {/* Tech Stack */}
        <div>
          <p className="text-[10px] uppercase tracking-[0.3em] text-gray-500 mb-4">Technology Stack</p>
          <div className="grid sm:grid-cols-2 md:grid-cols-4 gap-4">
            {TECH_STACK.map((cat, i) => (
              <motion.div
                key={cat.category}
                initial={{ opacity: 0, scale: 0.95 }}
                animate={{ opacity: 1, scale: 1 }}
                transition={{ delay: i * 0.08 }}
                className="bg-black/40 border border-white/10 rounded-2xl p-4"
              >
                <p className="text-[10px] uppercase tracking-widest text-[#6FFAFF] mb-3">{cat.category}</p>
                <div className="space-y-1.5">
                  {cat.items.map(item => (
                    <div key={item} className="flex items-center gap-2">
                      <div className="w-1 h-1 rounded-full bg-[#6FFAFF]/40" />
                      <span className="text-xs text-gray-400">{item}</span>
                    </div>
                  ))}
                </div>
              </motion.div>
            ))}
          </div>
        </div>

        {/* Legal Docs */}
        <GlassPanel>
          <div className="flex items-start gap-4">
            <FileText size={18} className="text-[#6FFAFF] shrink-0 mt-0.5" />
            <div>
              <h3 className="text-sm font-bold text-white mb-3 font-[Rajdhani] tracking-wide">Regulatory Context Documents</h3>
              <p className="text-xs text-gray-500 mb-3">The RBI Brain and SAR engine use these documents as grounding context for compliance Q&A and report generation:</p>
              <div className="flex flex-wrap gap-2">
                {LEGAL_DOCS.map(doc => (
                  <span key={doc} className="text-xs px-3 py-1.5 rounded-full bg-[#6FFAFF]/5 border border-[#6FFAFF]/20 text-[#6FFAFF]/80">{doc}</span>
                ))}
              </div>
            </div>
          </div>
        </GlassPanel>

        {/* Architecture Note */}
        <GlassPanel>
          <p className="text-[10px] uppercase tracking-[0.3em] text-gray-500 mb-3">Architecture</p>
          <div className="flex flex-wrap items-center gap-2 text-xs text-gray-400">
            {['CSV Input', '→', 'Markov (Python)', '→', 'BFS (NetworkX)', '→', 'GNN/HDBSCAN', '→', 'Flask API', '→', 'React Frontend', '→', 'SAR (Gemini RAG)'].map((item, i) => (
              <span key={i} className={item === '→' ? 'text-[#6FFAFF]/30' : 'px-2 py-1 rounded-lg bg-white/5 border border-white/10'}>{item}</span>
            ))}
          </div>
        </GlassPanel>

      </div>
    </PageShell>
  );
}
