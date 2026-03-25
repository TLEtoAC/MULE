import { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  ArrowLeft, Network, Brain, ShieldAlert, TrendingUp, TrendingDown,
  Activity, AlertTriangle, CheckCircle, Clock, Copy, ExternalLink, User, CreditCard
} from 'lucide-react';
import {
  AreaChart, Area, BarChart, Bar, XAxis, YAxis, Tooltip,
  ResponsiveContainer, CartesianGrid, LineChart, Line, PieChart, Pie, Cell
} from 'recharts';
import api from '../api';

const CustomTooltip = ({ active, payload, label }) => {
  if (!active || !payload?.length) return null;
  return (
    <div style={{ background: 'rgba(10,10,20,0.95)', border: '1px solid var(--border)', borderRadius: 10, padding: '10px 14px', fontSize: 12 }}>
      <div style={{ color: 'var(--text-secondary)', marginBottom: 4 }}>{label}</div>
      {payload.map((p, i) => (
        <div key={i} style={{ color: p.color, fontWeight: 600 }}>₹{(p.value || 0).toLocaleString('en-IN')}</div>
      ))}
    </div>
  );
};

function InfoRow({ label, value, mono }) {
  return (
    <div className="metric-row">
      <span style={{ fontSize: 12, color: 'var(--text-secondary)' }}>{label}</span>
      <span style={{ fontSize: 13, fontWeight: 600, fontFamily: mono ? 'monospace' : undefined }}>{value}</span>
    </div>
  );
}

export default function AccountProfile() {
  const { accountId } = useParams();
  const navigate = useNavigate();
  const [data, setData] = useState(null);
  const [aiSummary, setAiSummary] = useState('');
  const [aiExplanation, setAiExplanation] = useState('');
  const [summaryLoading, setSummaryLoading] = useState(false);
  const [explainLoading, setExplainLoading] = useState(false);
  const [activeTab, setActiveTab] = useState('overview');
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    api.get(`/accounts/${accountId}/360`).then(r => setData(r.data)).catch(() => navigate('/app/accounts'));
  }, [accountId]);

  const generateSummary = async () => {
    setSummaryLoading(true);
    try { const { data: d } = await api.post('/ai/case-summary', { account_id: accountId }); setAiSummary(d.summary); }
    catch { setAiSummary('Failed to generate.'); } finally { setSummaryLoading(false); }
  };

  const explainRisk = async () => {
    setExplainLoading(true);
    try { const { data: d } = await api.post('/ai/explain-risk', { account_id: accountId }); setAiExplanation(d.explanation); }
    catch { setAiExplanation('Failed to generate.'); } finally { setExplainLoading(false); }
  };

  const copyId = () => {
    navigator.clipboard.writeText(accountId);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  if (!data) return (
    <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', height: 400, gap: 16 }}>
      <div style={{ width: 40, height: 40, border: '3px solid var(--accent)', borderTopColor: 'transparent', borderRadius: '50%', animation: 'spin-slow 0.8s linear infinite' }} />
      <div style={{ color: 'var(--text-secondary)', fontSize: 14 }}>Loading 360° profile...</div>
    </div>
  );

  const { account, risk, transactions, alerts, cases, counterparties } = data;

  // Build time-series chart data from transactions
  const txByDay = {};
  (transactions || []).forEach(t => {
    const day = (t.timestamp || '').slice(0, 10);
    if (!day) return;
    if (!txByDay[day]) txByDay[day] = { day, in: 0, out: 0 };
    if (t.direction === 'in') txByDay[day].in += t.amount || 0;
    else txByDay[day].out += t.amount || 0;
  });
  const flowData = Object.values(txByDay).sort((a, b) => a.day.localeCompare(b.day)).slice(-30);

  const cpChartData = (counterparties || []).slice(0, 10).map(c => ({
    name: c.counterparty?.slice(0, 10) || '?',
    amount: Math.round(c.total_amount || 0),
    count: c.tx_count,
  }));

  const riskScore = risk?.risk_score || 0;
  const riskColor = riskScore > 70 ? 'var(--danger)' : riskScore > 40 ? 'var(--warning)' : 'var(--success)';
  const tierBadge = risk?.risk_tier === 'Critical' ? 'critical' : risk?.risk_tier === 'High' ? 'high' : risk?.risk_tier === 'Medium' ? 'medium' : 'low';

  const TABS = ['overview', 'transactions', 'alerts', 'cases', 'ai'];

  return (
    <div>
      {/* Back + Header */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 20 }}>
        <button className="btn btn-ghost btn-sm" onClick={() => navigate('/app/accounts')}>
          <ArrowLeft size={14} /> Back
        </button>
        <div style={{ height: 20, width: 1, background: 'var(--border)' }} />
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <span style={{ fontFamily: 'monospace', fontSize: 14, color: 'var(--accent-light)', fontWeight: 700 }}>{accountId}</span>
          <button className="btn btn-ghost btn-sm" onClick={copyId} style={{ padding: '4px 8px' }}>
            {copied ? <CheckCircle size={12} color="var(--success)" /> : <Copy size={12} />}
          </button>
        </div>
        {risk?.is_mule && (
          <span className="badge badge-critical" style={{ animation: 'glow-pulse 2s ease-in-out infinite' }}>⚠ CONFIRMED MULE</span>
        )}
      </div>

      <div className="page-header" style={{ marginBottom: 20 }}>
        <div>
          <h1>{account?.name || accountId}</h1>
          <div style={{ fontSize: 13, color: 'var(--text-secondary)', marginTop: 4 }}>
            {account?.account_type} · {account?.branch_code} · {account?.customer_id}
          </div>
        </div>
        <div style={{ display: 'flex', gap: 8 }}>
          <button className="btn btn-ghost btn-sm" onClick={() => navigate(`/app/network/${accountId}`)}>
            <Network size={14} /> Network
          </button>
          <button className="btn btn-primary btn-sm" onClick={() => setActiveTab('ai')}>
            <Brain size={14} /> AI Analysis
          </button>
        </div>
      </div>

      {/* Top Stats Row */}
      <div className="grid-4" style={{ marginBottom: 24 }}>
        {[
          { label: 'Risk Score', value: riskScore.toFixed(1), sub: risk?.risk_tier || 'Unknown', color: riskColor, icon: <ShieldAlert size={18} /> },
          { label: 'Transactions', value: (transactions?.length || 0).toLocaleString(), sub: 'last 100 loaded', color: 'var(--accent)', icon: <Activity size={18} /> },
          { label: 'Total Volume', value: `₹${((risk?.total_debit || 0) + (risk?.net_flow || 0)).toLocaleString('en-IN', { maximumFractionDigits: 0 })}`, sub: 'all time', color: 'var(--warning)', icon: <TrendingUp size={18} /> },
          { label: 'Open Alerts', value: (alerts?.filter(a => !a.is_read)?.length || 0).toString(), sub: `${alerts?.length || 0} total`, color: alerts?.some(a => !a.is_read) ? 'var(--danger)' : 'var(--success)', icon: <AlertTriangle size={18} /> },
        ].map((s, i) => (
          <motion.div key={s.label} className="stat-card" initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.08 }}
            style={{ borderTopColor: s.color }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
              <div>
                <div style={{ fontSize: 11, color: 'var(--text-secondary)', fontWeight: 600, textTransform: 'uppercase', letterSpacing: '0.8px', marginBottom: 8 }}>{s.label}</div>
                <div style={{ fontSize: 28, fontWeight: 800, color: s.color, lineHeight: 1 }}>{s.value}</div>
                <div style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 6 }}>{s.sub}</div>
              </div>
              <div style={{ color: s.color, opacity: 0.6 }}>{s.icon}</div>
            </div>
          </motion.div>
        ))}
      </div>

      {/* Tabs */}
      <div style={{ display: 'flex', gap: 4, marginBottom: 20, borderBottom: '1px solid var(--border)', paddingBottom: 0 }}>
        {TABS.map(tab => (
          <button key={tab} onClick={() => setActiveTab(tab)}
            style={{
              background: 'none', border: 'none', cursor: 'pointer', padding: '10px 18px',
              fontSize: 13, fontWeight: activeTab === tab ? 700 : 500,
              color: activeTab === tab ? 'var(--accent-light)' : 'var(--text-secondary)',
              borderBottom: activeTab === tab ? '2px solid var(--accent)' : '2px solid transparent',
              transition: 'all 0.2s', textTransform: 'capitalize',
            }}>
            {tab}
          </button>
        ))}
      </div>

      <AnimatePresence mode="wait">
        {activeTab === 'overview' && (
          <motion.div key="overview" initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}>
            <div className="grid-3" style={{ marginBottom: 20 }}>
              {/* Account Details */}
              <div className="glass-card">
                <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 16 }}>
                  <User size={14} color="var(--accent)" />
                  <span style={{ fontSize: 12, fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.8px', color: 'var(--text-secondary)' }}>Account Details</span>
                </div>
                <InfoRow label="Account ID" value={accountId} mono />
                <InfoRow label="Customer ID" value={account?.customer_id || '—'} mono />
                <InfoRow label="Account Type" value={account?.account_type || '—'} />
                <InfoRow label="Branch Code" value={account?.branch_code || '—'} />
                <InfoRow label="Status" value={account?.account_status || 'active'} />
                <InfoRow label="Balance" value={`₹${(account?.balance_after || 0).toLocaleString('en-IN')}`} />
              </div>

              {/* Risk Profile */}
              <div className="glass-card" style={{ borderColor: risk?.is_mule ? 'rgba(239,68,68,0.3)' : undefined }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 16 }}>
                  <ShieldAlert size={14} color={riskColor} />
                  <span style={{ fontSize: 12, fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.8px', color: 'var(--text-secondary)' }}>Risk Profile</span>
                </div>
                {/* Risk gauge */}
                <div style={{ textAlign: 'center', marginBottom: 16 }}>
                  <div style={{ fontSize: 52, fontWeight: 900, color: riskColor, lineHeight: 1 }}>{riskScore.toFixed(1)}</div>
                  <div style={{ marginTop: 8 }}>
                    <span className={`badge badge-${tierBadge}`} style={{ fontSize: 12 }}>{risk?.risk_tier || 'Unknown'}</span>
                  </div>
                  <div style={{ marginTop: 12, height: 8, background: 'rgba(255,255,255,0.06)', borderRadius: 4, overflow: 'hidden' }}>
                    <motion.div initial={{ width: 0 }} animate={{ width: `${riskScore}%` }} transition={{ duration: 1, ease: 'easeOut' }}
                      style={{ height: '100%', background: `linear-gradient(90deg, var(--success), ${riskColor})`, borderRadius: 4 }} />
                  </div>
                </div>
                <InfoRow label="Primary Reason" value={risk?.primary_reason || '—'} />
                <InfoRow label="Net Flow" value={`₹${(risk?.net_flow || 0).toLocaleString('en-IN')}`} />
                <InfoRow label="Total Debit" value={`₹${(risk?.total_debit || 0).toLocaleString('en-IN')}`} />
              </div>

              {/* Quick Stats */}
              <div className="glass-card">
                <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 16 }}>
                  <CreditCard size={14} color="var(--warning)" />
                  <span style={{ fontSize: 12, fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.8px', color: 'var(--text-secondary)' }}>Activity Summary</span>
                </div>
                <InfoRow label="Total Transactions" value={(transactions?.length || 0).toLocaleString()} />
                <InfoRow label="Inbound Tx" value={(transactions?.filter(t => t.direction === 'in').length || 0).toLocaleString()} />
                <InfoRow label="Outbound Tx" value={(transactions?.filter(t => t.direction === 'out').length || 0).toLocaleString()} />
                <InfoRow label="Open Cases" value={(cases?.filter(c => !['closed','dismissed'].includes(c.status)).length || 0).toString()} />
                <InfoRow label="Total Alerts" value={(alerts?.length || 0).toString()} />
                <InfoRow label="Counterparties" value={(counterparties?.length || 0).toString()} />
              </div>
            </div>

            {/* Flow Chart */}
            {flowData.length > 0 && (
              <motion.div className="glass-card" initial={{ opacity: 0 }} animate={{ opacity: 1 }} style={{ marginBottom: 20 }}>
                <div style={{ fontSize: 13, fontWeight: 700, marginBottom: 16 }}>Transaction Flow (Last 30 Days)</div>
                <ResponsiveContainer width="100%" height={200}>
                  <AreaChart data={flowData}>
                    <defs>
                      <linearGradient id="inGrad" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#10b981" stopOpacity={0.3} />
                        <stop offset="95%" stopColor="#10b981" stopOpacity={0} />
                      </linearGradient>
                      <linearGradient id="outGrad" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#ef4444" stopOpacity={0.3} />
                        <stop offset="95%" stopColor="#ef4444" stopOpacity={0} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.04)" />
                    <XAxis dataKey="day" tick={{ fill: '#7878a0', fontSize: 10 }} tickFormatter={v => v.slice(5)} />
                    <YAxis tick={{ fill: '#7878a0', fontSize: 10 }} tickFormatter={v => `₹${(v/1000).toFixed(0)}k`} />
                    <Tooltip content={<CustomTooltip />} />
                    <Area type="monotone" dataKey="in" stroke="#10b981" fill="url(#inGrad)" strokeWidth={2} name="Inbound" />
                    <Area type="monotone" dataKey="out" stroke="#ef4444" fill="url(#outGrad)" strokeWidth={2} name="Outbound" />
                  </AreaChart>
                </ResponsiveContainer>
              </motion.div>
            )}

            {/* Counterparty Chart */}
            {cpChartData.length > 0 && (
              <motion.div className="glass-card" initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
                <div style={{ fontSize: 13, fontWeight: 700, marginBottom: 16 }}>Top Counterparties by Volume</div>
                <ResponsiveContainer width="100%" height={200}>
                  <BarChart data={cpChartData} layout="vertical">
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.04)" horizontal={false} />
                    <XAxis type="number" tick={{ fill: '#7878a0', fontSize: 10 }} tickFormatter={v => `₹${(v/1000).toFixed(0)}k`} />
                    <YAxis type="category" dataKey="name" tick={{ fill: '#7878a0', fontSize: 10 }} width={80} />
                    <Tooltip content={<CustomTooltip />} />
                    <Bar dataKey="amount" fill="var(--accent)" radius={[0, 4, 4, 0]} name="Volume" />
                  </BarChart>
                </ResponsiveContainer>
              </motion.div>
            )}
          </motion.div>
        )}

        {activeTab === 'transactions' && (
          <motion.div key="transactions" initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}>
            <div className="glass-card" style={{ padding: 0, overflow: 'hidden' }}>
              <div style={{ padding: '16px 20px', borderBottom: '1px solid var(--border)', display: 'flex', justifyContent: 'space-between' }}>
                <span style={{ fontSize: 13, fontWeight: 700 }}>Transactions</span>
                <span style={{ fontSize: 12, color: 'var(--text-secondary)' }}>{transactions?.length || 0} loaded</span>
              </div>
              <table className="data-table">
                <thead><tr><th>#</th><th>Counterparty</th><th>Direction</th><th>Amount</th><th>Balance After</th><th>Timestamp</th><th>Label</th></tr></thead>
                <tbody>
                  {(transactions || []).map((t, i) => (
                    <tr key={i}>
                      <td style={{ color: 'var(--text-muted)', fontSize: 11 }}>{i + 1}</td>
                      <td style={{ fontFamily: 'monospace', fontSize: 12, color: 'var(--accent-light)' }}>{t.counterparty}</td>
                      <td>
                        <span style={{ display: 'flex', alignItems: 'center', gap: 4, fontSize: 12, fontWeight: 600, color: t.direction === 'in' ? 'var(--success)' : 'var(--danger)' }}>
                          {t.direction === 'in' ? <TrendingDown size={12} /> : <TrendingUp size={12} />}
                          {t.direction?.toUpperCase()}
                        </span>
                      </td>
                      <td style={{ fontWeight: 700, color: t.direction === 'in' ? 'var(--success)' : 'var(--danger)' }}>
                        {t.direction === 'in' ? '+' : '-'}₹{(t.amount || 0).toLocaleString('en-IN')}
                      </td>
                      <td style={{ fontSize: 12, color: 'var(--text-secondary)' }}>₹{(t.balance_after || 0).toLocaleString('en-IN')}</td>
                      <td style={{ fontSize: 11, color: 'var(--text-muted)' }}>{t.timestamp?.replace('T', ' ').slice(0, 19)}</td>
                      <td>{t.label === 'mule' ? <span className="badge badge-critical">mule</span> : <span style={{ color: 'var(--text-muted)', fontSize: 11 }}>{t.label || 'normal'}</span>}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </motion.div>
        )}

        {activeTab === 'alerts' && (
          <motion.div key="alerts" initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              {(alerts || []).length === 0 ? (
                <div className="glass-card"><div className="empty-state"><CheckCircle size={32} /><p>No alerts for this account</p></div></div>
              ) : (alerts || []).map((a, i) => (
                <motion.div key={i} className="glass-card" initial={{ opacity: 0, x: -10 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: i * 0.04 }}
                  style={{ padding: '14px 18px', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <div>
                    <div style={{ display: 'flex', gap: 8, alignItems: 'center', marginBottom: 4 }}>
                      <span className={`badge badge-${a.severity}`}>{a.severity}</span>
                      <span style={{ fontSize: 13, fontWeight: 600 }}>{a.alert_type?.replace(/_/g, ' ')}</span>
                      {!a.is_read && <span style={{ width: 6, height: 6, borderRadius: '50%', background: 'var(--danger)', display: 'inline-block' }} />}
                    </div>
                    <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>₹{(a.risk_magnitude || 0).toLocaleString('en-IN')} · {a.created_at?.slice(0, 10)}</div>
                  </div>
                  <span style={{ fontSize: 11, color: 'var(--text-muted)' }}>{a.is_read ? 'Read' : 'Unread'}</span>
                </motion.div>
              ))}
            </div>
          </motion.div>
        )}

        {activeTab === 'cases' && (
          <motion.div key="cases" initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              {(cases || []).length === 0 ? (
                <div className="glass-card"><div className="empty-state"><CheckCircle size={32} /><p>No cases for this account</p></div></div>
              ) : (cases || []).map((c, i) => (
                <motion.div key={i} className="glass-card" initial={{ opacity: 0, x: -10 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: i * 0.04 }}
                  style={{ padding: '14px 18px' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <div>
                      <div style={{ display: 'flex', gap: 8, alignItems: 'center', marginBottom: 4 }}>
                        <span style={{ fontWeight: 700 }}>Case #{c.case_id}</span>
                        <span className={`badge badge-${c.severity}`}>{c.severity}</span>
                        <span className="tag" style={{ fontSize: 10 }}>{c.status?.replace('_', ' ')}</span>
                      </div>
                      <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>{c.typology || 'No typology'} · ₹{(c.total_amount || 0).toLocaleString('en-IN')}</div>
                    </div>
                    <span style={{ fontSize: 11, color: 'var(--text-muted)' }}>{c.created_at?.slice(0, 10)}</span>
                  </div>
                </motion.div>
              ))}
            </div>
          </motion.div>
        )}

        {activeTab === 'ai' && (
          <motion.div key="ai" initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}>
            <div className="grid-2">
              <div className="glass-card">
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    <Brain size={16} color="var(--accent)" />
                    <span style={{ fontSize: 13, fontWeight: 700 }}>AI SAR Summary</span>
                  </div>
                  <button className="btn btn-primary btn-sm" onClick={generateSummary} disabled={summaryLoading}>
                    {summaryLoading ? (
                      <span style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                        <div style={{ width: 10, height: 10, border: '2px solid white', borderTopColor: 'transparent', borderRadius: '50%', animation: 'spin-slow 0.8s linear infinite' }} />
                        Generating...
                      </span>
                    ) : 'Generate'}
                  </button>
                </div>
                <div style={{ fontSize: 13, color: 'var(--text-secondary)', lineHeight: 1.8, whiteSpace: 'pre-wrap', minHeight: 120 }}>
                  {aiSummary || <span style={{ color: 'var(--text-muted)', fontStyle: 'italic' }}>Click "Generate" for an AI-drafted SAR investigator summary.</span>}
                </div>
              </div>

              <div className="glass-card">
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    <ShieldAlert size={16} color="var(--warning)" />
                    <span style={{ fontSize: 13, fontWeight: 700 }}>Risk Factor Explanation</span>
                  </div>
                  <button className="btn btn-warning btn-sm" onClick={explainRisk} disabled={explainLoading} style={{ color: '#000' }}>
                    {explainLoading ? 'Analyzing...' : 'Explain'}
                  </button>
                </div>
                <div style={{ fontSize: 13, color: 'var(--text-secondary)', lineHeight: 1.8, whiteSpace: 'pre-wrap', minHeight: 120 }}>
                  {aiExplanation || <span style={{ color: 'var(--text-muted)', fontStyle: 'italic' }}>Click "Explain" for an AI narrative of the risk factors driving this score.</span>}
                </div>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
