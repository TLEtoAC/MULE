import { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import { Filter, AlertTriangle } from 'lucide-react';
import { ResponsiveContainer, ScatterChart, Scatter, XAxis, YAxis, ZAxis, Tooltip } from 'recharts';
import api from '../api';

// Assign synthetic x/y coords for scatter plot based on index
const COORDS = [
  [10,30],[20,70],[25,25],[80,45],[12,55],[30,15],[35,35],
  [60,60],[45,80],[70,20],[15,65],[50,50],[85,30],[40,10],[55,75]
];

export default function RiskHeatmap() {
  const [data, setData] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    api.get('/heatmap/regional')
      .then(r => setData(r.data))
      .catch(e => setError(e.message || 'Failed to load heatmap data'))
      .finally(() => setLoading(false));
  }, []);

  const scatterData = data.slice(0, 15).map((d, i) => ({
    ...d,
    x: COORDS[i % COORDS.length][0],
    y: COORDS[i % COORDS.length][1],
    z: d.mule_count
  }));

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
      <div style={{ marginBottom: 30 }}>
        <h1 style={{ fontSize: 28, fontWeight: 900 }}>Geographic Risk Heatmap</h1>
        <p style={{ color: 'var(--text-secondary)' }}>Identifying physical money laundering hotspots across the country.</p>
      </div>

      {loading && (
        <div style={{ color: 'var(--primary)', padding: 40, textAlign: 'center' }}>
          Loading regional data...
        </div>
      )}

      {error && (
        <div className="glass-card" style={{ padding: 20, color: 'var(--danger)', display: 'flex', gap: 10, alignItems: 'center', marginBottom: 20 }}>
          <AlertTriangle size={16} /> {error}
        </div>
      )}

      {!loading && (
        <div style={{ display: 'grid', gridTemplateColumns: '1.5fr 1fr', gap: 20 }}>
          <div className="glass-card" style={{ height: 500, padding: 30, position: 'relative' }}>
            <div style={{ fontSize: 12, color: 'var(--text-muted)', marginBottom: 20, display: 'flex', alignItems: 'center', gap: 8 }}>
              <Filter size={14} /> Branch-Level Mule Concentration (Live Data)
            </div>
            <ResponsiveContainer width="100%" height="80%">
              <ScatterChart margin={{ top: 20, right: 20, bottom: 20, left: 20 }}>
                <XAxis type="number" dataKey="x" hide />
                <YAxis type="number" dataKey="y" hide />
                <ZAxis type="number" dataKey="z" range={[50, 2000]} />
                <Tooltip
                  cursor={{ strokeDasharray: '3 3' }}
                  contentStyle={{ background: 'var(--bg-main)', border: '1px solid var(--border)', borderRadius: 8 }}
                  formatter={(value, name, props) => [props.payload.mule_count, 'Mule Count']}
                  labelFormatter={(_, payload) => payload?.[0]?.payload?.region || ''}
                />
                <Scatter data={scatterData} fill="var(--primary)" shape="circle" fillOpacity={0.7} />
              </ScatterChart>
            </ResponsiveContainer>
          </div>

          <div className="glass-card" style={{ padding: 24, overflowY: 'auto', maxHeight: 500 }}>
            <h3 style={{ marginBottom: 20, fontSize: 16 }}>Regional Analytics</h3>
            <div style={{ display: 'grid', gap: 12 }}>
              {data.map(region => (
                <div key={region.region} style={{ padding: 12, borderBottom: '1px solid rgba(255,255,255,0.03)' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 6 }}>
                    <span style={{ fontWeight: 700, fontSize: 13 }}>{region.region}</span>
                    <span className={`badge ${region.risk_level === 'High' ? 'badge-critical' : 'badge-gold'}`}>
                      {region.risk_level}
                    </span>
                  </div>
                  <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>
                    Mules: {region.mule_count} / {region.total_accounts} accounts
                  </div>
                  <div style={{ width: '100%', height: 4, background: 'rgba(255,255,255,0.05)', marginTop: 8, borderRadius: 2 }}>
                    <div style={{
                      width: `${Math.min(100, (region.mule_count / Math.max(1, data[0]?.mule_count || 1)) * 100)}%`,
                      height: '100%', background: 'var(--primary)', borderRadius: 2
                    }} />
                  </div>
                </div>
              ))}
              {data.length === 0 && !error && (
                <div style={{ color: 'var(--text-muted)', fontSize: 13 }}>No regional data available.</div>
              )}
            </div>
          </div>
        </div>
      )}
    </motion.div>
  );
}
