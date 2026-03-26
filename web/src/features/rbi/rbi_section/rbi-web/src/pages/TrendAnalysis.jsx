import { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import {
  LineChart, Line, BarChart, Bar, AreaChart, Area,
  XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer
} from 'recharts';
import { TrendingUp, BarChart2, FileText } from 'lucide-react';
import api from '../api';

const BANK_COLORS = {
  axis: '#d4af37', hdfc: '#ef4444', sbi: '#3b82f6', pnb: '#10b981', bom: '#8b5cf6'
};
const BANKS = Object.keys(BANK_COLORS);

const RANGES = [
  { label: 'Last 4 Weeks',    param: { weeks: 4 } },
  { label: 'Last 12 Weeks',   param: { weeks: 12 } },
  { label: 'Last 12 Months',  param: { months: 12 } },
];

const SkeletonChart = () => (
  <div style={{ height: 260, background: 'rgba(255,255,255,0.03)', borderRadius: 8,
    display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--text-muted)', fontSize: 13 }}>
    Loading chart data...
  </div>
);

const CustomTooltip = ({ active, payload, label }) => {
  if (!active || !payload?.length) return null;
  return (
    <div style={{ background: 'rgba(6,14,27,0.95)', border: '1px solid var(--border)', borderRadius: 8, padding: '10px 14px' }}>
      <div style={{ fontSize: 11, color: 'var(--text-muted)', marginBottom: 6 }}>{label}</div>
      {payload.map(p => (
        <div key={p.dataKey} style={{ fontSize: 12, color: p.color, marginBottom: 2 }}>
          {p.name}: <strong>{p.value}</strong>
        </div>
      ))}
    </div>
  );
};

export default function TrendAnalysis() {
  const [rangeIdx, setRangeIdx] = useState(1);
  const [detection, setDetection] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [strFilings, setStrFilings] = useState([]);
  const [loadingD, setLoadingD] = useState(true);
  const [loadingA, setLoadingA] = useState(true);
  const [loadingS, setLoadingS] = useState(true);

  const range = RANGES[rangeIdx];

  useEffect(() => {
    const params = range.param;
    setLoadingD(true); setLoadingA(true); setLoadingS(true);

    api.get('/trends/detection', { params })
      .then(r => setDetection(r.data.data || []))
      .catch(() => setDetection([]))
      .finally(() => setLoadingD(false));

    api.get('/trends/alerts', { params })
      .then(r => setAlerts(r.data.data || []))
      .catch(() => setAlerts([]))
      .finally(() => setLoadingA(false));

    const strParams = params.months ? params : { months: 3 };
    api.get('/trends/str-filings', { params: strParams })
      .then(r => setStrFilings(r.data.data || []))
      .catch(() => setStrFilings([]))
      .finally(() => setLoadingS(false));
  }, [rangeIdx]);

  return (
    <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.4 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 28 }}>
        <div>
          <h1 style={{ fontSize: 28, fontWeight: 900 }}>Trend Analysis</h1>
          <p style={{ color: 'var(--text-secondary)', marginTop: 4 }}>System-wide detection, alert, and STR filing trends across all banks.</p>
        </div>
        {/* Time range selector */}
        <div style={{ display: 'flex', gap: 8 }}>
          {RANGES.map((r, i) => (
            <button key={r.label} onClick={() => setRangeIdx(i)}
              style={{
                padding: '8px 14px', borderRadius: 8, fontSize: 12, fontWeight: 600, cursor: 'pointer',
                background: rangeIdx === i ? 'linear-gradient(135deg, var(--primary), var(--primary-dark))' : 'rgba(255,255,255,0.05)',
                border: rangeIdx === i ? 'none' : '1px solid var(--border)',
                color: rangeIdx === i ? '#000' : 'var(--text-secondary)',
                transition: 'all 0.2s'
              }}>
              {r.label}
            </button>
          ))}
        </div>
      </div>

      {/* Mule Detection Trends */}
      <div className="glass-card" style={{ padding: 24, marginBottom: 24 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 20 }}>
          <TrendingUp size={18} color="var(--primary)" />
          <div>
            <div style={{ fontWeight: 700, fontSize: 15 }}>Mule Detection Trends</div>
            <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>Weekly mule accounts detected per bank</div>
          </div>
        </div>
        {loadingD ? <SkeletonChart /> : (
          <ResponsiveContainer width="100%" height={260}>
            <LineChart data={detection} margin={{ top: 5, right: 20, left: 0, bottom: 5 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
              <XAxis dataKey="week" tick={{ fill: '#64748b', fontSize: 11 }} />
              <YAxis tick={{ fill: '#64748b', fontSize: 11 }} />
              <Tooltip content={<CustomTooltip />} />
              <Legend wrapperStyle={{ fontSize: 12, color: 'var(--text-muted)' }} />
              {BANKS.map(b => (
                <Line key={b} type="monotone" dataKey={b} name={b.toUpperCase()}
                  stroke={BANK_COLORS[b]} strokeWidth={2} dot={false} activeDot={{ r: 4 }} />
              ))}
            </LineChart>
          </ResponsiveContainer>
        )}
      </div>

      {/* Alert Volume Trends */}
      <div className="glass-card" style={{ padding: 24, marginBottom: 24 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 20 }}>
          <BarChart2 size={18} color="var(--primary)" />
          <div>
            <div style={{ fontWeight: 700, fontSize: 15 }}>Alert Volume Trends</div>
            <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>Weekly alert counts stacked by bank</div>
          </div>
        </div>
        {loadingA ? <SkeletonChart /> : (
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={alerts} margin={{ top: 5, right: 20, left: 0, bottom: 5 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
              <XAxis dataKey="week" tick={{ fill: '#64748b', fontSize: 11 }} />
              <YAxis tick={{ fill: '#64748b', fontSize: 11 }} />
              <Tooltip content={<CustomTooltip />} />
              <Legend wrapperStyle={{ fontSize: 12, color: 'var(--text-muted)' }} />
              {BANKS.map(b => (
                <Bar key={b} dataKey={b} name={b.toUpperCase()} stackId="a" fill={BANK_COLORS[b]} />
              ))}
            </BarChart>
          </ResponsiveContainer>
        )}
      </div>

      {/* STR Filing Trends */}
      <div className="glass-card" style={{ padding: 24 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 20 }}>
          <FileText size={18} color="var(--primary)" />
          <div>
            <div style={{ fontWeight: 700, fontSize: 15 }}>STR Filing Trends</div>
            <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>Monthly suspicious transaction reports filed</div>
          </div>
        </div>
        {loadingS ? <SkeletonChart /> : (
          <ResponsiveContainer width="100%" height={260}>
            <AreaChart data={strFilings} margin={{ top: 5, right: 20, left: 0, bottom: 5 }}>
              <defs>
                <linearGradient id="strGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#d4af37" stopOpacity={0.3} />
                  <stop offset="95%" stopColor="#d4af37" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
              <XAxis dataKey="month" tick={{ fill: '#64748b', fontSize: 11 }} />
              <YAxis tick={{ fill: '#64748b', fontSize: 11 }} />
              <Tooltip content={<CustomTooltip />} />
              <Area type="monotone" dataKey="count" name="STR Filings"
                stroke="#d4af37" strokeWidth={2} fill="url(#strGrad)" />
            </AreaChart>
          </ResponsiveContainer>
        )}
      </div>
    </motion.div>
  );
}
