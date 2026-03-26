import { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
  ComposedChart, Line, Area, Cell
} from 'recharts';
import { Building2, AlertTriangle, TrendingUp, Users } from 'lucide-react';
import api from '../api';

const CustomTooltip = ({ active, payload, label }) => {
  if (!active || !payload?.length) return null;
  return (
    <div style={{ background: 'rgba(10,10,20,0.95)', border: '1px solid var(--border)', borderRadius: 10, padding: '10px 14px', fontSize: 12 }}>
      <div style={{ fontWeight: 700, marginBottom: 6, color: 'var(--text-primary)' }}>{label}</div>
      {payload.map((p, i) => (
        <div key={i} style={{ color: p.color, marginBottom: 2 }}>{p.name}: <strong>{typeof p.value === 'number' && p.name.includes('Risk') ? p.value.toFixed(1) : p.value}</strong></div>
      ))}
    </div>
  );
};

export default function Branches() {
  const [branches, setBranches] = useState([]);
  const [sortBy, setSortBy] = useState('mule_accounts');
  const [search, setSearch] = useState('');

  useEffect(() => {
    api.get('/branches').then(r => setBranches(r.data.branches || []));
  }, []);

  const filtered = branches
    .filter(b => !search || (b.branch_code || '').toLowerCase().includes(search.toLowerCase()))
    .sort((a, b) => (b[sortBy] || 0) - (a[sortBy] || 0));

  const top15 = filtered.slice(0, 15).map(b => ({
    name: b.branch_code || 'N/A',
    mules: b.mule_accounts || 0,
    total: b.total_accounts || 0,
    risk: parseFloat(b.avg_risk_score) || 0,
    mule_pct: b.total_accounts > 0 ? ((b.mule_accounts / b.total_accounts) * 100).toFixed(1) : 0,
  }));

  const totalMules = branches.reduce((s, b) => s + (b.mule_accounts || 0), 0);
  const totalAccounts = branches.reduce((s, b) => s + (b.total_accounts || 0), 0);
  const avgRisk = branches.length ? (branches.reduce((s, b) => s + parseFloat(b.avg_risk_score || 0), 0) / branches.length).toFixed(1) : 0;
  const hotBranch = branches[0];

  const riskColor = (score) => {
    if (score > 70) return 'var(--danger)';
    if (score > 40) return 'var(--warning)';
    if (score > 20) return '#6366f1';
    return 'var(--success)';
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Branch Risk Ranking</h1>
          <div style={{ fontSize: 13, color: 'var(--text-secondary)', marginTop: 4 }}>{branches.length} branches analyzed</div>
        </div>
        <input className="input" placeholder="Search branch..." value={search} onChange={e => setSearch(e.target.value)} style={{ width: 200 }} />
      </div>

      {/* Summary stats */}
      <div className="grid-4" style={{ marginBottom: 24 }}>
        {[
          { label: 'Total Branches', value: branches.length, icon: <Building2 size={18} />, color: 'var(--accent)' },
          { label: 'Total Accounts', value: totalAccounts.toLocaleString(), icon: <Users size={18} />, color: 'var(--text-secondary)' },
          { label: 'Total Mule Accounts', value: totalMules.toLocaleString(), icon: <AlertTriangle size={18} />, color: 'var(--danger)' },
          { label: 'Avg Risk Score', value: avgRisk, icon: <TrendingUp size={18} />, color: 'var(--warning)' },
        ].map((s, i) => (
          <motion.div key={s.label} className="stat-card" initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.08 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
              <div>
                <div style={{ fontSize: 11, color: 'var(--text-secondary)', fontWeight: 600, textTransform: 'uppercase', letterSpacing: '0.8px', marginBottom: 8 }}>{s.label}</div>
                <div style={{ fontSize: 26, fontWeight: 800, color: s.color }}>{s.value}</div>
              </div>
              <div style={{ color: s.color, opacity: 0.5 }}>{s.icon}</div>
            </div>
          </motion.div>
        ))}
      </div>

      {/* Dual chart */}
      {top15.length > 0 && (
        <div className="grid-2" style={{ marginBottom: 24 }}>
          <motion.div className="glass-card" initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
            <div style={{ fontSize: 13, fontWeight: 700, marginBottom: 16 }}>Mule Accounts by Branch (Top 15)</div>
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={top15} margin={{ bottom: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.04)" />
                <XAxis dataKey="name" tick={{ fill: '#7878a0', fontSize: 9 }} angle={-35} textAnchor="end" interval={0} />
                <YAxis tick={{ fill: '#7878a0', fontSize: 10 }} />
                <Tooltip content={<CustomTooltip />} />
                <Bar dataKey="mules" name="Mule Accounts" radius={[4, 4, 0, 0]}>
                  {top15.map((entry, i) => (
                    <Cell key={i} fill={entry.mules > 50 ? '#ef4444' : entry.mules > 20 ? '#f59e0b' : '#6366f1'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </motion.div>

          <motion.div className="glass-card" initial={{ opacity: 0 }} animate={{ opacity: 1, transition: { delay: 0.1 } }}>
            <div style={{ fontSize: 13, fontWeight: 700, marginBottom: 16 }}>Avg Risk Score + Total Accounts (Top 15)</div>
            <ResponsiveContainer width="100%" height={260}>
              <ComposedChart data={top15} margin={{ bottom: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.04)" />
                <XAxis dataKey="name" tick={{ fill: '#7878a0', fontSize: 9 }} angle={-35} textAnchor="end" interval={0} />
                <YAxis yAxisId="left" tick={{ fill: '#7878a0', fontSize: 10 }} />
                <YAxis yAxisId="right" orientation="right" tick={{ fill: '#7878a0', fontSize: 10 }} />
                <Tooltip content={<CustomTooltip />} />
                <Bar yAxisId="left" dataKey="total" name="Total Accounts" fill="rgba(99,102,241,0.3)" radius={[4, 4, 0, 0]} />
                <Line yAxisId="right" type="monotone" dataKey="risk" name="Avg Risk Score" stroke="#f59e0b" strokeWidth={2} dot={{ fill: '#f59e0b', r: 3 }} />
              </ComposedChart>
            </ResponsiveContainer>
          </motion.div>
        </div>
      )}

      {/* Sort controls */}
      <div style={{ display: 'flex', gap: 8, marginBottom: 16, alignItems: 'center' }}>
        <span style={{ fontSize: 12, color: 'var(--text-secondary)' }}>Sort by:</span>
        {[
          { key: 'mule_accounts', label: 'Mule Count' },
          { key: 'avg_risk_score', label: 'Avg Risk' },
          { key: 'total_accounts', label: 'Total Accounts' },
        ].map(s => (
          <button key={s.key} className={`btn btn-sm ${sortBy === s.key ? 'btn-primary' : 'btn-ghost'}`} onClick={() => setSortBy(s.key)}>
            {s.label}
          </button>
        ))}
      </div>

      {/* Table */}
      <motion.div className="glass-card" initial={{ opacity: 0 }} animate={{ opacity: 1 }} style={{ padding: 0, overflow: 'hidden' }}>
        <table className="data-table">
          <thead>
            <tr>
              <th>#</th>
              <th>Branch Code</th>
              <th>Total Accounts</th>
              <th>Mule Accounts</th>
              <th>Mule %</th>
              <th>Avg Risk Score</th>
              <th>Risk Level</th>
            </tr>
          </thead>
          <tbody>
            {filtered.map((b, i) => {
              const score = parseFloat(b.avg_risk_score) || 0;
              const mulePct = b.total_accounts > 0 ? ((b.mule_accounts / b.total_accounts) * 100).toFixed(1) : '0.0';
              const tier = score > 70 ? 'critical' : score > 40 ? 'high' : score > 20 ? 'medium' : 'low';
              return (
                <motion.tr key={i} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: i * 0.01 }}>
                  <td style={{ color: 'var(--text-muted)', fontSize: 11 }}>{i + 1}</td>
                  <td style={{ fontWeight: 700, fontFamily: 'monospace', color: 'var(--accent-light)' }}>{b.branch_code || 'N/A'}</td>
                  <td>{(b.total_accounts || 0).toLocaleString()}</td>
                  <td>
                    <span style={{ fontWeight: 700, color: b.mule_accounts > 0 ? 'var(--danger)' : 'var(--text-secondary)' }}>
                      {b.mule_accounts || 0}
                    </span>
                  </td>
                  <td>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                      <div style={{ width: 60, height: 4, background: 'rgba(255,255,255,0.06)', borderRadius: 2 }}>
                        <div style={{ width: `${Math.min(parseFloat(mulePct), 100)}%`, height: '100%', background: riskColor(score), borderRadius: 2 }} />
                      </div>
                      <span style={{ fontSize: 12 }}>{mulePct}%</span>
                    </div>
                  </td>
                  <td style={{ fontWeight: 600, color: riskColor(score) }}>{score.toFixed(1)}</td>
                  <td><span className={`badge badge-${tier}`}>{tier.charAt(0).toUpperCase() + tier.slice(1)}</span></td>
                </motion.tr>
              );
            })}
          </tbody>
        </table>
        {filtered.length === 0 && <div className="empty-state"><Building2 size={32} /><p>No branches found</p></div>}
      </motion.div>
    </div>
  );
}
