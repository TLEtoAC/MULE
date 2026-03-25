import { useState, useEffect, useCallback } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Filter, AlertTriangle, CheckCircle, Eye, RefreshCw, TrendingUp, Clock, X } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import api from '../api';

const SEV_CONFIG = {
  critical: { color: '#ef4444', bg: 'rgba(239,68,68,0.08)', border: 'rgba(239,68,68,0.2)', label: 'Critical' },
  high:     { color: '#f59e0b', bg: 'rgba(245,158,11,0.08)', border: 'rgba(245,158,11,0.2)', label: 'High' },
  medium:   { color: '#6366f1', bg: 'rgba(99,102,241,0.08)', border: 'rgba(99,102,241,0.2)', label: 'Medium' },
  low:      { color: '#10b981', bg: 'rgba(16,185,129,0.08)', border: 'rgba(16,185,129,0.2)', label: 'Low' },
};

export default function AlertQueue() {
  const navigate = useNavigate();
  const [alerts, setAlerts] = useState([]);
  const [total, setTotal] = useState(0);
  const [severity, setSeverity] = useState('');
  const [showRead, setShowRead] = useState(false);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [dismissing, setDismissing] = useState(new Set());
  const PER_PAGE = 40;

  const fetchAlerts = useCallback(async () => {
    setLoading(true);
    try {
      const params = { severity, page, per_page: PER_PAGE };
      if (!showRead) params.is_read = '0';
      const r = await api.get('/alerts', { params });
      setAlerts(r.data.alerts || []);
      setTotal(r.data.total || 0);
    } catch {}
    finally { setLoading(false); }
  }, [severity, page, showRead]);

  useEffect(() => { fetchAlerts(); }, [fetchAlerts]);

  const markRead = async (id) => {
    setDismissing(prev => new Set([...prev, id]));
    await api.post(`/alerts/${id}/read`);
    setTimeout(() => {
      setAlerts(prev => prev.filter(a => a.alert_id !== id));
      setTotal(prev => prev - 1);
      setDismissing(prev => { const s = new Set(prev); s.delete(id); return s; });
    }, 300);
  };

  const markAllRead = async () => {
    const ids = alerts.map(a => a.alert_id);
    await Promise.all(ids.map(id => api.post(`/alerts/${id}/read`)));
    fetchAlerts();
  };

  const sevCounts = {};
  ['critical', 'high', 'medium', 'low'].forEach(s => {
    sevCounts[s] = alerts.filter(a => a.severity === s).length;
  });

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Alert Queue</h1>
          <div style={{ fontSize: 12, color: 'var(--text-secondary)', marginTop: 4 }}>
            {total.toLocaleString()} {showRead ? 'total' : 'unread'} alerts
          </div>
        </div>
        <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
          <button className="btn btn-ghost btn-sm" onClick={() => setShowRead(!showRead)}>
            <Eye size={13} /> {showRead ? 'Unread only' : 'Show all'}
          </button>
          <button className="btn btn-ghost btn-sm" onClick={fetchAlerts}>
            <RefreshCw size={13} />
          </button>
          {alerts.length > 0 && (
            <button className="btn btn-success btn-sm" onClick={markAllRead}>
              <CheckCircle size={13} /> Dismiss all
            </button>
          )}
        </div>
      </div>

      {/* Severity filter tabs */}
      <div style={{ display: 'flex', gap: 8, marginBottom: 20, flexWrap: 'wrap' }}>
        <motion.button
          whileHover={{ scale: 1.02 }} whileTap={{ scale: 0.98 }}
          className={`btn ${severity === '' ? 'btn-primary' : 'btn-ghost'} btn-sm`}
          onClick={() => { setSeverity(''); setPage(1); }}
        >
          <Filter size={12} /> All
        </motion.button>
        {Object.entries(SEV_CONFIG).map(([key, cfg]) => (
          <motion.button
            key={key}
            whileHover={{ scale: 1.02 }} whileTap={{ scale: 0.98 }}
            onClick={() => { setSeverity(key); setPage(1); }}
            style={{
              padding: '6px 14px', borderRadius: 8, border: `1px solid ${severity === key ? cfg.color : 'var(--border)'}`,
              background: severity === key ? cfg.bg : 'transparent',
              color: severity === key ? cfg.color : 'var(--text-secondary)',
              cursor: 'pointer', fontSize: 12, fontWeight: 600,
              display: 'flex', alignItems: 'center', gap: 6, transition: 'all 0.2s'
            }}
          >
            <span style={{ width: 7, height: 7, borderRadius: '50%', background: cfg.color }} />
            {cfg.label}
          </motion.button>
        ))}
      </div>

      {/* Alert list */}
      {loading ? (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
          {[...Array(6)].map((_, i) => (
            <div key={i} className="glass-card shimmer" style={{ height: 72, opacity: 0.4 }} />
          ))}
        </div>
      ) : alerts.length === 0 ? (
        <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="glass-card">
          <div className="empty-state">
            <CheckCircle size={40} color="var(--success)" />
            <p style={{ color: 'var(--success)', fontWeight: 600 }}>All clear — no alerts</p>
            <p style={{ fontSize: 12 }}>No {severity || ''} alerts {showRead ? '' : 'unread'}</p>
          </div>
        </motion.div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
          <AnimatePresence>
            {alerts.map((a, i) => {
              const cfg = SEV_CONFIG[a.severity] || SEV_CONFIG.medium;
              const isDismissing = dismissing.has(a.alert_id);
              return (
                <motion.div
                  key={a.alert_id}
                  layout
                  initial={{ opacity: 0, x: -16 }}
                  animate={{ opacity: isDismissing ? 0 : 1, x: 0, scale: isDismissing ? 0.96 : 1 }}
                  exit={{ opacity: 0, x: 20, height: 0, marginBottom: 0 }}
                  transition={{ delay: i * 0.02, duration: 0.25 }}
                  style={{
                    background: cfg.bg,
                    border: `1px solid ${cfg.border}`,
                    borderRadius: 14,
                    padding: '14px 18px',
                    display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 12,
                    cursor: 'pointer',
                    transition: 'box-shadow 0.2s',
                  }}
                  onClick={() => navigate(`/app/accounts/${a.account_id}`)}
                  whileHover={{ boxShadow: `0 4px 20px ${cfg.color}20` }}
                >
                  {/* Left: severity dot + info */}
                  <div style={{ display: 'flex', alignItems: 'center', gap: 12, flex: 1, minWidth: 0 }}>
                    <div style={{
                      width: 36, height: 36, borderRadius: 10, flexShrink: 0,
                      background: `${cfg.color}20`,
                      border: `1px solid ${cfg.color}30`,
                      display: 'flex', alignItems: 'center', justifyContent: 'center'
                    }}>
                      <AlertTriangle size={16} color={cfg.color} />
                    </div>
                    <div style={{ flex: 1, minWidth: 0 }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 3 }}>
                        <span style={{ fontFamily: 'monospace', fontWeight: 700, fontSize: 13, color: 'var(--text-primary)' }}>{a.account_id}</span>
                        <span className={`badge badge-${a.severity}`}>{a.severity}</span>
                        <span style={{ fontSize: 10, color: 'var(--text-muted)', background: 'var(--bg-glass)', padding: '2px 7px', borderRadius: 6, border: '1px solid var(--border)' }}>
                          {a.alert_type?.replace(/_/g, ' ')}
                        </span>
                      </div>
                      <div style={{ fontSize: 12, color: 'var(--text-secondary)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{a.message}</div>
                    </div>
                  </div>

                  {/* Right: risk score + dismiss */}
                  <div style={{ display: 'flex', gap: 10, alignItems: 'center', flexShrink: 0 }}>
                    <div style={{ textAlign: 'right' }}>
                      <div style={{ fontSize: 16, fontWeight: 800, color: cfg.color }}>{a.risk_magnitude?.toFixed(0)}</div>
                      <div style={{ fontSize: 10, color: 'var(--text-muted)' }}>risk score</div>
                    </div>
                    <motion.button
                      whileHover={{ scale: 1.1 }} whileTap={{ scale: 0.9 }}
                      className="btn btn-ghost btn-sm"
                      style={{ padding: '6px 8px' }}
                      onClick={(e) => { e.stopPropagation(); markRead(a.alert_id); }}
                    >
                      <X size={14} />
                    </motion.button>
                  </div>
                </motion.div>
              );
            })}
          </AnimatePresence>
        </div>
      )}

      {/* Pagination */}
      {total > PER_PAGE && (
        <div style={{ display: 'flex', justifyContent: 'center', gap: 8, marginTop: 24, alignItems: 'center' }}>
          <button className="btn btn-ghost btn-sm" disabled={page <= 1} onClick={() => setPage(p => p - 1)}>← Prev</button>
          <span style={{ padding: '6px 14px', fontSize: 12, color: 'var(--text-secondary)', background: 'var(--bg-glass)', borderRadius: 8, border: '1px solid var(--border)' }}>
            Page {page} of {Math.ceil(total / PER_PAGE)}
          </span>
          <button className="btn btn-ghost btn-sm" disabled={alerts.length < PER_PAGE} onClick={() => setPage(p => p + 1)}>Next →</button>
        </div>
      )}
    </div>
  );
}
