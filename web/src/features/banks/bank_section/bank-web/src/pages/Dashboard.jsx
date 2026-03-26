import { useState, useEffect, useRef } from 'react';
import { motion } from 'framer-motion';
import {
  TrendingUp, Users, AlertTriangle, Briefcase, Shield,
  Activity, ArrowUpRight, ArrowDownRight, DollarSign,
  Eye, Clock, Zap, BarChart2
} from 'lucide-react';
import {
  PieChart, Pie, Cell, ResponsiveContainer, BarChart, Bar,
  XAxis, YAxis, CartesianGrid, Tooltip, Legend, AreaChart,
  Area, RadialBarChart, RadialBar, LineChart, Line
} from 'recharts';
import api from '../api';

const SEVERITY_COLORS = {
  critical: '#ef4444',
  high: '#f59e0b',
  medium: '#6366f1',
  low: '#10b981'
};

const RADIAN = Math.PI / 180;

// Custom animated counter
function AnimatedNumber({ value, prefix = '', suffix = '', decimals = 0 }) {
  const [display, setDisplay] = useState(0);
  useEffect(() => {
    let start = 0;
    const end = parseFloat(value) || 0;
    if (end === 0) return;
    const duration = 1200;
    const step = end / (duration / 16);
    const timer = setInterval(() => {
      start += step;
      if (start >= end) { setDisplay(end); clearInterval(timer); }
      else setDisplay(start);
    }, 16);
    return () => clearInterval(timer);
  }, [value]);
  return <span>{prefix}{decimals > 0 ? display.toFixed(decimals) : Math.floor(display).toLocaleString('en-IN')}{suffix}</span>;
}

// Custom pie label
const renderCustomLabel = ({ cx, cy, midAngle, innerRadius, outerRadius, percent, name, value }) => {
  if (percent < 0.05) return null;
  const radius = innerRadius + (outerRadius - innerRadius) * 0.5;
  const x = cx + radius * Math.cos(-midAngle * RADIAN);
  const y = cy + radius * Math.sin(-midAngle * RADIAN);
  return (
    <text x={x} y={y} fill="white" textAnchor="middle" dominantBaseline="central" fontSize={11} fontWeight={700}>
      {(percent * 100).toFixed(0)}%
    </text>
  );
};

const CustomTooltip = ({ active, payload, label }) => {
  if (!active || !payload?.length) return null;
  return (
    <div style={{ background: 'rgba(10,10,20,0.95)', border: '1px solid rgba(255,255,255,0.08)', borderRadius: 10, padding: '10px 14px', fontSize: 12 }}>
      {label && <div style={{ color: 'var(--text-secondary)', marginBottom: 6, fontWeight: 600 }}>{label}</div>}
      {payload.map((p, i) => (
        <div key={i} style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 2 }}>
          <div style={{ width: 8, height: 8, borderRadius: '50%', background: p.color || p.fill }} />
          <span style={{ color: 'var(--text-secondary)' }}>{p.name}:</span>
          <span style={{ fontWeight: 700, color: 'var(--text-primary)' }}>{typeof p.value === 'number' ? p.value.toLocaleString('en-IN') : p.value}</span>
        </div>
      ))}
    </div>
  );
};

const cardVariants = {
  hidden: { opacity: 0, y: 24 },
  visible: (i) => ({ opacity: 1, y: 0, transition: { delay: i * 0.08, duration: 0.5, ease: [0.25, 0.46, 0.45, 0.94] } })
};

export default function Dashboard() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  const fetchData = async (isRefresh = false) => {
    if (isRefresh) setRefreshing(true);
    try {
      const r = await api.get('/dashboard');
      setData(r.data);
    } catch (e) { console.error(e); }
    finally { setLoading(false); setRefreshing(false); }
  };

  useEffect(() => { fetchData(); }, []);

  if (loading) return (
    <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', height: '60vh', gap: 16 }}>
      <motion.div animate={{ rotate: 360 }} transition={{ repeat: Infinity, duration: 1, ease: 'linear' }}>
        <Shield size={32} color="var(--accent)" />
      </motion.div>
      <div style={{ color: 'var(--text-secondary)', fontSize: 14 }}>Loading intelligence data...</div>
    </div>
  );
  if (!data) return null;

  const stats = data.stats;
  const sevData = Object.entries(data.severityDistribution || {}).map(([k, v]) => ({
    name: k.charAt(0).toUpperCase() + k.slice(1), value: v, color: SEVERITY_COLORS[k] || '#6366f1'
  })).sort((a, b) => b.value - a.value);

  const totalAlerts = sevData.reduce((s, d) => s + d.value, 0);

  // Radial data for risk gauge
  const radialData = [
    { name: 'Mule Rate', value: stats.totalAccounts > 0 ? Math.round((stats.flaggedMules / stats.totalAccounts) * 100) : 0, fill: '#ef4444' },
    { name: 'Case Rate', value: stats.totalAccounts > 0 ? Math.round((stats.openCases / stats.totalAccounts) * 100 * 10) : 0, fill: '#f59e0b' },
  ];

  const statCards = [
    {
      label: 'Total Accounts', value: stats.totalAccounts, icon: Users,
      variant: '', color: 'var(--accent)', sub: 'Monitored accounts'
    },
    {
      label: 'Flagged Mules', value: stats.flaggedMules, icon: Shield,
      variant: 'danger', color: 'var(--danger)',
      sub: `${stats.totalAccounts > 0 ? ((stats.flaggedMules / stats.totalAccounts) * 100).toFixed(2) : 0}% of total`,
      trend: 'up'
    },
    {
      label: 'Unread Alerts', value: stats.unreadAlerts, icon: AlertTriangle,
      variant: 'warning', color: 'var(--warning)', sub: 'Pending review'
    },
    {
      label: 'Open Cases', value: stats.openCases, icon: Briefcase,
      variant: stats.openCases > 0 ? 'danger' : 'success', color: stats.openCases > 0 ? 'var(--danger)' : 'var(--success)',
      sub: `${stats.totalCases} total cases`
    },
    {
      label: 'Total Transactions', value: stats.totalTransactions, icon: Activity,
      variant: '', color: 'var(--accent)', sub: 'All time'
    },
    {
      label: 'Suspicious Volume', value: null, icon: DollarSign,
      variant: 'danger', color: 'var(--danger)',
      sub: 'Mule-labelled txns',
      customValue: `₹${(stats.suspiciousVolume || 0).toLocaleString('en-IN', { maximumFractionDigits: 0 })}`
    },
  ];

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Intelligence Dashboard</h1>
          <div style={{ fontSize: 12, color: 'var(--text-secondary)', marginTop: 4, display: 'flex', alignItems: 'center', gap: 6 }}>
            <span style={{ width: 7, height: 7, borderRadius: '50%', background: 'var(--success)', display: 'inline-block', animation: 'shimmer 2s infinite' }} />
            Live · {data.bank?.name}
          </div>
        </div>
        <motion.button
          whileHover={{ scale: 1.03 }} whileTap={{ scale: 0.97 }}
          className="btn btn-ghost"
          onClick={() => fetchData(true)}
          style={{ gap: 6 }}
        >
          <motion.span animate={refreshing ? { rotate: 360 } : {}} transition={{ repeat: refreshing ? Infinity : 0, duration: 0.8 }}>
            <Activity size={15} />
          </motion.span>
          Refresh
        </motion.button>
      </div>

      {/* ── Stat Cards ── */}
      <div className="grid-4" style={{ marginBottom: 24, gridTemplateColumns: 'repeat(3, 1fr)' }}>
        {statCards.map((s, i) => (
          <motion.div key={s.label} className={`stat-card ${s.variant}`} custom={i} initial="hidden" animate="visible" variants={cardVariants}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
              <div style={{ flex: 1 }}>
                <div style={{ fontSize: 11, color: 'var(--text-muted)', fontWeight: 600, textTransform: 'uppercase', letterSpacing: '0.6px', marginBottom: 10 }}>{s.label}</div>
                <div style={{ fontSize: 30, fontWeight: 800, lineHeight: 1, color: 'var(--text-primary)' }}>
                  {s.customValue || <AnimatedNumber value={s.value} />}
                </div>
                <div style={{ fontSize: 11, color: 'var(--text-secondary)', marginTop: 8, display: 'flex', alignItems: 'center', gap: 4 }}>
                  {s.trend === 'up' && <ArrowUpRight size={12} color="var(--danger)" />}
                  {s.trend === 'down' && <ArrowDownRight size={12} color="var(--success)" />}
                  {s.sub}
                </div>
              </div>
              <div style={{
                width: 40, height: 40, borderRadius: 12,
                background: `${s.color}18`,
                border: `1px solid ${s.color}25`,
                display: 'flex', alignItems: 'center', justifyContent: 'center'
              }}>
                <s.icon size={20} color={s.color} />
              </div>
            </div>
          </motion.div>
        ))}
      </div>

      {/* ── Charts Row 1 ── */}
      <div className="grid-2" style={{ marginBottom: 20 }}>

        {/* Alert Severity — Enhanced Donut */}
        <motion.div className="glass-card" initial={{ opacity: 0, x: -20 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.3 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 20 }}>
            <div>
              <div style={{ fontSize: 14, fontWeight: 700 }}>Alert Severity Distribution</div>
              <div style={{ fontSize: 11, color: 'var(--text-secondary)', marginTop: 2 }}>{totalAlerts.toLocaleString()} total alerts</div>
            </div>
            <span className="badge badge-info"><Zap size={10} /> Live</span>
          </div>

          {sevData.length > 0 ? (
            <>
              <ResponsiveContainer width="100%" height={200}>
                <PieChart>
                  <Pie
                    data={sevData} cx="50%" cy="50%"
                    innerRadius={58} outerRadius={88}
                    dataKey="value" paddingAngle={3}
                    labelLine={false}
                    label={renderCustomLabel}
                  >
                    {sevData.map((entry, i) => (
                      <Cell key={i} fill={entry.color} stroke={`${entry.color}40`} strokeWidth={2} />
                    ))}
                  </Pie>
                  <Tooltip content={<CustomTooltip />} />
                  {/* Center label */}
                </PieChart>
              </ResponsiveContainer>

              {/* Legend with progress bars */}
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8, marginTop: 8 }}>
                {sevData.map(d => (
                  <div key={d.name}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 4 }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 7, fontSize: 12 }}>
                        <div style={{ width: 10, height: 10, borderRadius: 3, background: d.color }} />
                        <span style={{ color: 'var(--text-secondary)' }}>{d.name}</span>
                      </div>
                      <div style={{ display: 'flex', gap: 10, alignItems: 'center' }}>
                        <span style={{ fontSize: 12, fontWeight: 700 }}>{d.value.toLocaleString()}</span>
                        <span style={{ fontSize: 10, color: 'var(--text-muted)' }}>{totalAlerts > 0 ? ((d.value / totalAlerts) * 100).toFixed(1) : 0}%</span>
                      </div>
                    </div>
                    <div className="progress-bar">
                      <motion.div
                        className="progress-fill"
                        initial={{ width: 0 }}
                        animate={{ width: `${totalAlerts > 0 ? (d.value / totalAlerts) * 100 : 0}%` }}
                        transition={{ delay: 0.5, duration: 1, ease: 'easeOut' }}
                        style={{ background: d.color }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </>
          ) : (
            <div className="empty-state"><AlertTriangle size={32} /><p>No alert data</p></div>
          )}
        </motion.div>

        {/* Risk Tier Breakdown */}
        <motion.div className="glass-card" initial={{ opacity: 0, x: 20 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.35 }}>
          <div style={{ marginBottom: 20 }}>
            <div style={{ fontSize: 14, fontWeight: 700 }}>Mule Detection Overview</div>
            <div style={{ fontSize: 11, color: 'var(--text-secondary)', marginTop: 2 }}>Key risk indicators</div>
          </div>

          {/* Big metric */}
          <div style={{ textAlign: 'center', padding: '16px 0 20px' }}>
            <div style={{ fontSize: 52, fontWeight: 900, color: 'var(--danger)', lineHeight: 1 }}>
              <AnimatedNumber value={stats.flaggedMules} />
            </div>
            <div style={{ fontSize: 13, color: 'var(--text-secondary)', marginTop: 6 }}>Confirmed Mule Accounts</div>
            <div style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 4 }}>
              {stats.totalAccounts > 0 ? ((stats.flaggedMules / stats.totalAccounts) * 100).toFixed(3) : 0}% detection rate
            </div>
          </div>

          <div className="divider" />

          {/* Metrics */}
          {[
            { label: 'Total Accounts Monitored', value: stats.totalAccounts?.toLocaleString(), color: 'var(--accent)' },
            { label: 'Suspicious Transaction Volume', value: `₹${(stats.suspiciousVolume || 0).toLocaleString('en-IN', { maximumFractionDigits: 0 })}`, color: 'var(--danger)' },
            { label: 'Open Investigation Cases', value: stats.openCases?.toLocaleString(), color: 'var(--warning)' },
            { label: 'Total Transactions Analyzed', value: stats.totalTransactions?.toLocaleString(), color: 'var(--success)' },
          ].map((m, i) => (
            <motion.div
              key={m.label}
              className="metric-row"
              initial={{ opacity: 0, x: 10 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: 0.5 + i * 0.08 }}
            >
              <span style={{ fontSize: 12, color: 'var(--text-secondary)' }}>{m.label}</span>
              <span style={{ fontSize: 13, fontWeight: 700, color: m.color }}>{m.value}</span>
            </motion.div>
          ))}
        </motion.div>
      </div>

      {/* ── Charts Row 2 ── */}
      <div className="grid-2" style={{ marginBottom: 20 }}>

        {/* Alert type bar chart */}
        <motion.div className="glass-card" initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.45 }}>
          <div style={{ marginBottom: 16 }}>
            <div style={{ fontSize: 14, fontWeight: 700 }}>Alert Volume by Severity</div>
            <div style={{ fontSize: 11, color: 'var(--text-secondary)', marginTop: 2 }}>Comparative breakdown</div>
          </div>
          <ResponsiveContainer width="100%" height={200}>
            <BarChart data={sevData} barSize={32}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.04)" vertical={false} />
              <XAxis dataKey="name" tick={{ fill: '#7878a0', fontSize: 11 }} axisLine={false} tickLine={false} />
              <YAxis tick={{ fill: '#7878a0', fontSize: 11 }} axisLine={false} tickLine={false} />
              <Tooltip content={<CustomTooltip />} />
              <Bar dataKey="value" name="Alerts" radius={[6, 6, 0, 0]}>
                {sevData.map((entry, i) => (
                  <Cell key={i} fill={entry.color} fillOpacity={0.85} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </motion.div>

        {/* Recent High-Priority Alerts */}
        <motion.div className="glass-card" initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.5 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
            <div>
              <div style={{ fontSize: 14, fontWeight: 700 }}>High Priority Alerts</div>
              <div style={{ fontSize: 11, color: 'var(--text-secondary)', marginTop: 2 }}>Top 10 by risk magnitude</div>
            </div>
            <button className="btn btn-ghost btn-sm" onClick={() => window.location.href = '/app/alerts'}>
              <Eye size={12} /> View all
            </button>
          </div>
          <div style={{ maxHeight: 260, overflowY: 'auto' }}>
            {(data.recentAlerts || []).map((a, i) => (
              <motion.div
                key={a.alert_id}
                initial={{ opacity: 0, x: 10 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ delay: 0.6 + i * 0.04 }}
                style={{
                  padding: '9px 0',
                  borderBottom: '1px solid rgba(255,255,255,0.03)',
                  display: 'flex', justifyContent: 'space-between', alignItems: 'center',
                  gap: 10
                }}
              >
                <div style={{ flex: 1, minWidth: 0 }}>
                  <div style={{ fontSize: 12, fontWeight: 600, fontFamily: 'monospace', color: 'var(--accent-light)' }}>{a.account_id}</div>
                  <div style={{ fontSize: 11, color: 'var(--text-secondary)', marginTop: 2, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{a.message?.slice(0, 55)}</div>
                </div>
                <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-end', gap: 3, flexShrink: 0 }}>
                  <span className={`badge badge-${a.severity}`}>{a.severity}</span>
                  <span style={{ fontSize: 10, color: 'var(--text-muted)' }}>{a.risk_magnitude?.toFixed(0)}</span>
                </div>
              </motion.div>
            ))}
          </div>
        </motion.div>
      </div>

      {/* ── Bottom row ── */}
      <motion.div className="glass-card" initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.6 }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
          <div>
            <div style={{ fontSize: 14, fontWeight: 700 }}>Platform Health</div>
            <div style={{ fontSize: 11, color: 'var(--text-secondary)', marginTop: 2 }}>System status overview</div>
          </div>
          <span className="badge badge-low"><Activity size={10} /> All Systems Operational</span>
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 16 }}>
          {[
            { label: 'Database', status: 'Healthy', color: 'var(--success)', icon: '🗄️' },
            { label: 'ML Pipeline', status: 'Active', color: 'var(--success)', icon: '🤖' },
            { label: 'Alert Engine', status: 'Running', color: 'var(--success)', icon: '⚡' },
            { label: 'AI Assistant', status: 'Check Key', color: 'var(--warning)', icon: '🧠' },
          ].map((s, i) => (
            <motion.div
              key={s.label}
              initial={{ opacity: 0, scale: 0.9 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ delay: 0.7 + i * 0.06 }}
              style={{
                background: 'var(--bg-glass)',
                border: '1px solid var(--border)',
                borderRadius: 12, padding: '14px 16px',
                display: 'flex', alignItems: 'center', gap: 10
              }}
            >
              <span style={{ fontSize: 20 }}>{s.icon}</span>
              <div>
                <div style={{ fontSize: 12, fontWeight: 600 }}>{s.label}</div>
                <div style={{ fontSize: 11, color: s.color, marginTop: 2, fontWeight: 600 }}>{s.status}</div>
              </div>
            </motion.div>
          ))}
        </div>
      </motion.div>
    </div>
  );
}
