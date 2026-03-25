import { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import { 
  Building, Users, Activity, AlertCircle, 
  TrendingUp, ArrowUpRight, ShieldAlert 
} from 'lucide-react';
import { 
  BarChart, Bar, XAxis, YAxis, Tooltip, 
  ResponsiveContainer, Cell, PieChart, Pie 
} from 'recharts';
import api from '../api';

const COLORS = ['#d4af37', '#aa8c2c', '#f1d592', '#867023', '#5c4d18'];

export default function Dashboard() {
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.get('/aggregate/stats')
      .then(r => setStats(r.data))
      .catch(e => console.error(e))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div style={{ color: 'var(--primary)' }}>Syncing with Bank Nodes...</div>;

  const summary = stats?.summary || {};
  const banks = stats?.banks || [];

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'end', marginBottom: 24 }}>
        <div>
          <h1 style={{ fontSize: 32, fontWeight: 900 }}>Ecosystem Overview</h1>
          <p style={{ color: 'var(--text-secondary)' }}>Cross-bank intelligence aggregation across 5 participating entities.</p>
        </div>
        <div className="badge badge-gold" style={{ padding: '8px 16px', fontSize: 12 }}>
          System Health: Optimal
        </div>
      </div>

      {/* Top Metrics */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 20, marginBottom: 30 }}>
        {[
          { label: 'Cumulative Mules', value: summary.total_mules?.toLocaleString(), icon: Users },
          { label: 'Ecosystem Volume', value: `₹${(summary.total_transactions / 1000000).toFixed(1)}M`, icon: Activity },
          { label: 'System Risk Index', value: summary.system_risk_index, icon: ShieldAlert },
          { label: 'Active Alerts', value: banks.reduce((s, b) => s + (b.alerts || 0), 0), icon: AlertCircle },
        ].map((m, i) => (
          <motion.div 
            key={m.label}
            initial={{ y: 20, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            transition={{ delay: i * 0.1 }}
            className="glass-card" 
            style={{ padding: 24 }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 12 }}>
              <div style={{ padding: 8, background: 'rgba(212, 175, 55, 0.1)', borderRadius: 8 }}>
                <m.icon size={20} color="var(--primary)" />
              </div>
              <ArrowUpRight size={14} color="var(--text-muted)" />
            </div>
            <div style={{ fontSize: 24, fontWeight: 800 }}>{m.value}</div>
            <div style={{ fontSize: 12, color: 'var(--text-secondary)', marginTop: 4 }}>{m.label}</div>
          </motion.div>
        ))}
      </div>

      {/* Charts Row */}
      <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: 20, marginBottom: 30 }}>
        <div className="glass-card" style={{ padding: 24 }}>
          <h3 style={{ marginBottom: 24, fontSize: 14, fontWeight: 700 }}>Mule Concentration by Bank</h3>
          <ResponsiveContainer width="100%" height={300}>
            <BarChart data={banks}>
              <XAxis dataKey="name" tick={{ fill: 'var(--text-muted)', fontSize: 12 }} axisLine={false} tickLine={false} />
              <YAxis tick={{ fill: 'var(--text-muted)', fontSize: 12 }} axisLine={false} tickLine={false} />
              <Tooltip 
                contentStyle={{ background: 'var(--bg-main)', border: '1px solid var(--border)', borderRadius: 8 }}
                itemStyle={{ color: 'var(--primary)' }}
              />
              <Bar dataKey="mules" radius={[4, 4, 0, 0]}>
                {banks.map((entry, index) => (
                  <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>

        <div className="glass-card" style={{ padding: 24 }}>
          <h3 style={{ marginBottom: 24, fontSize: 14, fontWeight: 700 }}>Alert Distribution</h3>
          <ResponsiveContainer width="100%" height={300}>
            <PieChart>
              <Pie
                data={banks}
                dataKey="alerts"
                nameKey="name"
                cx="50%"
                cy="50%"
                innerRadius={60}
                outerRadius={80}
                paddingAngle={5}
              >
                {banks.map((entry, index) => (
                  <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                ))}
              </Pie>
              <Tooltip 
                 contentStyle={{ background: 'var(--bg-main)', border: '1px solid var(--border)', borderRadius: 8 }}
              />
            </PieChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Bank Status Table */}
      <div className="glass-card" style={{ overflow: 'hidden' }}>
        <div style={{ padding: '20px 24px', borderBottom: '1px solid var(--border)', display: 'flex', justifyContent: 'space-between' }}>
          <h3 style={{ fontSize: 14, fontWeight: 700 }}>Connected Bank Entities</h3>
          <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>Real-time Sync Active</div>
        </div>
        <table className="data-table">
          <thead>
            <tr>
              <th>Entity Name</th>
              <th>Status</th>
              <th>Mules Flagged</th>
              <th>Tx Volume</th>
              <th>Live Alerts</th>
              <th>Risk Variance</th>
            </tr>
          </thead>
          <tbody>
            {banks.map(bank => (
              <tr key={bank.id}>
                <td style={{ fontWeight: 700 }}>{bank.name}</td>
                <td>
                  <span style={{ 
                    display: 'inline-flex', 
                    alignItems: 'center', 
                    gap: 6, 
                    color: bank.status === 'online' ? 'var(--success)' : 'var(--danger)',
                    fontSize: 12,
                    fontWeight: 600
                  }}>
                    <div style={{ width: 6, height: 6, borderRadius: '50%', background: 'currentColor' }} />
                    {bank.status.toUpperCase()}
                  </span>
                </td>
                <td style={{ color: 'var(--primary)', fontWeight: 600 }}>{bank.mules?.toLocaleString()}</td>
                <td>{bank.transactions?.toLocaleString()}</td>
                <td>{bank.alerts}</td>
                <td>
                  <div style={{ width: 100, height: 4, background: 'rgba(255,255,255,0.05)', borderRadius: 2 }}>
                    <div style={{ 
                      width: `${Math.min(100, (bank.mules / summary.total_mules) * 400)}%`, 
                      height: '100%', 
                      background: 'var(--primary)',
                      borderRadius: 2
                    }} />
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </motion.div>
  );
}
