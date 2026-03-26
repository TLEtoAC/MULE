import { useState, useEffect, useMemo } from 'react';
import { motion } from 'framer-motion';
import { Search, Download, Shield, Clock, User, Activity } from 'lucide-react';
import api from '../api';

const ACTION_COLORS = {
  login:          { color: '#10b981', bg: 'rgba(16,185,129,0.1)' },
  view_accounts:  { color: '#6366f1', bg: 'rgba(99,102,241,0.1)' },
  view_360:       { color: '#6366f1', bg: 'rgba(99,102,241,0.1)' },
  add_account:    { color: '#f59e0b', bg: 'rgba(245,158,11,0.1)' },
  delete_account: { color: '#ef4444', bg: 'rgba(239,68,68,0.1)' },
  update_account: { color: '#f59e0b', bg: 'rgba(245,158,11,0.1)' },
  create_case:    { color: '#3b82f6', bg: 'rgba(59,130,246,0.1)' },
  create_rule:    { color: '#8b5cf6', bg: 'rgba(139,92,246,0.1)' },
  delete_rule:    { color: '#ef4444', bg: 'rgba(239,68,68,0.1)' },
  submit_feedback:{ color: '#10b981', bg: 'rgba(16,185,129,0.1)' },
};

function ActionBadge({ action }) {
  const meta = ACTION_COLORS[action] || { color: '#7878a0', bg: 'rgba(120,120,160,0.1)' };
  return (
    <span style={{ display: 'inline-flex', alignItems: 'center', padding: '3px 9px', borderRadius: 20, fontSize: 10.5, fontWeight: 700, background: meta.bg, color: meta.color, border: `1px solid ${meta.color}33`, whiteSpace: 'nowrap' }}>
      {action?.replace(/_/g, ' ')}
    </span>
  );
}

export default function AuditLog() {
  const [logs, setLogs] = useState([]);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [actionFilter, setActionFilter] = useState('');
  const [page, setPage] = useState(1);
  const PER_PAGE = 25;
  const user = JSON.parse(localStorage.getItem('bank_user') || '{}');

  useEffect(() => {
    if (user.role !== 'admin') { setError('Admin access required to view audit logs.'); return; }
    api.get('/audit-log').then(r => setLogs(r.data.logs || [])).catch(() => setError('Failed to load audit logs.'));
  }, []);

  const uniqueActions = useMemo(() => [...new Set(logs.map(l => l.action))].sort(), [logs]);

  const filtered = useMemo(() => logs.filter(l => {
    const matchSearch = !search || [l.user_email, l.action, l.target_type, l.target_id, l.details].some(v => (v || '').toLowerCase().includes(search.toLowerCase()));
    const matchAction = !actionFilter || l.action === actionFilter;
    return matchSearch && matchAction;
  }), [logs, search, actionFilter]);

  const paginated = filtered.slice((page - 1) * PER_PAGE, page * PER_PAGE);
  const totalPages = Math.ceil(filtered.length / PER_PAGE);

  const exportCSV = () => {
    const header = 'Timestamp,User,Action,Target Type,Target ID,Details';
    const rows = filtered.map(l => `"${l.timestamp}","${l.user_email}","${l.action}","${l.target_type}","${l.target_id}","${(l.details || '').replace(/"/g, '""')}"`);
    const blob = new Blob([[header, ...rows].join('\n')], { type: 'text/csv' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a'); a.href = url; a.download = 'audit_log.csv'; a.click();
    URL.revokeObjectURL(url);
  };

  if (error) return (
    <div>
      <div className="page-header"><h1>Audit Log</h1></div>
      <div className="glass-card">
        <div className="empty-state">
          <Shield size={36} style={{ color: 'var(--danger)' }} />
          <p style={{ color: 'var(--danger)' }}>{error}</p>
        </div>
      </div>
    </div>
  );

  // Stats
  const todayLogs = logs.filter(l => l.timestamp?.startsWith(new Date().toISOString().slice(0, 10))).length;
  const uniqueUsers = new Set(logs.map(l => l.user_email)).size;
  const criticalActions = logs.filter(l => ['delete_account', 'delete_rule'].includes(l.action)).length;

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Audit Log</h1>
          <div style={{ fontSize: 13, color: 'var(--text-secondary)', marginTop: 4 }}>{logs.length} records · last 200</div>
        </div>
        <div style={{ display: 'flex', gap: 8 }}>
          <button className="btn btn-ghost btn-sm" onClick={exportCSV} title="Export CSV">
            <Download size={14} /> Export
          </button>
        </div>
      </div>

      {/* Stats */}
      <div style={{ display: 'flex', gap: 12, marginBottom: 20 }}>
        {[
          { label: "Today's Events", value: todayLogs, icon: <Clock size={16} />, color: 'var(--accent)' },
          { label: 'Unique Users', value: uniqueUsers, icon: <User size={16} />, color: 'var(--text-secondary)' },
          { label: 'Total Events', value: logs.length, icon: <Activity size={16} />, color: 'var(--warning)' },
          { label: 'Critical Actions', value: criticalActions, icon: <Shield size={16} />, color: criticalActions > 0 ? 'var(--danger)' : 'var(--success)' },
        ].map((s, i) => (
          <motion.div key={s.label} className="glass-card" initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.06 }}
            style={{ flex: 1, padding: '14px 18px', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <div>
              <div style={{ fontSize: 11, color: 'var(--text-secondary)', marginBottom: 4 }}>{s.label}</div>
              <div style={{ fontSize: 22, fontWeight: 800, color: s.color }}>{s.value}</div>
            </div>
            <div style={{ color: s.color, opacity: 0.5 }}>{s.icon}</div>
          </motion.div>
        ))}
      </div>

      {/* Filters */}
      <div style={{ display: 'flex', gap: 10, marginBottom: 16, flexWrap: 'wrap' }}>
        <div style={{ position: 'relative', flex: 1, minWidth: 200 }}>
          <Search size={14} style={{ position: 'absolute', left: 11, top: 11, color: 'var(--text-secondary)' }} />
          <input className="input" placeholder="Search user, action, target..." value={search}
            onChange={e => { setSearch(e.target.value); setPage(1); }}
            style={{ paddingLeft: 34 }} />
        </div>
        <select className="input" value={actionFilter} onChange={e => { setActionFilter(e.target.value); setPage(1); }} style={{ width: 200 }}>
          <option value="">All Actions</option>
          {uniqueActions.map(a => <option key={a} value={a}>{a.replace(/_/g, ' ')}</option>)}
        </select>
      </div>

      <motion.div className="glass-card" initial={{ opacity: 0 }} animate={{ opacity: 1 }} style={{ padding: 0, overflow: 'hidden' }}>
        <div style={{ padding: '12px 20px', borderBottom: '1px solid var(--border)', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <span style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
            Showing {Math.min((page - 1) * PER_PAGE + 1, filtered.length)}–{Math.min(page * PER_PAGE, filtered.length)} of {filtered.length}
          </span>
        </div>
        <table className="data-table">
          <thead>
            <tr>
              <th>Timestamp</th>
              <th>User</th>
              <th>Action</th>
              <th>Target Type</th>
              <th>Target ID</th>
              <th>Details</th>
            </tr>
          </thead>
          <tbody>
            {paginated.map((l, i) => (
              <motion.tr key={i} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: i * 0.01 }}>
                <td style={{ fontSize: 11, color: 'var(--text-muted)', whiteSpace: 'nowrap', fontFamily: 'monospace' }}>
                  {l.timestamp?.replace('T', ' ').slice(0, 19)}
                </td>
                <td style={{ fontSize: 12, color: 'var(--accent-light)' }}>{l.user_email}</td>
                <td><ActionBadge action={l.action} /></td>
                <td style={{ fontSize: 12, color: 'var(--text-secondary)' }}>{l.target_type}</td>
                <td style={{ fontFamily: 'monospace', fontSize: 11, color: 'var(--text-secondary)' }}>{l.target_id}</td>
                <td style={{ fontSize: 11, color: 'var(--text-muted)', maxWidth: 220, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={l.details}>
                  {l.details || '—'}
                </td>
              </motion.tr>
            ))}
          </tbody>
        </table>

        {filtered.length === 0 && (
          <div className="empty-state"><Activity size={32} /><p>No matching log entries</p></div>
        )}

        {/* Pagination */}
        {totalPages > 1 && (
          <div style={{ display: 'flex', justifyContent: 'center', gap: 6, padding: '14px 20px', borderTop: '1px solid var(--border)' }}>
            <button className="btn btn-ghost btn-sm" disabled={page <= 1} onClick={() => setPage(p => p - 1)}>‹ Prev</button>
            {[...Array(Math.min(7, totalPages))].map((_, i) => {
              const p = Math.max(1, Math.min(page - 3, totalPages - 6)) + i;
              return <button key={p} className={`btn btn-sm ${p === page ? 'btn-primary' : 'btn-ghost'}`} onClick={() => setPage(p)}>{p}</button>;
            })}
            <button className="btn btn-ghost btn-sm" disabled={page >= totalPages} onClick={() => setPage(p => p + 1)}>Next ›</button>
          </div>
        )}
      </motion.div>
    </div>
  );
}
