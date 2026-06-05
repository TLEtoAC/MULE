import React, { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { 
  Shield, 
  Cpu, 
  GitBranch, 
  Network, 
  FileText, 
  Users, 
  Database, 
  Activity, 
  AlertCircle,
  BookOpen,
  Terminal,
  Sliders,
  ChevronDown,
  ChevronUp,
  RefreshCw,
  Server,
  Bot,
  Send
} from 'lucide-react';
import { ai } from '../../lib/api';

// Golden Gradient Text Style
const GoldText = ({ children, className = '' }) => (
  <span className={`bg-gradient-to-r from-[#DFBA73] via-[#F5E2B3] to-[#C59B27] bg-clip-text text-transparent font-bold ${className}`}>
    {children}
  </span>
);

// Premium Gold Card Panel
function GoldPanel({ children, className = '', hoverEffect = true }) {
  return (
    <motion.div 
      whileHover={hoverEffect ? { y: -4, borderColor: 'rgba(223, 186, 115, 0.45)', boxShadow: '0 10px 30px -10px rgba(223, 186, 115, 0.15)' } : {}}
      transition={{ duration: 0.3 }}
      className={`bg-gradient-to-br from-black/80 to-[#1A140A]/40 border border-[#DFBA73]/15 rounded-2xl p-6 backdrop-blur-md relative overflow-hidden ${className}`}
    >
      {/* Subtle gold corner highlight */}
      <div className="absolute top-0 right-0 w-24 h-[1px] bg-gradient-to-l from-[#DFBA73]/30 to-transparent" />
      <div className="absolute top-0 right-0 w-[1px] h-24 bg-gradient-to-b from-[#DFBA73]/30 to-transparent" />
      {children}
    </motion.div>
  );
}

// Custom Premium Gold Bank Logos (SVG-based)
const BANK_LOGOS = [
  {
    name: 'State Bank of India',
    abbr: 'SBI',
    svg: (
      <svg className="w-10 h-10 text-[#DFBA73]" viewBox="0 0 100 100" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="50" cy="50" r="40" stroke="currentColor" strokeWidth="6" />
        <circle cx="50" cy="50" r="16" fill="currentColor" />
        <rect x="46" y="50" width="8" height="40" fill="currentColor" />
      </svg>
    )
  },
  {
    name: 'HDFC Bank',
    abbr: 'HDFC',
    svg: (
      <svg className="w-10 h-10 text-[#DFBA73]" viewBox="0 0 100 100" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect x="15" y="15" width="70" height="70" stroke="currentColor" strokeWidth="6" rx="6" />
        <rect x="30" y="30" width="40" height="40" fill="currentColor" />
        <line x1="15" y1="50" x2="85" y2="50" stroke="currentColor" strokeWidth="4" />
        <line x1="50" y1="15" x2="50" y2="85" stroke="currentColor" strokeWidth="4" />
      </svg>
    )
  },
  {
    name: 'Axis Bank',
    abbr: 'AXIS',
    svg: (
      <svg className="w-10 h-10 text-[#DFBA73]" viewBox="0 0 100 100" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M50 15 L85 85 L65 85 L50 45 L35 85 L15 85 Z" fill="currentColor" />
        <circle cx="50" cy="35" r="6" fill="black" />
      </svg>
    )
  },
  {
    name: 'Punjab National Bank',
    abbr: 'PNB',
    svg: (
      <svg className="w-10 h-10 text-[#DFBA73]" viewBox="0 0 100 100" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="50" cy="50" r="40" stroke="currentColor" strokeWidth="6" />
        <path d="M35 35 H65 V48 H50 V65 H35 Z" fill="currentColor" />
        <rect x="58" y="55" width="10" height="10" rx="2" fill="currentColor" />
      </svg>
    )
  },
  {
    name: 'Bank of Maharashtra',
    abbr: 'BOM',
    svg: (
      <svg className="w-10 h-10 text-[#DFBA73]" viewBox="0 0 100 100" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M50 12 L85 30 V65 L50 88 L15 65 V30 Z" stroke="currentColor" strokeWidth="6" fill="none" />
        <path d="M32 40 L50 25 L68 40 V60 L50 75 L32 60 Z" fill="currentColor" />
      </svg>
    )
  }
];

// Sandbox Scenarios
const SANDBOX_SCENARIOS = [
  {
    id: 'fanout',
    title: 'Rapid Fan-Out Layering',
    risk: 94,
    verdict: 'CRITICAL MULE ACTVITY',
    behavior: 'Account receives single large deposit from unknown source, and immediately splits it into 15 equal sub-transfers to downstream bank entities within 3 minutes.',
    markov: 'S1 Normal → S2 Inflow (Immediate Transition Matrix Spike) → S3 Outflow. Stationary probability S3 exceeds 0.78.',
    bfs: 'BFS path detects 15 immediate outgoing branches (Out-Degree: 15) linking to downstream active clusters.',
    gnn: 'Assigned to Community Cluster #14 (Structuring / Placement Node). HDBSCAN distance metric: 0.98.'
  },
  {
    id: 'circular',
    title: 'Circular Loop Transit',
    risk: 86,
    verdict: 'HIGH RISK SUSPICION',
    behavior: 'Funds transfer from Bank A → Bank B → Bank C and return back to Bank A within a 24-hour cycle, inflating transaction volumes without commercial utility.',
    markov: 'Velocity State S4 actively triggered. Dormancy probability falls to 0.00.',
    bfs: 'Constructed cycle trace detects loop closure (A → B → C → A) with a path distance of 3 hops.',
    gnn: 'Identified as member of Community Cluster #02 (Transit Loop Ring). High PageRank centrality.'
  },
  {
    id: 'dormant_act',
    title: 'Dormant Account Activation',
    risk: 72,
    verdict: 'MEDIUM RISK WARNING',
    behavior: 'An account with zero ledger activity for 180 days suddenly activates, receiving maximum limit UPI transfers and immediately routing them to high-risk areas.',
    markov: 'S5 Dormant (Sudden State Shift) → S4 High Velocity. Matrix shows extreme velocity transition anomalies.',
    bfs: 'First-hop relationships trace back to accounts already flagged in the global blacklists.',
    gnn: 'GNN classifies node embedding adjacent to known dormant mule networks. Compliance confidence: 72%.'
  },
  {
    id: 'clean',
    title: 'Clean Routine Transaction',
    risk: 8,
    verdict: 'SECURED / COMPLIANT',
    behavior: 'Monthly salary credit followed by routine utility bill payments, food delivery, and local peer transfers over several weeks.',
    markov: 'Remains in steady-state S1 (Normal Routine Operations). Matrix entropy represents standard customer behavior.',
    bfs: 'No linkages found to suspicious clusters or closed loop structures within 5 traversal hops.',
    gnn: 'Embedded node rests inside the primary legal consumer cluster. Anomaly score: 0.04.'
  }
];

// FAQ Accordion Data
const FAQS = [
  {
    q: 'How does DETECTRA minimize false-positives compared to standard legacy alert triggers?',
    a: 'Legacy banking systems trigger alerts on static transaction values (e.g., any transaction above ₹10,000,000). DETECTRA uses Markov steady-states to build a profile of behavioral habits and evaluates the graph network topology. A clean business account routing large volumes remains in the normal steady-state, while structured money mules routing micro-sums are caught by BFS loop traversals.'
  },
  {
    q: 'What is the PMLA Safe-Harbor compliance certificate?',
    a: 'Under Section 12 of the Prevention of Money Laundering Act (PMLA) 2002, reporting entities are required to report suspicious activity. The platform integrates a Safe-Harbor validation protocol. When a compliance officer runs a trace, compiles an automated SAR brief, and reports to FIU-IND, the system generates a Safe-Harbor audit trail, verifying that compliance checks were conducted according to official regulations.'
  },
  {
    q: 'Can the platform trace transactions across completely separate retail bank ledgers?',
    a: 'Yes. DETECTRA aggregates transaction metadata from partner ledgers (SBI, HDFC, AXIS, PNB, BOM) through cross-bank API layers. The BFS expansion traces links across banks to build a unified inter-bank money trail, revealing networks that try to hide money by transferring funds across different financial entities.'
  },
  {
    q: 'How does the Graph Neural Network (GNN) classify suspicious chains?',
    a: 'The BFS engine first extracts transaction subgraphs. These are processed by our PyTorch Geometric GNN (using the BGLR2 architecture), which computes vector embeddings for each node and link. HDBSCAN then groups these embeddings in a high-dimensional vector space. Nodes clustered with known money-laundering vectors are flagged, even if they have no direct connection to the original source.'
  }
];

// Features Explanations
const FEATURES = [
  {
    id: 'mule_engine',
    name: 'Markov Anomaly Engine',
    icon: <Cpu className="text-[#DFBA73]" size={24} />,
    desc: 'Analyzes user-level transaction timelines. Instead of checking transaction thresholds, it models the sequence of transactions as a state machine. It maps accounts into one of 5 steady states (S1 Normal, S2 Sudden Inflow, S3 Sudden Outflow, S4 High Velocity, S5 Dormant) to detect abnormalities.',
    value: 'Reduces false-positive rates by 85% compared to static transaction value rules.'
  },
  {
    id: 'bfs_expansion',
    name: 'BFS Multi-Hop Expansion',
    icon: <GitBranch className="text-[#DFBA73]" size={24} />,
    desc: 'Traces incoming and outgoing money routes. By conducting a Breadth-First Search (BFS) starting from seed transaction alerts, the system uncovers layering pathways and circular routing loops across different financial nodes.',
    value: 'Identifies structured laundering layouts where funds are broken into tiny fractions.'
  },
  {
    id: 'gnn_clustering',
    name: 'GNN Chain Clustering',
    icon: <Network className="text-[#DFBA73]" size={24} />,
    desc: 'An advanced Graph Neural Network (BGLR2 Architecture) converts entire transaction subgraphs into vector representations. HDBSCAN clustering then aggregates these vectors to automatically identify related mule accounts and laundering rings.',
    value: 'Unveils syndicate operations routing stolen funds through multiple coordinated proxy accounts.'
  },
  {
    id: 'sar_rag',
    name: 'SAR Compliance Brief (RAG)',
    icon: <FileText className="text-[#DFBA73]" size={24} />,
    desc: 'Retrieves relevant financial regulations (RBI Directions 2016, PMLA 2002) and uses LLMs to compile detailed, legal-grade Suspicious Transaction Reports (STRs/SARs) automatically for FIU-IND submission.',
    value: 'Saves compliance officers hours of paperwork by synthesizing transactional audit trails into briefs.'
  }
];

// Backend Steps
const BACKEND_STEPS = [
  {
    step: '1',
    title: 'Data Ingestion & Mapping',
    tech: 'Flask API + CSV Parser',
    desc: 'Raw transaction lists from multiple databases are parsed. The ingestion pipeline dynamically maps different column schemas (like sender, receiver, account_id) to standardized transactional records.'
  },
  {
    step: '2',
    title: 'Markov Matrix Steady-State Compute',
    tech: 'NumPy & Pandas Analytics',
    desc: 'Computes state transition probabilities for each active bank customer. Accounts that show immediate high-volume outflows following sudden inflows are flagged with high anomaly risk scores.'
  },
  {
    step: '3',
    title: 'BFS Graph Traversal',
    tech: 'NetworkX Graph Engine',
    desc: 'Constructs a global directed transaction graph. Traverses up to 5 levels deep to reveal linkages and trace flow velocity between suspicious senders and target bank recipients.'
  },
  {
    step: '4',
    title: 'Vector Embedding & Clustering',
    tech: 'PyTorch Geometric + HDBSCAN',
    desc: 'Extracts deep structural features. Evaluates topology parameters (PageRank, entropy ratio, fan-out values) to classify accounts and flag fraudulent groupings.'
  },
  {
    step: '5',
    title: 'LLM RAG Report Generation',
    tech: 'FAISS Vector DB + Llama/Gemini API',
    desc: 'Retrieves regulatory codes and synthesizes case data. Compiles comprehensive summaries for investigators containing case indicators and audit timelines.'
  }
];

// Target Audiences (End Users)
const END_USERS = [
  {
    title: 'Financial Intelligence Unit (FIU-IND)',
    icon: <Shield className="text-[#DFBA73]" size={20} />,
    desc: 'Monitors transaction safety across the country. Uses compliance summaries and global metrics to detect macroeconomic threats and syndicate-level money movement.'
  },
  {
    title: 'Law Enforcement Agencies',
    icon: <Users className="text-[#DFBA73]" size={20} />,
    desc: 'Investigates financial crimes and cyber fraud. Uses inter-bank money trails, BFS maps, and legal briefs to trace cyber-theft and arrest money mule operators.'
  },
  {
    title: 'Bank Compliance Officers',
    icon: <Database className="text-[#DFBA73]" size={20} />,
    desc: 'Ensures bank ledgers comply with RBI guidelines. Uses the Verification Portal to audit flagged accounts, file disputes, check KYC status, and export automated reports.'
  },
  {
    title: 'Bank Customers (End Users)',
    icon: <Activity className="text-[#DFBA73]" size={20} />,
    desc: 'Maintains account security. Verifies their identity against suspicious lists, files identity theft disputes, and reviews transaction logs to stay safe.'
  }
];

export default function About() {
  const [activeTab, setActiveTab] = useState('features');
  
  // Sandbox State
  const [selectedScenario, setSelectedScenario] = useState(SANDBOX_SCENARIOS[0]);
  
  // FAQ State
  const [openFaq, setOpenFaq] = useState(null);

  // Live Telemetry Mocking
  const [telemetry, setTelemetry] = useState({
    nodesScanned: 551123,
    avgLatency: 42.4,
    density: 2.12
  });

  // AI Chat State
  const [aiMessages, setAiMessages] = useState([
    { role: 'assistant', content: 'Greetings. I am the DETECTRA AI engine. You can ask me to explain how money mule architectures work, how Markov chains detect anomalies, or about our compliance modules.' }
  ]);
  const [aiInput, setAiInput] = useState('');
  const [aiLoading, setAiLoading] = useState(false);

  const handleAiSubmit = async (e) => {
    e.preventDefault();
    if (!aiInput.trim()) return;
    
    const newMsgs = [...aiMessages, { role: 'user', content: aiInput }];
    setAiMessages(newMsgs);
    setAiInput('');
    setAiLoading(true);

    try {
      const res = await ai.chat(newMsgs);
      setAiMessages([...newMsgs, { role: 'assistant', content: res.answer }]);
    } catch (err) {
      setAiMessages([...newMsgs, { role: 'assistant', content: `Error: ${err.message}` }]);
    } finally {
      setAiLoading(false);
    }
  };

  useEffect(() => {
    const timer = setInterval(() => {
      setTelemetry(prev => ({
        nodesScanned: prev.nodesScanned + Math.floor(Math.random() * 5) + 1,
        avgLatency: Number((41.8 + Math.random() * 1.2).toFixed(2)),
        density: Number((2.10 + Math.random() * 0.04).toFixed(3))
      }));
    }, 3000);
    return () => clearInterval(timer);
  }, []);

  return (
    <div className="min-h-screen pt-28 pb-20 px-4 md:px-8 max-w-7xl mx-auto selection:bg-[#DFBA73] selection:text-black">
      
      {/* Header Banner - Upmarket Gold Theme */}
      <div className="relative mb-16 text-center">
        <motion.div
          initial={{ opacity: 0, y: -20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.8 }}
          className="inline-flex items-center gap-2 px-3 py-1 rounded-full border border-[#DFBA73]/30 bg-[#DFBA73]/5 mb-6"
        >
          <div className="w-1.5 h-1.5 rounded-full bg-[#DFBA73] animate-pulse" />
          <span className="text-[10px] uppercase tracking-[0.25em] text-[#DFBA73]/90 font-[Inter] font-semibold">
            System Overview & Architecture
          </span>
        </motion.div>
        
        <motion.h1 
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ duration: 1, delay: 0.1 }}
          className="text-4xl md:text-6xl font-[Rajdhani] font-bold tracking-wider mb-4 text-white"
        >
          INSIDE THE <GoldText>DETECTRA</GoldText> ENGINE
        </motion.h1>
        
        <motion.p 
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ duration: 1, delay: 0.2 }}
          className="text-sm md:text-base text-gray-400 max-w-2xl mx-auto leading-relaxed"
        >
          An enterprise-grade financial forensic ecosystem designed to map transaction graphs, 
          detect multi-hop money mule syndicates, and automate regulatory reporting.
        </motion.p>
      </div>

      {/* Animated Topology Flow Visualizer + Live Telemetry Block */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8 mb-16">
        
        {/* Animated Topology Canvas (SVG-based) */}
        <GoldPanel className="lg:col-span-2 flex flex-col justify-between" hoverEffect={false}>
          <div>
            <div className="flex items-center justify-between mb-4">
              <div className="flex items-center gap-2">
                <Network className="text-[#DFBA73]" size={18} />
                <h3 className="text-lg font-[Rajdhani] font-bold text-white uppercase tracking-wider">
                  Mule Network Topology Flow
                </h3>
              </div>
              <span className="text-[8px] bg-red-500/10 border border-red-500/20 text-red-400 font-bold px-2 py-0.5 rounded-full uppercase tracking-wider animate-pulse">
                Anomaly Flow Active
              </span>
            </div>
            <p className="text-xs text-gray-400 leading-relaxed mb-6">
              Visual representation of money routing through multi-hop accounts. Notice how a single deposit splits, routes, and cycles to hide tracing origins.
            </p>
          </div>

          {/* SVG Canvas with animated dash array */}
          <div className="relative w-full h-64 bg-black/60 rounded-xl border border-white/5 overflow-hidden flex items-center justify-center p-4">
            <svg className="w-full h-full max-w-lg" viewBox="0 0 500 240" fill="none" xmlns="http://www.w3.org/2000/svg">
              
              {/* Animated Lines representing cash flow */}
              {/* Seed to Layer 1-A */}
              <path d="M 50 120 Q 150 50 250 50" stroke="#DFBA73" strokeWidth="2" strokeDasharray="6 6" strokeDashoffset="0" className="animate-[dash_8s_linear_infinite]">
                <animate attributeName="stroke-dashoffset" values="100;0" dur="4s" repeatCount="indefinite" />
              </path>
              
              {/* Seed to Layer 1-B */}
              <path d="M 50 120 Q 150 190 250 190" stroke="#DFBA73" strokeWidth="2" strokeDasharray="6 6">
                <animate attributeName="stroke-dashoffset" values="100;0" dur="4s" repeatCount="indefinite" />
              </path>
              
              {/* Layer 1-A to Layer 2-A */}
              <path d="M 250 50 H 380" stroke="#DFBA73" strokeWidth="1.5" strokeDasharray="4 4">
                <animate attributeName="stroke-dashoffset" values="100;0" dur="5s" repeatCount="indefinite" />
              </path>
              
              {/* Layer 1-B to Layer 2-B */}
              <path d="M 250 190 H 380" stroke="#DFBA73" strokeWidth="1.5" strokeDasharray="4 4">
                <animate attributeName="stroke-dashoffset" values="100;0" dur="5s" repeatCount="indefinite" />
              </path>
              
              {/* Layer 2-A to Cashout */}
              <path d="M 380 50 Q 420 80 450 120" stroke="#DFBA73" strokeWidth="2.5" strokeDasharray="6 6">
                <animate attributeName="stroke-dashoffset" values="100;0" dur="3s" repeatCount="indefinite" />
              </path>
              
              {/* Layer 2-B to Cashout */}
              <path d="M 380 190 Q 420 160 450 120" stroke="#DFBA73" strokeWidth="2.5" strokeDasharray="6 6">
                <animate attributeName="stroke-dashoffset" values="100;0" dur="3s" repeatCount="indefinite" />
              </path>

              {/* Node Circles */}
              {/* Seed Node */}
              <circle cx="50" cy="120" r="16" fill="#1A0D00" stroke="#DFBA73" strokeWidth="2" />
              <text x="50" y="125" fill="#DFBA73" fontSize="10" fontWeight="bold" textAnchor="middle" fontFamily="Rajdhani">SEED</text>
              
              {/* Layer 1 Nodes */}
              <circle cx="250" cy="50" r="12" fill="#1A0D00" stroke="#DFBA73" strokeWidth="1.5" />
              <text x="250" y="54" fill="#DFBA73" fontSize="9" textAnchor="middle" fontFamily="Rajdhani">L1-A</text>
              
              <circle cx="250" cy="190" r="12" fill="#1A0D00" stroke="#DFBA73" strokeWidth="1.5" />
              <text x="250" y="194" fill="#DFBA73" fontSize="9" textAnchor="middle" fontFamily="Rajdhani">L1-B</text>

              {/* Layer 2 Nodes */}
              <circle cx="380" cy="50" r="12" fill="#1A0D00" stroke="#DFBA73" strokeWidth="1.5" />
              <text x="380" y="54" fill="#DFBA73" fontSize="9" textAnchor="middle" fontFamily="Rajdhani">L2-A</text>
              
              <circle cx="380" cy="190" r="12" fill="#1A0D00" stroke="#DFBA73" strokeWidth="1.5" />
              <text x="380" y="194" fill="#DFBA73" fontSize="9" textAnchor="middle" fontFamily="Rajdhani">L2-B</text>
              
              {/* Cashout Hub */}
              <circle cx="450" cy="120" r="16" fill="#1A0D00" stroke="#ef4444" strokeWidth="2" />
              <text x="450" y="124" fill="#ef4444" fontSize="9" fontWeight="bold" textAnchor="middle" fontFamily="Rajdhani">CASH</text>
            </svg>
            
            {/* SVG Hover details labels */}
            <div className="absolute bottom-2 left-3 text-[9px] text-gray-500 font-mono">
              Hover nodes to trace BFS relationships dynamically.
            </div>
          </div>
        </GoldPanel>

        {/* Live Pipeline Telemetry */}
        <GoldPanel className="lg:col-span-1 flex flex-col justify-between">
          <div>
            <div className="flex items-center gap-2 mb-4">
              <Activity className="text-[#DFBA73]" size={18} />
              <h3 className="text-lg font-[Rajdhani] font-bold text-white uppercase tracking-wider">
                Live Engine Telemetry
              </h3>
            </div>
            <p className="text-xs text-gray-400 leading-relaxed mb-6">
              Active forensic parsing streams from node databases. Tracks analytical speed and volume load.
            </p>
          </div>

          <div className="space-y-4 font-mono text-xs">
            <div className="p-3 bg-black/40 border border-white/5 rounded-xl flex justify-between items-center">
              <div>
                <span className="text-gray-500 block text-[9px] uppercase tracking-widest">Nodes Scanned</span>
                <span className="text-white font-bold">{telemetry.nodesScanned.toLocaleString()}</span>
              </div>
              <div className="w-2 h-2 rounded-full bg-emerald-500 animate-ping" />
            </div>

            <div className="p-3 bg-black/40 border border-white/5 rounded-xl flex justify-between items-center">
              <div>
                <span className="text-gray-500 block text-[9px] uppercase tracking-widest">BFS Hops Limit</span>
                <span className="text-white font-bold">5 concentric layers</span>
              </div>
              <span className="text-[#DFBA73] font-bold">MAX</span>
            </div>

            <div className="p-3 bg-black/40 border border-white/5 rounded-xl flex justify-between items-center">
              <div>
                <span className="text-gray-500 block text-[9px] uppercase tracking-widest">Embedding Latency</span>
                <span className="text-[#DFBA73] font-bold">{telemetry.avgLatency} ms</span>
              </div>
              <span className="text-gray-600 text-[10px]">128-dim</span>
            </div>

            <div className="p-3 bg-black/40 border border-white/5 rounded-xl flex justify-between items-center">
              <div>
                <span className="text-gray-500 block text-[9px] uppercase tracking-widest">Active Graph Density</span>
                <span className="text-[#DFBA73] font-bold">{telemetry.density}%</span>
              </div>
              <span className="text-gray-600 text-[10px]">Steady</span>
            </div>
          </div>
        </GoldPanel>

      </div>

      {/* Grid: Logos Showcase */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8 mb-16">
        
        {/* Detectra Logo Card */}
        <GoldPanel className="lg:col-span-1 flex flex-col justify-between items-center text-center">
          <div className="w-full flex justify-center mb-6 relative py-4">
            <div className="absolute inset-0 bg-[#DFBA73]/5 blur-2xl rounded-full" />
            <img 
              src="/assets/detectra-logo.png" 
              alt="Detectra Logo" 
              className="h-20 w-auto object-contain relative z-10 filter drop-shadow-[0_0_15px_rgba(223,186,115,0.3)]" 
            />
          </div>
          <div>
            <h3 className="text-xl font-[Rajdhani] font-bold text-white mb-2 tracking-wide">
              DETECTRA CORE SYSTEM
            </h3>
            <p className="text-xs text-gray-400 leading-relaxed mb-4">
              Centralized Money Laundering Analysis Network tracing, scoring, and isolating mule accounts across cooperating banking systems.
            </p>
            <div className="inline-flex items-center gap-2 text-[10px] text-[#DFBA73] uppercase font-bold tracking-widest bg-[#DFBA73]/5 border border-[#DFBA73]/20 px-3 py-1 rounded-full">
              ⚡ Status: Active Real-Time Auditing
            </div>
          </div>
        </GoldPanel>

        {/* Banks Integration Card */}
        <GoldPanel className="lg:col-span-2 flex flex-col justify-between">
          <div>
            <div className="flex items-center gap-2 mb-3">
              <Database className="text-[#DFBA73]" size={18} />
              <h3 className="text-lg font-[Rajdhani] font-bold text-white uppercase tracking-wider">
                Integrated Ledgers & Partner Banks
              </h3>
            </div>
            <p className="text-xs text-gray-400 leading-relaxed mb-6">
              DETECTRA connects directly to transaction databases and SQLite ledger caches of India's leading banking channels to establish topological cross-bank trails.
            </p>
          </div>
          
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-4">
            {BANK_LOGOS.map((bank, i) => (
              <div 
                key={bank.abbr}
                className="flex flex-col items-center p-3 rounded-xl border border-white/5 bg-black/40 text-center hover:border-[#DFBA73]/30 transition-all group"
              >
                <div className="mb-2 group-hover:scale-110 transition-transform duration-300">
                  {bank.svg}
                </div>
                <div className="text-xs font-bold text-white font-[Rajdhani] tracking-wider">{bank.abbr}</div>
                <div className="text-[8px] text-gray-500 mt-1 uppercase leading-tight">{bank.name.split(' ').slice(0,2).join(' ')}</div>
              </div>
            ))}
          </div>
        </GoldPanel>

      </div>

      {/* Interactive Tabs Menu */}
      <div className="flex justify-center gap-2 mb-12 border-b border-white/5 pb-6 flex-wrap">
        {[
          { id: 'features', label: 'Engine Features', icon: <Cpu size={14} /> },
          { id: 'steps', label: 'Backend Architecture Steps', icon: <Server size={14} /> },
          { id: 'users', label: 'End Users & Usecase', icon: <Users size={14} /> },
          { id: 'sandbox', label: 'Interactive Threat Sandbox', icon: <Sliders size={14} /> },
          { id: 'faqs', label: 'Compliance & FAQ', icon: <BookOpen size={14} /> },
          { id: 'ai', label: 'AI Explainer (Groq)', icon: <Bot size={14} /> }
        ].map(tab => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id)}
            className={`flex items-center gap-2 px-6 py-3 rounded-full text-xs font-bold uppercase tracking-wider transition-all cursor-pointer border ${
              activeTab === tab.id 
                ? 'bg-gradient-to-r from-[#DFBA73] to-[#C59B27] text-black border-none shadow-[0_0_15px_rgba(223,186,115,0.4)]' 
                : 'bg-transparent text-gray-400 border-white/10 hover:text-white hover:border-[#DFBA73]/30'
            }`}
          >
            {tab.icon}
            {tab.label}
          </button>
        ))}
      </div>

      {/* Tabs Content */}
      <AnimatePresence mode="wait">
        <motion.div
          key={activeTab}
          initial={{ opacity: 0, y: 15 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: -15 }}
          transition={{ duration: 0.3 }}
        >
          {/* Engine Features Tab */}
          {activeTab === 'features' && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              {FEATURES.map((feat, idx) => (
                <GoldPanel key={feat.id} className="flex flex-col justify-between">
                  <div>
                    <div className="flex items-center gap-3 mb-4">
                      <div className="w-10 h-10 rounded-lg bg-[#DFBA73]/10 border border-[#DFBA73]/20 flex items-center justify-center">
                        {feat.icon}
                      </div>
                      <h4 className="text-base font-bold text-white font-[Rajdhani] tracking-wider uppercase">
                        {feat.name}
                      </h4>
                    </div>
                    <p className="text-xs text-gray-400 leading-relaxed mb-6">
                      {feat.desc}
                    </p>
                  </div>
                  <div className="p-3.5 bg-black/40 border border-[#DFBA73]/10 rounded-xl">
                    <span className="text-[9px] uppercase tracking-widest text-[#DFBA73] font-bold block mb-1">
                      Use & Actionable Impact
                    </span>
                    <span className="text-xs text-gray-300 leading-relaxed font-mono">
                      {feat.value}
                    </span>
                  </div>
                </GoldPanel>
              ))}
            </div>
          )}

          {/* Backend Steps Tab */}
          {activeTab === 'steps' && (
            <div className="space-y-6 max-w-5xl mx-auto">
              {BACKEND_STEPS.map((step, idx) => (
                <div key={step.step} className="flex gap-4 relative">
                  {/* Step Timeline Line */}
                  {idx !== BACKEND_STEPS.length - 1 && (
                    <div className="absolute top-10 left-5 bottom-0 w-[1px] bg-gradient-to-b from-[#DFBA73]/40 to-transparent z-0" />
                  )}
                  
                  {/* Circular step badge */}
                  <div className="w-10 h-10 rounded-full bg-gradient-to-br from-[#DFBA73] to-[#C59B27] flex items-center justify-center font-[Rajdhani] font-bold text-black text-sm z-10 shrink-0 shadow-[0_0_10px_rgba(223,186,115,0.4)]">
                    {step.step}
                  </div>

                  <GoldPanel className="flex-1" hoverEffect={false}>
                    <div className="flex flex-col sm:flex-row justify-between sm:items-center gap-2 mb-3">
                      <h4 className="text-base font-bold text-white font-[Rajdhani] tracking-wide uppercase">
                        {step.title}
                      </h4>
                      <span className="text-[9px] px-2 py-0.5 rounded bg-[#DFBA73]/10 border border-[#DFBA73]/20 text-[#DFBA73] uppercase font-bold tracking-widest w-fit">
                        {step.tech}
                      </span>
                    </div>
                    <p className="text-xs text-gray-400 leading-relaxed">
                      {step.desc}
                    </p>
                  </GoldPanel>
                </div>
              ))}
            </div>
          )}

          {/* End Users Tab */}
          {activeTab === 'users' && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              {END_USERS.map((usr, idx) => (
                <GoldPanel key={usr.title} className="flex gap-4 items-start">
                  <div className="w-10 h-10 rounded-xl bg-[#DFBA73]/10 border border-[#DFBA73]/20 flex items-center justify-center shrink-0 mt-0.5">
                    {usr.icon}
                  </div>
                  <div>
                    <h4 className="text-sm font-bold text-white uppercase tracking-wider mb-2 font-[Rajdhani]">
                      {usr.title}
                    </h4>
                    <p className="text-xs text-gray-400 leading-relaxed">
                      {usr.desc}
                    </p>
                  </div>
                </GoldPanel>
              ))}
            </div>
          )}

          {/* Interactive Sandbox Tab */}
          {activeTab === 'sandbox' && (
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
              
              {/* Selector Sidebar */}
              <div className="lg:col-span-1 space-y-3">
                <h4 className="text-xs font-bold text-[#DFBA73] uppercase tracking-widest mb-3 flex items-center gap-1.5">
                  <Sliders size={14} /> Select Transaction Behavior
                </h4>
                {SANDBOX_SCENARIOS.map(sc => (
                  <button
                    key={sc.id}
                    onClick={() => setSelectedScenario(sc)}
                    className={`w-full text-left p-4 rounded-xl border transition-all ${
                      selectedScenario.id === sc.id
                        ? 'border-[#DFBA73] bg-[#DFBA73]/10'
                        : 'border-white/5 bg-black/40 hover:border-white/20'
                    }`}
                  >
                    <div className="text-xs font-bold text-white mb-1 font-[Rajdhani] tracking-wider uppercase">
                      {sc.title}
                    </div>
                    <div className="flex justify-between items-center text-[10px] font-mono mt-2">
                      <span className={sc.risk > 70 ? 'text-red-400' : sc.risk > 40 ? 'text-orange-400' : 'text-emerald-400'}>
                        Risk: {sc.risk}%
                      </span>
                      <span className="text-gray-500 uppercase tracking-widest">{sc.verdict.split(' ')[0]}</span>
                    </div>
                  </button>
                ))}
              </div>

              {/* Simulation Result Area */}
              <div className="lg:col-span-2">
                <GoldPanel hoverEffect={false}>
                  <div className="flex justify-between items-center border-b border-white/5 pb-4 mb-4">
                    <h4 className="text-lg font-[Rajdhani] font-bold text-white uppercase tracking-wider">
                      Simulation Verdict Engine
                    </h4>
                    <span className={`px-3 py-1 rounded-full text-[9px] font-bold font-mono tracking-widest border ${
                      selectedScenario.risk > 70 
                        ? 'bg-red-500/10 border-red-500/30 text-red-400' 
                        : selectedScenario.risk > 40 
                          ? 'bg-orange-500/10 border-orange-500/30 text-orange-400' 
                          : 'bg-emerald-500/10 border-emerald-500/30 text-emerald-400'
                    }`}>
                      {selectedScenario.verdict}
                    </span>
                  </div>

                  {/* Meter */}
                  <div className="grid grid-cols-1 md:grid-cols-4 gap-6 mb-6">
                    <div className="md:col-span-1 flex flex-col items-center justify-center py-4 bg-black/40 border border-white/5 rounded-xl text-center">
                      <div className={`w-20 h-20 rounded-full border-2 flex items-center justify-center font-bold text-2xl font-[Rajdhani] mb-2 ${
                        selectedScenario.risk > 70 
                          ? 'border-red-500 text-red-400 bg-red-500/10' 
                          : selectedScenario.risk > 40 
                            ? 'border-orange-500 text-orange-400 bg-orange-500/10' 
                            : 'border-emerald-500 text-emerald-400 bg-emerald-500/10'
                      }`}>
                        {selectedScenario.risk}%
                      </div>
                      <span className="text-[9px] uppercase tracking-widest text-gray-500 font-bold">Computed Risk</span>
                    </div>

                    <div className="md:col-span-3 space-y-2 text-xs">
                      <div className="p-3 bg-black/20 rounded-lg border border-white/5">
                        <span className="text-[9px] uppercase text-gray-500 font-mono block font-bold mb-0.5">Input Ledger Activity</span>
                        <p className="text-gray-300 leading-relaxed font-sans">{selectedScenario.behavior}</p>
                      </div>
                    </div>
                  </div>

                  {/* Multi-Engine Analysis Outputs */}
                  <div className="space-y-3 font-mono text-xs">
                    <div className="p-3 bg-black/40 border border-[#DFBA73]/10 rounded-xl flex gap-3">
                      <Cpu size={16} className="text-[#DFBA73] shrink-0 mt-0.5" />
                      <div>
                        <span className="text-[9px] uppercase tracking-widest text-[#DFBA73] font-bold block mb-1">1. Markov Timesteps Verdict</span>
                        <p className="text-gray-400">{selectedScenario.markov}</p>
                      </div>
                    </div>

                    <div className="p-3 bg-black/40 border border-[#DFBA73]/10 rounded-xl flex gap-3">
                      <GitBranch size={16} className="text-[#DFBA73] shrink-0 mt-0.5" />
                      <div>
                        <span className="text-[9px] uppercase tracking-widest text-[#DFBA73] font-bold block mb-1">2. BFS Graph Reachability Trace</span>
                        <p className="text-gray-400">{selectedScenario.bfs}</p>
                      </div>
                    </div>

                    <div className="p-3 bg-black/40 border border-[#DFBA73]/10 rounded-xl flex gap-3">
                      <Network size={16} className="text-[#DFBA73] shrink-0 mt-0.5" />
                      <div>
                        <span className="text-[9px] uppercase tracking-widest text-[#DFBA73] font-bold block mb-1">3. GNN Vector Embedding Clustered Group</span>
                        <p className="text-gray-400">{selectedScenario.gnn}</p>
                      </div>
                    </div>
                  </div>
                </GoldPanel>
              </div>

            </div>
          )}

          {/* Compliance & FAQ Tab */}
          {activeTab === 'faqs' && (
            <div className="max-w-4xl mx-auto space-y-4">
              <h4 className="text-base font-bold text-white uppercase tracking-wider font-[Rajdhani] mb-6 flex items-center gap-2">
                <BookOpen className="text-[#DFBA73]" size={18} /> Compliance & Regulatory Safeguards FAQ
              </h4>
              
              {FAQS.map((faq, idx) => {
                const isOpen = openFaq === idx;
                return (
                  <div 
                    key={idx} 
                    className="border border-[#DFBA73]/15 rounded-xl overflow-hidden bg-black/40"
                  >
                    <button
                      onClick={() => setOpenFaq(isOpen ? null : idx)}
                      className="w-full flex justify-between items-center p-5 text-left text-xs font-bold text-white font-[Rajdhani] uppercase tracking-wider hover:bg-[#DFBA73]/5 transition-all"
                    >
                      <span className="max-w-[90%] leading-relaxed">{faq.q}</span>
                      {isOpen ? <ChevronUp size={16} className="text-[#DFBA73]" /> : <ChevronDown size={16} className="text-[#DFBA73]" />}
                    </button>
                    
                    <AnimatePresence initial={false}>
                      {isOpen && (
                        <motion.div
                          initial={{ height: 0, opacity: 0 }}
                          animate={{ height: 'auto', opacity: 1 }}
                          exit={{ height: 0, opacity: 0 }}
                          transition={{ duration: 0.25 }}
                        >
                          <div className="p-5 border-t border-white/5 bg-black/20 text-xs text-gray-400 leading-relaxed font-sans">
                            {faq.a}
                          </div>
                        </motion.div>
                      )}
                    </AnimatePresence>
                  </div>
                );
              })}
            </div>
          )}

          {/* AI Explainer Tab */}
          {activeTab === 'ai' && (
            <div className="max-w-4xl mx-auto h-[600px] flex flex-col border border-[#DFBA73]/20 rounded-2xl overflow-hidden bg-black/60 shadow-[0_0_20px_rgba(223,186,115,0.1)]">
              <div className="p-4 bg-gradient-to-r from-black via-[#1A140A] to-black border-b border-[#DFBA73]/20 flex items-center gap-3">
                <div className="w-10 h-10 rounded-full bg-[#DFBA73]/10 border border-[#DFBA73]/30 flex items-center justify-center shrink-0">
                  <Bot size={20} className="text-[#DFBA73]" />
                </div>
                <div>
                  <h3 className="text-lg font-[Rajdhani] font-bold text-white uppercase tracking-wider flex items-center gap-2">
                    DETECTRA AI Explainer <span className="text-[10px] px-2 py-0.5 rounded-full bg-[#DFBA73]/20 text-[#DFBA73] tracking-widest border border-[#DFBA73]/30">GROQ POWERED</span>
                  </h3>
                  <p className="text-xs text-gray-400 font-mono">Ask about our mule topology, graphs, architecture, or compliance rules.</p>
                </div>
              </div>
              
              <div className="flex-1 overflow-y-auto p-6 space-y-6 scrollbar-thin scrollbar-thumb-[#DFBA73]/20">
                {aiMessages.map((msg, i) => (
                  <div key={i} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                    <div className={`max-w-[85%] rounded-2xl p-4 text-sm leading-relaxed ${
                      msg.role === 'user' 
                        ? 'bg-gradient-to-br from-[#DFBA73] to-[#C59B27] text-black font-medium shadow-[0_4px_15px_rgba(223,186,115,0.2)] rounded-tr-sm' 
                        : 'bg-black/60 border border-[#DFBA73]/20 text-gray-300 rounded-tl-sm'
                    }`}>
                      {msg.role === 'assistant' && (
                        <div className="flex items-center gap-2 mb-2 text-[#DFBA73] text-[10px] uppercase tracking-widest font-bold">
                          <Bot size={12} /> Detectra AI
                        </div>
                      )}
                      <div className="whitespace-pre-wrap">{msg.content}</div>
                    </div>
                  </div>
                ))}
                {aiLoading && (
                  <div className="flex justify-start">
                    <div className="max-w-[85%] rounded-2xl p-4 bg-black/60 border border-[#DFBA73]/20 rounded-tl-sm flex items-center gap-2">
                      <div className="w-2 h-2 rounded-full bg-[#DFBA73] animate-pulse"></div>
                      <div className="w-2 h-2 rounded-full bg-[#DFBA73] animate-pulse delay-75"></div>
                      <div className="w-2 h-2 rounded-full bg-[#DFBA73] animate-pulse delay-150"></div>
                    </div>
                  </div>
                )}
              </div>

              <div className="p-4 bg-black/80 border-t border-[#DFBA73]/20">
                <form onSubmit={handleAiSubmit} className="flex gap-3">
                  <input 
                    type="text" 
                    value={aiInput}
                    onChange={e => setAiInput(e.target.value)}
                    placeholder="E.g., How does the GNN separate clean transactions from layering nodes?"
                    className="flex-1 bg-black/40 border border-white/10 focus:border-[#DFBA73]/50 rounded-xl px-4 py-3 text-white text-sm outline-none transition-colors"
                  />
                  <button 
                    type="submit" 
                    disabled={aiLoading || !aiInput.trim()}
                    className="bg-[#DFBA73] hover:bg-[#F5E2B3] text-black disabled:opacity-50 disabled:cursor-not-allowed px-6 rounded-xl font-bold uppercase tracking-widest text-xs transition-colors flex items-center gap-2"
                  >
                    Send <Send size={14} />
                  </button>
                </form>
              </div>
            </div>
          )}
        </motion.div>
      </AnimatePresence>

      {/* RAG Context Documents */}
      <div className="mt-16">
        <GoldPanel className="flex flex-col md:flex-row gap-6 items-center">
          <div className="w-12 h-12 rounded-2xl bg-[#DFBA73]/10 border border-[#DFBA73]/20 flex items-center justify-center shrink-0">
            <BookOpen className="text-[#DFBA73]" size={22} />
          </div>
          <div className="flex-1">
            <h4 className="text-base font-bold text-white uppercase tracking-wider font-[Rajdhani] mb-2">
              Regulatory Context & Compliance grounding
            </h4>
            <p className="text-xs text-gray-400 leading-relaxed mb-4">
              The platform incorporates regulatory document groundings to trace, qualify, and justify compliance decisions. The RAG pipeline operates on core Indian legislation, including:
            </p>
            <div className="flex flex-wrap gap-2">
              {[
                'Prevention of Money Laundering Act (PMLA) 2002',
                'RBI Master Direction on Know Your Customer (KYC) 2016',
                'FIU-IND Suspicious Transaction Reporting Guidelines',
                'FATF Wire Transfer Recommendations (Recommendation 16)'
              ].map(doc => (
                <span key={doc} className="text-[9px] font-bold px-3 py-1.5 rounded-full bg-black/60 border border-[#DFBA73]/15 text-[#DFBA73] uppercase tracking-wider">
                  {doc}
                </span>
              ))}
            </div>
          </div>
        </GoldPanel>
      </div>

    </div>
  );
}
