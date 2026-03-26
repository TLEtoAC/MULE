import { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { AlertTriangle, Plus, X, ChevronRight, Clock, CheckCircle2, Loader2 } from 'lucide-react';
import api from '../api';

const BANKS = ['axis', 'hdfc', 'sbi', 'pnb', 'bom'];
const SEVERITIES = ['Low', 'Medium', 'High', 'Critical'];
const STATUSES = ['Open', 'Under Review', 'Resolved'];

const severityColor = (s) => ({ Critical: '#ef4444', High: '#f59e0b', Medium: '#d4af37', Low: '#64748b' }[s] || '#64748b');

const statusBadge = (status) => {
  const map = {
    Open:          { bg: 'rgba(239,68,68,0.1)',  color: '#ef4444', border: 'rgba(239,68,68,0.2)' },
    'Under Review':{ bg: 'rgba(212,175,55,0.1)', color: '#d4af37', border: 'rgba(212,175,55,0.2)' },
    Resolved:      { bg: 'rgba(16,185,129,0.1)', color: '#10b981', border: 'rgba(16,185,129,0.2)' },
  };
  const s = map[status] || map.Open;
  return (
    <span style={{ padding: '2px 8px', borderRadius: 4, fontSize: 10, fontWeight: 700,
      textTransform: 'uppercase', background: s.bg, color: s.color, border: `1px solid ${s.border}` }}>
      {status}
    </span>
  );
};

export default function EscalationTracker() {
  const [escalations, setEscalations] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [showNew, setShowNew] = useState(false);
  const [selected, setSelected] = useState(null);
  const [form, setForm] = useState({ bank_id: '', account_id: '', case_summary: '', severity: 'High', assigned_officer: '' });
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState('');
  const [statusUpdate, setStatusUpdate] = useState({ status: '', resolution_notes: '' });
  const [statusError, setStatusError] = useState('');
  const [statusSaving, setStatusSaving] = useState(false);

  const fetchEscalations = () => {
    setLoading(true);
    api.get('/escalations')
      .then(r => setEscalations(r.data.escalations || []))
      .catch(e => setError(e.message || 'Failed to load escalations'))
      .finally(() => setLoading(false));
  };

  useEffect(() => { fetchEscalations(); }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!form.bank_id || !form.account_id || !form.case_summary || !form.assigned_officer) {
      setFormError('All fields are required.'); return;
    }
    setSubmitting(true); setFormError('');
    try {
      await api.post('/escalations', form);
      setShowNew(false);
      setForm({ bank_id: '', account_id: '', case_summary: '', severity: 'High', assigned_officer: '' });
      fetchEscalations();
    } catch (err) {
      setFormError(err.response?.data?.error || 'Failed to create escalation.');
    } finally { setSubmitting(false); }
  };

  const handleStatusUpdate = async (id) => {
    if (!statusUpdate.status) { setStatusError('Select a status.'); return; }
    if (statusUpdate.status === 'Resolved' && !statusUpdate.resolution_notes.trim()) {
      setStatusError('Resolution notes are required when resolving.'); return;
    }
    setStatusSaving(true); setStatusError('');
    try {
      await api.put(`/escalations/${id}/status`, statusUpdate);
      setSelected(null);
      setStatusUpdate({ status: '', resolution_notes: '' });
      fetchEscalations();
    } catch (err) {
      setStatusError(err.response?.data?.error || 'Failed to update status.');
    } finally { setStatusSaving(false); }
  };

  const counts = {
    Open: escalations.filter(e => e.status === 'Open').length,
    'Under Review': escalations.filter(e => e.status === 'Under Review').length,
    Resolved: escalations.filter(e => e.status === 'Resolved').length,
  };

  return (
    <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.4 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 28 }}>
        <div>
          <h1 style={{ fontSize: 28, fontWeight: 900 }}>Escalation Tracker</h1>
          <p style={{ color: 'var(--text-secondary)', marginTop: 4 }}>Monitor and manage escalated cases from member banks.</p>
        </div>
        <button className="btn btn-primary" onClick={() => setShowNew(true)}>
          <Plus size={16} /> New Escalation
        </button>
      </div>

      {/* Summary cards */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 16, marginBottom: 24 }}>
        {[
          { label: 'Open', count: counts.Open, color: '#ef4444', icon: AlertTriangle },
          { label: 'Under Review', count: counts['Under Review'], color: '#d4af37', icon: Clock },
          { label: 'Resolved', count: counts.Resolved, color: '#10b981', icon: CheckCircle2 },
        ].map(s => (
          <div key={s.label} className="glass-card" style={{ padding: 20, display: 'flex', alignItems: 'center', gap: 16 }}>
            <div style={{ background: `${s.color}22`, padding: 12, borderRadius: 10 }}>
              <s.icon size={22} color={s.color} />
            </div>
            <div>
              <div style={{ fontSize: 26, fontWeight: 800, color: s.color }}>{s.count}</div>
              <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>{s.label}</div>
            </div>
          </div>
        ))}
      </div>

      {/* Table */}
      <div className="glass-card" style={{ overflow: 'hidden' }}>
        {loading ? (
          <div style={{ padding: 40, textAlign: 'center', color: 'var(--text-muted)' }}>Loading escalations...</div>
        ) : error ? (
          <div style={{ padding: 40, textAlign: 'center', color: 'var(--danger)' }}>{error}</div>
        ) : escalations.length === 0 ? (
          <div style={{ padding: 40, textAlign: 'center', color: 'var(--text-muted)' }}>No escalations found.</div>
        ) : (
          <table className="data-table">
            <thead>
              <tr>
                {['Escalation ID', 'Bank', 'Account ID', 'Severity', 'Status', 'Assigned Officer', 'Escalated Date', 'Actions'].map(h => (
                  <th key={h}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {escalations.map(esc => (
                <tr key={esc.id}>
                  <td style={{ fontFamily: 'monospace', fontSize: 12, color: 'var(--primary)' }}>{esc.id}</td>
                  <td style={{ fontWeight: 600, textTransform: 'uppercase' }}>{esc.bank_id}</td>
                  <td style={{ fontFamily: 'monospace', fontSize: 12 }}>{esc.account_id}</td>
                  <td><span style={{ color: severityColor(esc.severity), fontWeight: 700, fontSize: 12 }}>{esc.severity}</span></td>
                  <td>{statusBadge(esc.status)}</td>
                  <td style={{ fontSize: 13 }}>{esc.assigned_officer || '—'}</td>
                  <td style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                    {esc.escalated_at ? new Date(esc.escalated_at).toLocaleDateString() : '—'}
                  </td>
                  <td>
                    <button
                      onClick={() => { setSelected(esc); setStatusUpdate({ status: esc.status, resolution_notes: esc.resolution_notes || '' }); setStatusError(''); }}
                      style={{ background: 'rgba(212,175,55,0.1)', border: '1px solid var(--border)', borderRadius: 6,
                        padding: '4px 10px', color: 'var(--primary)', cursor: 'pointer', fontSize: 11, fontWeight: 600,
                        display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                      Details <ChevronRight size={12} />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {/* Detail / Status Update Panel */}
      <AnimatePresence>
        {selected && (
          <motion.div
            initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
            style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.7)', zIndex: 1000,
              display: 'flex', alignItems: 'center', justifyContent: 'center' }}
            onClick={e => e.target === e.currentTarget && setSelected(null)}
          >
            <motion.div
              initial={{ scale: 0.9, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} exit={{ scale: 0.9, opacity: 0 }}
              className="glass-card" style={{ width: 560, padding: 32, maxHeight: '85vh', overflowY: 'auto' }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 24 }}>
                <div>
                  <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>ESCALATION</div>
                  <div style={{ fontSize: 20, fontWeight: 800, color: 'var(--primary)' }}>{selected.id}</div>
                </div>
                <button onClick={() => setSelected(null)} style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--text-muted)' }}>
                  <X size={20} />
                </button>
              </div>

              {/* Timeline */}
              <div style={{ marginBottom: 24 }}>
                <div style={{ fontSize: 11, color: 'var(--text-muted)', marginBottom: 12 }}>TIMELINE</div>
                <div style={{ display: 'flex', flexDirection: 'column', gap: 0 }}>
                  {[
                    { label: 'Escalated', date: selected.escalated_at, color: '#ef4444' },
                    { label: 'Under Review', date: selected.status !== 'Open' ? selected.escalated_at : null, color: '#d4af37' },
                    { label: 'Resolved', date: selected.resolved_at, color: '#10b981' },
                  ].map((t, i) => (
                    <div key={t.label} style={{ display: 'flex', alignItems: 'flex-start', gap: 12 }}>
                      <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
                        <div style={{ width: 10, height: 10, borderRadius: '50%', background: t.date ? t.color : 'rgba(255,255,255,0.1)', marginTop: 4 }} />
                        {i < 2 && <div style={{ width: 2, height: 28, background: 'rgba(255,255,255,0.08)' }} />}
                      </div>
                      <div style={{ paddingBottom: 16 }}>
                        <div style={{ fontSize: 12, fontWeight: 600, color: t.date ? t.color : 'var(--text-muted)' }}>{t.label}</div>
                        <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>
                          {t.date ? new Date(t.date).toLocaleString() : 'Pending'}
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Details */}
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12, marginBottom: 24 }}>
                {[
                  { label: 'Bank', value: selected.bank_id?.toUpperCase() },
                  { label: 'Account ID', value: selected.account_id },
                  { label: 'Severity', value: selected.severity },
                  { label: 'Assigned Officer', value: selected.assigned_officer || '—' },
                ].map(m => (
                  <div key={m.label} style={{ padding: 12, background: 'rgba(255,255,255,0.03)', borderRadius: 8, border: '1px solid rgba(255,255,255,0.05)' }}>
                    <div style={{ fontSize: 10, color: 'var(--text-muted)', marginBottom: 4 }}>{m.label}</div>
                    <div style={{ fontWeight: 600, fontSize: 13 }}>{m.value}</div>
                  </div>
                ))}
              </div>

              {selected.case_summary && (
                <div style={{ marginBottom: 24, padding: 14, background: 'rgba(255,255,255,0.03)', borderRadius: 8, border: '1px solid rgba(255,255,255,0.05)' }}>
                  <div style={{ fontSize: 10, color: 'var(--text-muted)', marginBottom: 6 }}>CASE SUMMARY</div>
                  <div style={{ fontSize: 13, lineHeight: 1.6 }}>{selected.case_summary}</div>
                </div>
              )}

              {/* Status Update */}
              {selected.status !== 'Resolved' && (
                <div>
                  <div style={{ fontSize: 11, color: 'var(--text-muted)', marginBottom: 12 }}>UPDATE STATUS</div>
                  <div style={{ display: 'grid', gap: 12 }}>
                    <select value={statusUpdate.status} onChange={e => setStatusUpdate(p => ({ ...p, status: e.target.value }))}
                      style={{ width: '100%', background: 'rgba(255,255,255,0.05)', border: '1px solid var(--border)',
                        padding: '10px 12px', borderRadius: 8, color: '#fff', fontSize: 13 }}>
                      <option value="">Select new status...</option>
                      {STATUSES.filter(s => s !== selected.status).map(s => <option key={s} value={s}>{s}</option>)}
                    </select>

                    {statusUpdate.status === 'Resolved' && (
                      <textarea value={statusUpdate.resolution_notes}
                        onChange={e => setStatusUpdate(p => ({ ...p, resolution_notes: e.target.value }))}
                        rows={3} placeholder="Resolution notes (required)..."
                        style={{ width: '100%', background: 'rgba(255,255,255,0.05)', border: '1px solid var(--border)',
                          padding: '10px 12px', borderRadius: 8, color: '#fff', fontSize: 13, resize: 'vertical' }} />
                    )}

                    {statusError && (
                      <div style={{ padding: '8px 12px', background: 'rgba(239,68,68,0.1)', border: '1px solid rgba(239,68,68,0.2)',
                        borderRadius: 8, color: '#ef4444', fontSize: 12 }}>{statusError}</div>
                    )}

                    <button className="btn btn-primary" disabled={statusSaving} onClick={() => handleStatusUpdate(selected.id)}>
                      {statusSaving ? <Loader2 size={14} className="spin" /> : <CheckCircle2 size={14} />}
                      {statusSaving ? 'Saving...' : 'Update Status'}
                    </button>
                  </div>
                </div>
              )}
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* New Escalation Modal */}
      <AnimatePresence>
        {showNew && (
          <motion.div
            initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
            style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.7)', zIndex: 1000,
              display: 'flex', alignItems: 'center', justifyContent: 'center' }}
            onClick={e => e.target === e.currentTarget && setShowNew(false)}
          >
            <motion.div
              initial={{ scale: 0.9, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} exit={{ scale: 0.9, opacity: 0 }}
              className="glass-card" style={{ width: 520, padding: 32 }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 24 }}>
                <h2 style={{ fontSize: 20, fontWeight: 800 }}>New Escalation</h2>
                <button onClick={() => setShowNew(false)} style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--text-muted)' }}>
                  <X size={20} />
                </button>
              </div>

              <form onSubmit={handleSubmit} style={{ display: 'grid', gap: 16 }}>
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16 }}>
                  <div>
                    <label style={{ fontSize: 11, color: 'var(--text-muted)', display: 'block', marginBottom: 6 }}>BANK</label>
                    <select value={form.bank_id} onChange={e => setForm(p => ({ ...p, bank_id: e.target.value }))}
                      style={{ width: '100%', background: 'rgba(255,255,255,0.05)', border: '1px solid var(--border)',
                        padding: '10px 12px', borderRadius: 8, color: '#fff', fontSize: 13 }}>
                      <option value="">Select bank...</option>
                      {BANKS.map(b => <option key={b} value={b}>{b.toUpperCase()}</option>)}
                    </select>
                  </div>
                  <div>
                    <label style={{ fontSize: 11, color: 'var(--text-muted)', display: 'block', marginBottom: 6 }}>SEVERITY</label>
                    <select value={form.severity} onChange={e => setForm(p => ({ ...p, severity: e.target.value }))}
                      style={{ width: '100%', background: 'rgba(255,255,255,0.05)', border: '1px solid var(--border)',
                        padding: '10px 12px', borderRadius: 8, color: '#fff', fontSize: 13 }}>
                      {SEVERITIES.map(s => <option key={s} value={s}>{s}</option>)}
                    </select>
                  </div>
                </div>

                <div>
                  <label style={{ fontSize: 11, color: 'var(--text-muted)', display: 'block', marginBottom: 6 }}>ACCOUNT ID</label>
                  <input value={form.account_id} onChange={e => setForm(p => ({ ...p, account_id: e.target.value }))}
                    placeholder="e.g. HDFC001234"
                    style={{ width: '100%', background: 'rgba(255,255,255,0.05)', border: '1px solid var(--border)',
                      padding: '10px 12px', borderRadius: 8, color: '#fff', fontSize: 13 }} />
                </div>

                <div>
                  <label style={{ fontSize: 11, color: 'var(--text-muted)', display: 'block', marginBottom: 6 }}>ASSIGNED OFFICER</label>
                  <input value={form.assigned_officer} onChange={e => setForm(p => ({ ...p, assigned_officer: e.target.value }))}
                    placeholder="Officer name..."
                    style={{ width: '100%', background: 'rgba(255,255,255,0.05)', border: '1px solid var(--border)',
                      padding: '10px 12px', borderRadius: 8, color: '#fff', fontSize: 13 }} />
                </div>

                <div>
                  <label style={{ fontSize: 11, color: 'var(--text-muted)', display: 'block', marginBottom: 6 }}>CASE SUMMARY</label>
                  <textarea value={form.case_summary} onChange={e => setForm(p => ({ ...p, case_summary: e.target.value }))}
                    rows={3} placeholder="Brief summary of the escalated case..."
                    style={{ width: '100%', background: 'rgba(255,255,255,0.05)', border: '1px solid var(--border)',
                      padding: '10px 12px', borderRadius: 8, color: '#fff', fontSize: 13, resize: 'vertical' }} />
                </div>

                {formError && (
                  <div style={{ padding: '10px 14px', background: 'rgba(239,68,68,0.1)', border: '1px solid rgba(239,68,68,0.2)',
                    borderRadius: 8, color: '#ef4444', fontSize: 13 }}>{formError}</div>
                )}

                <div style={{ display: 'flex', gap: 12, justifyContent: 'flex-end', marginTop: 8 }}>
                  <button type="button" onClick={() => setShowNew(false)}
                    style={{ padding: '10px 20px', borderRadius: 8, background: 'rgba(255,255,255,0.05)',
                      border: '1px solid var(--border)', color: 'var(--text-secondary)', cursor: 'pointer', fontWeight: 600 }}>
                    Cancel
                  </button>
                  <button type="submit" className="btn btn-primary" disabled={submitting}>
                    <AlertTriangle size={14} /> {submitting ? 'Creating...' : 'Create Escalation'}
                  </button>
                </div>
              </form>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </motion.div>
  );
}
