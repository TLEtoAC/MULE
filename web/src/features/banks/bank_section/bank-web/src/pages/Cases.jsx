import { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Plus, ArrowRight, Folder, Clock, ShieldOff, Flame, CheckCircle, XCircle, RefreshCw } from 'lucide-react';
import api from '../api';

const STATUS_META = {
  new:          { color: '#6366f1', bg: 'rgba(99,102,241,0.12)',  icon: <Folder size={14} />,      label: 'New' },
  under_review: { color: '#f59e0b', bg: 'rgba(245,158,11,0.12)', icon: <Clock size={14} />,        label: 'Under Review' },
  frozen:       { color: '#3b82f6', bg: 'rgba(59,130,246,0.12)', icon: <ShieldOff size={14} />,    label: 'Frozen' },
  escalated:    { color: '#dc2626', bg: 'rgba(220,38,38,0.12)',   icon: <Flame size={14} />,        label: 'Escalated' },
  closed:       { color: '#10b981', bg: 'rgba(16,185,129,0.12)', icon: <CheckCircle size={14} />,  label: 'Closed' },
  dismissed:    { color: '#6b7280', bg: 'rgba(107,114,128,0.12)',icon: <XCircle size={14} />,      label: 'Dismissed' },
};

const TRANSITIONS = {
  new:          [{ to: 'under_review', label: 'Start Review', cls: 'btn-warning', color: '#000' }],
  under_review: [{ to: 'frozen', label: 'Freeze Account', cls: 'btn-danger' }, { to: 'dismissed', label: 'Dismiss', cls: 'btn-ghost' }],
  frozen:       [{ to: 'escalated', label: 'Escalate', cls: 'btn-danger' }, { to: 'closed', label: 'Close', cls: 'btn-success' }],
  escalated:    [{ to: 'closed', label: 'Close', cls: 'btn-success' }],
};

function StatusPill({ status }) {
  const m = STATUS_META[status] || STATUS_META.new;
  return (
    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 5, background: m.bg, color: m.color, padding: '4px 10px', borderRadius: 20, fontSize: 11, fontWeight: 700, border: `1px solid ${m.color}33` }}>
      {m.icon} {m.label}
    </span>
  );
}

function KanbanColumn({ status, cases, onTransition }) {
  const m = STATUS_META[status];
  return (
    <div style={{ flex: 1, minWidth: 220 }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 12, padding: '8px 12px', background: m.bg, borderRadius: 10, border: `1px solid ${m.color}33` }}>
        <span style={{ color: m.color }}>{m.icon}</span>
        <span style={{ fontSize: 12, fontWeight: 700, color: m.color }}>{m.label}</span>
        <span style={{ marginLeft: 'auto', background: m.color + '33', color: m.color, borderRadius: 10, padding: '1px 8px', fontSize: 11, fontWeight: 700 }}>{cases.length}</span>
      </div>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
        <AnimatePresence>
          {cases.map((c, i) => (
            <motion.div key={c.case_id} className="glass-card" initial={{ opacity: 0, scale: 0.95 }} animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0, scale: 0.9 }} transition={{ delay: i * 0.03 }}
              style={{ padding: '12px 14px', borderLeft: `3px solid ${m.color}` }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 6 }}>
                <span style={{ fontSize: 12, fontWeight: 700, color: 'var(--text-primary)' }}>Case #{c.case_id}</span>
                <span className={`badge badge-${c.severity}`} style={{ fontSize: 9 }}>{c.severity}</span>
              </div>
              <div style={{ fontSize: 11, color: 'var(--accent-light)', fontFamily: 'monospace', marginBottom: 4 }}>{c.account_id}</div>
              <div style={{ fontSize: 11, color: 'var(--text-muted)', marginBottom: 8 }}>{c.typology || 'No typology'}</div>
              {c.total_amount > 0 && (
                <div style={{ fontSize: 11, fontWeight: 600, color: 'var(--warning)', marginBottom: 8 }}>₹{(c.total_amount || 0).toLocaleString('en-IN')}</div>
              )}
              <div style={{ fontSize: 10, color: 'var(--text-muted)', marginBottom: 8 }}>{c.created_at?.slice(0, 10)}</div>
              {(TRANSITIONS[status] || []).map(t => (
                <button key={t.to} className={`btn btn-sm ${t.cls}`} style={{ width: '100%', marginTop: 4, fontSize: 11, color: t.color }}
                  onClick={() => onTransition(c.case_id, t.to)}>
                  {t.label} <ArrowRight size={10} />
                </button>
              ))}
            </motion.div>
          ))}
        </AnimatePresence>
        {cases.length === 0 && (
          <div style={{ textAlign: 'center', padding: '24px 12px', color: 'var(--text-muted)', fontSize: 12, border: '1px dashed var(--border)', borderRadius: 10 }}>
            No cases
          </div>
        )}
      </div>
    </div>
  );
}

export default function Cases() {
  const [cases, setCases] = useState([]);
  const [view, setView] = useState('kanban');
  const [showCreate, setShowCreate] = useState(false);
  const [loading, setLoading] = useState(false);
  const [form, setForm] = useState({ account_id: '', severity: 'medium', notes: '', typology: '' });

  const fetchCases = () => {
    setLoading(true);
    api.get('/cases').then(r => setCases(r.data.cases || [])).finally(() => setLoading(false));
  };
  useEffect(() => { fetchCases(); }, []);

  const createCase = async (e) => {
    e.preventDefault();
    await api.post('/cases', form);
    setShowCreate(false);
    setForm({ account_id: '', severity: 'medium', notes: '', typology: '' });
    fetchCases();
  };

  const updateStatus = async (id, status) => {
    await api.put(`/cases/${id}/status`, { status });
    fetchCases();
  };

  const grouped = Object.fromEntries(
    Object.keys(STATUS_META).map(s => [s, cases.filter(c => c.status === s)])
  );

  const stats = [
    { label: 'Total', value: cases.length, color: 'var(--accent)' },
    { label: 'Active', value: cases.filter(c => !['closed','dismissed'].includes(c.status)).length, color: 'var(--warning)' },
    { label: 'Escalated', value: grouped.escalated?.length || 0, color: 'var(--danger)' },
    { label: 'Closed', value: grouped.closed?.length || 0, color: 'var(--success)' },
  ];

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Cases</h1>
          <div style={{ fontSize: 13, color: 'var(--text-secondary)', marginTop: 4 }}>{cases.length} total cases</div>
        </div>
        <div style={{ display: 'flex', gap: 8 }}>
          <button className="btn btn-ghost btn-sm" onClick={fetchCases}>
            <RefreshCw size={13} style={{ animation: loading ? 'spin-slow 1s linear infinite' : 'none' }} />
          </button>
          <div style={{ display: 'flex', background: 'rgba(255,255,255,0.04)', borderRadius: 8, border: '1px solid var(--border)', overflow: 'hidden' }}>
            {['kanban', 'list'].map(v => (
              <button key={v} onClick={() => setView(v)}
                style={{ padding: '7px 14px', background: view === v ? 'var(--accent)' : 'transparent', color: view === v ? 'white' : 'var(--text-secondary)', border: 'none', cursor: 'pointer', fontSize: 12, fontWeight: 600, textTransform: 'capitalize' }}>
                {v}
              </button>
            ))}
          </div>
          <button className="btn btn-primary btn-sm" onClick={() => setShowCreate(!showCreate)}>
            <Plus size={14} /> New Case
          </button>
        </div>
      </div>

      {/* Stats row */}
      <div style={{ display: 'flex', gap: 12, marginBottom: 20 }}>
        {stats.map(s => (
          <div key={s.label} className="glass-card" style={{ flex: 1, padding: '14px 18px', textAlign: 'center' }}>
            <div style={{ fontSize: 24, fontWeight: 800, color: s.color }}>{s.value}</div>
            <div style={{ fontSize: 11, color: 'var(--text-secondary)', marginTop: 4 }}>{s.label}</div>
          </div>
        ))}
      </div>

      {/* Create Form */}
      <AnimatePresence>
        {showCreate && (
          <motion.div className="glass-card" initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -10 }} style={{ marginBottom: 20 }}>
            <div style={{ fontSize: 13, fontWeight: 700, marginBottom: 14, color: 'var(--accent-light)' }}>Create New Case</div>
            <form onSubmit={createCase} style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: 12 }}>
              <input className="input" placeholder="Account ID *" value={form.account_id} onChange={e => setForm({ ...form, account_id: e.target.value })} required />
              <select className="input" value={form.severity} onChange={e => setForm({ ...form, severity: e.target.value })}>
                <option value="low">Low Severity</option>
                <option value="medium">Medium Severity</option>
                <option value="high">High Severity</option>
                <option value="critical">Critical Severity</option>
              </select>
              <input className="input" placeholder="Typology (e.g. Layering, Smurfing)" value={form.typology} onChange={e => setForm({ ...form, typology: e.target.value })} />
              <input className="input" placeholder="Notes" value={form.notes} onChange={e => setForm({ ...form, notes: e.target.value })} />
              <div style={{ gridColumn: '1 / -1', display: 'flex', gap: 8, justifyContent: 'flex-end' }}>
                <button type="button" className="btn btn-ghost btn-sm" onClick={() => setShowCreate(false)}>Cancel</button>
                <button type="submit" className="btn btn-success btn-sm">Create Case</button>
              </div>
            </form>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Kanban View */}
      {view === 'kanban' && (
        <div style={{ display: 'flex', gap: 12, overflowX: 'auto', paddingBottom: 8 }}>
          {['new', 'under_review', 'frozen', 'escalated', 'closed', 'dismissed'].map(status => (
            <KanbanColumn key={status} status={status} cases={grouped[status] || []} onTransition={updateStatus} />
          ))}
        </div>
      )}

      {/* List View */}
      {view === 'list' && (
        <div className="glass-card" style={{ padding: 0, overflow: 'hidden' }}>
          <table className="data-table">
            <thead>
              <tr><th>Case ID</th><th>Account</th><th>Status</th><th>Severity</th><th>Typology</th><th>Amount</th><th>Created</th><th>Actions</th></tr>
            </thead>
            <tbody>
              {cases.map((c, i) => (
                <motion.tr key={c.case_id} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: i * 0.02 }}>
                  <td style={{ fontWeight: 700 }}>#{c.case_id}</td>
                  <td style={{ fontFamily: 'monospace', fontSize: 12, color: 'var(--accent-light)' }}>{c.account_id}</td>
                  <td><StatusPill status={c.status} /></td>
                  <td><span className={`badge badge-${c.severity}`}>{c.severity}</span></td>
                  <td style={{ fontSize: 12, color: 'var(--text-secondary)' }}>{c.typology || '—'}</td>
                  <td style={{ fontWeight: 600 }}>₹{(c.total_amount || 0).toLocaleString('en-IN')}</td>
                  <td style={{ fontSize: 11, color: 'var(--text-muted)' }}>{c.created_at?.slice(0, 10)}</td>
                  <td>
                    <div style={{ display: 'flex', gap: 4 }}>
                      {(TRANSITIONS[c.status] || []).map(t => (
                        <button key={t.to} className={`btn btn-sm ${t.cls}`} style={{ fontSize: 10, padding: '4px 8px', color: t.color }}
                          onClick={() => updateStatus(c.case_id, t.to)}>
                          {t.label}
                        </button>
                      ))}
                    </div>
                  </td>
                </motion.tr>
              ))}
            </tbody>
          </table>
          {cases.length === 0 && <div className="empty-state"><Folder size={32} /><p>No cases found</p></div>}
        </div>
      )}
    </div>
  );
}
