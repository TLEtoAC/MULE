import { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import { Inbox, AlertTriangle, CheckCircle2, Clock } from 'lucide-react';
import api from '../api';

const priorityColor = (p) => ({
  Critical: '#ef4444', High: '#f59e0b', Medium: '#6366f1', Low: '#64748b'
}[p] || '#64748b');

const statusBadge = (status) => {
  const map = {
    Acknowledged: { bg: 'rgba(16,185,129,0.12)', color: '#10b981', border: 'rgba(16,185,129,0.2)' },
    Overdue:      { bg: 'rgba(239,68,68,0.12)',  color: '#ef4444', border: 'rgba(239,68,68,0.2)' },
    Sent:         { bg: 'rgba(99,102,241,0.12)', color: '#818cf8', border: 'rgba(99,102,241,0.2)' },
  };
  const s = map[status] || map.Sent;
  return (
    <span className="badge" style={{ background: s.bg, color: s.color, border: `1px solid ${s.border}` }}>
      {status}
    </span>
  );
};

export default function RBIDirectives() {
  const [directives, setDirectives] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    const bankInfo = JSON.parse(localStorage.getItem('bank_info') || '{}');
    const bankId = bankInfo.bank_id || '';
    if (!bankId) { setError('Bank ID not found. Please log in again.'); setLoading(false); return; }

    api.get(`/internal/directives?bank_id=${bankId}`)
      .then(r => setDirectives(r.data.directives || []))
      .catch(e => setError(e.response?.data?.error || 'Failed to load RBI directives.'))
      .finally(() => setLoading(false));
  }, []);

  const counts = {
    total: directives.length,
    overdue: directives.filter(d => d.status === 'Overdue').length,
    acknowledged: directives.filter(d => d.status === 'Acknowledged').length,
  };

  return (
    <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.4 }}>
      <div className="page-header">
        <div>
          <h1>RBI Directives</h1>
          <p style={{ color: 'var(--text-secondary)', fontSize: 13, marginTop: 4 }}>
            Regulatory directives issued by the Reserve Bank of India.
          </p>
        </div>
      </div>

      {/* Summary cards */}
      <div className="grid-3" style={{ marginBottom: 24 }}>
        {[
          { label: 'Total Received', value: counts.total,       icon: Inbox,        color: 'var(--accent)' },
          { label: 'Overdue',        value: counts.overdue,     icon: AlertTriangle, color: 'var(--danger)' },
          { label: 'Acknowledged',   value: counts.acknowledged, icon: CheckCircle2, color: 'var(--success)' },
        ].map(s => (
          <div key={s.label} className="stat-card" style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
            <div style={{ background: `${s.color}22`, padding: 12, borderRadius: 10 }}>
              <s.icon size={22} color={s.color} />
            </div>
            <div>
              <div style={{ fontSize: 26, fontWeight: 800, color: s.color }}>{s.value}</div>
              <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>{s.label}</div>
            </div>
          </div>
        ))}
      </div>

      {/* Table */}
      <div className="glass-card" style={{ padding: 0, overflow: 'hidden' }}>
        {loading ? (
          <div style={{ padding: 48, textAlign: 'center', color: 'var(--text-secondary)' }}>
            <Clock size={32} style={{ opacity: 0.3, marginBottom: 12 }} />
            <div>Loading directives...</div>
          </div>
        ) : error ? (
          <div style={{ padding: 48, textAlign: 'center', color: 'var(--danger)' }}>
            <AlertTriangle size={32} style={{ marginBottom: 12 }} />
            <div>{error}</div>
          </div>
        ) : directives.length === 0 ? (
          <div className="empty-state">
            <Inbox size={40} />
            <p>No directives received from RBI yet.</p>
          </div>
        ) : (
          <table className="data-table">
            <thead>
              <tr>
                {['Directive ID', 'Subject', 'Priority', 'Due Date', 'Status', 'Sent Date'].map(h => (
                  <th key={h}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {directives.map(d => (
                <tr key={d.id}>
                  <td style={{ fontFamily: 'monospace', fontSize: 12, color: 'var(--accent-light)' }}>{d.id}</td>
                  <td style={{ maxWidth: 260, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{d.subject}</td>
                  <td>
                    <span style={{ color: priorityColor(d.priority), fontWeight: 700, fontSize: 12 }}>{d.priority}</span>
                  </td>
                  <td style={{ fontSize: 12, color: d.status === 'Overdue' ? 'var(--danger)' : 'var(--text-secondary)' }}>
                    {d.due_date ? new Date(d.due_date).toLocaleDateString() : '—'}
                  </td>
                  <td>{statusBadge(d.status)}</td>
                  <td style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
                    {d.sent_at ? new Date(d.sent_at).toLocaleDateString() : '—'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </motion.div>
  );
}
