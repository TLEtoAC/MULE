import { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Send, Plus, X, CheckCircle2, Clock, AlertTriangle } from 'lucide-react';
import api from '../api';

const BANKS = ['axis', 'hdfc', 'sbi', 'pnb', 'bom'];
const PRIORITIES = ['Low', 'Medium', 'High', 'Critical'];

const statusBadge = (status) => {
  const map = {
    Acknowledged: { bg: 'rgba(16,185,129,0.1)', color: '#10b981', border: 'rgba(16,185,129,0.2)' },
    Overdue:      { bg: 'rgba(239,68,68,0.1)',  color: '#ef4444', border: 'rgba(239,68,68,0.2)' },
    Sent:         { bg: 'rgba(212,175,55,0.1)', color: '#d4af37', border: 'rgba(212,175,55,0.2)' },
  };
  const s = map[status] || map.Sent;
  return (
    <span style={{ padding: '2px 8px', borderRadius: 4, fontSize: 10, fontWeight: 700,
      textTransform: 'uppercase', background: s.bg, color: s.color, border: `1px solid ${s.border}` }}>
      {status}
    </span>
  );
};

const priorityColor = (p) => ({ Critical: '#ef4444', High: '#f59e0b', Medium: '#d4af37', Low: '#64748b' }[p] || '#64748b');

export default function DirectiveInbox() {
  const [directives, setDirectives] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [showModal, setShowModal] = useState(false);
  const [form, setForm] = useState({ bank_id: '', subject: '', body: '', priority: 'Medium', due_date: '' });
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState('');
  const [ackLoading, setAckLoading] = useState({});

  const fetchDirectives = () => {
    setLoading(true);
    api.get('/directives')
      .then(r => setDirectives(r.data.directives || []))
      .catch(e => setError(e.message || 'Failed to load directives'))
      .finally(() => setLoading(false));
  };

  useEffect(() => { fetchDirectives(); }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!form.bank_id || !form.subject || !form.body || !form.due_date) {
      setFormError('All fields are required.'); return;
    }
    setSubmitting(true); setFormError('');
    try {
      await api.post('/directives', form);
      setShowModal(false);
      setForm({ bank_id: '', subject: '', body: '', priority: 'Medium', due_date: '' });
      fetchDirectives();
    } catch (err) {
      setFormError(err.response?.data?.error || 'Failed to send directive.');
    } finally { setSubmitting(false); }
  };

  const handleAcknowledge = async (id) => {
    setAckLoading(p => ({ ...p, [id]: true }));
    try {
      await api.put(`/directives/${id}/acknowledge`);
      fetchDirectives();
    } catch { /* ignore */ }
    finally { setAckLoading(p => ({ ...p, [id]: false })); }
  };

  return (
    <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.4 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 28 }}>
        <div>
          <h1 style={{ fontSize: 28, fontWeight: 900 }}>Directive Inbox</h1>
          <p style={{ color: 'var(--text-secondary)', marginTop: 4 }}>Issue and track regulatory directives to member banks.</p>
        </div>
        <button className="btn btn-primary" onClick={() => setShowModal(true)}>
          <Plus size={16} /> New Directive
        </button>
      </div>

      {/* Stats row */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 16, marginBottom: 24 }}>
        {[
          { label: 'Total Sent', value: directives.length, icon: Send, color: 'var(--primary)' },
          { label: 'Overdue', value: directives.filter(d => d.status === 'Overdue').length, icon: AlertTriangle, color: '#ef4444' },
          { label: 'Acknowledged', value: directives.filter(d => d.status === 'Acknowledged').length, icon: CheckCircle2, color: '#10b981' },
        ].map(s => (
          <div key={s.label} className="glass-card" style={{ padding: 20, display: 'flex', alignItems: 'center', gap: 16 }}>
            <div style={{ background: `${s.color}22`, padding: 12, borderRadius: 10 }}>
              <s.icon size={22} color={s.color} />
            </div>
            <div>
              <div style={{ fontSize: 26, fontWeight: 800, color: s.color }}>{s.value}</div>
              <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>{s.label}</div>
            </div>
          </div>
        ))}
      </div>

      {/* Table */}
      <div className="glass-card" style={{ overflow: 'hidden' }}>
        {loading ? (
          <div style={{ padding: 40, textAlign: 'center', color: 'var(--text-muted)' }}>Loading directives...</div>
        ) : error ? (
          <div style={{ padding: 40, textAlign: 'center', color: 'var(--danger)' }}>{error}</div>
        ) : directives.length === 0 ? (
          <div style={{ padding: 40, textAlign: 'center', color: 'var(--text-muted)' }}>No directives issued yet.</div>
        ) : (
          <table className="data-table">
            <thead>
              <tr>
                {['Directive ID', 'Target Bank', 'Subject', 'Priority', 'Status', 'Sent Date', 'Due Date', 'Action'].map(h => (
                  <th key={h}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {directives.map(d => (
                <tr key={d.id}>
                  <td style={{ fontFamily: 'monospace', fontSize: 12, color: 'var(--primary)' }}>{d.id}</td>
                  <td style={{ fontWeight: 600, textTransform: 'uppercase' }}>{d.bank_id}</td>
                  <td style={{ maxWidth: 200, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{d.subject}</td>
                  <td><span style={{ color: priorityColor(d.priority), fontWeight: 700, fontSize: 12 }}>{d.priority}</span></td>
                  <td>{statusBadge(d.status)}</td>
                  <td style={{ fontSize: 12, color: 'var(--text-muted)' }}>{d.sent_at ? new Date(d.sent_at).toLocaleDateString() : '—'}</td>
                  <td style={{ fontSize: 12, color: d.status === 'Overdue' ? '#ef4444' : 'var(--text-muted)' }}>
                    {d.due_date ? new Date(d.due_date).toLocaleDateString() : '—'}
                  </td>
                  <td>
                    {d.status !== 'Acknowledged' ? (
                      <button
                        className="btn btn-primary btn-sm"
                        style={{ fontSize: 11, padding: '4px 10px' }}
                        disabled={ackLoading[d.id]}
                        onClick={() => handleAcknowledge(d.id)}
                      >
                        <CheckCircle2 size={12} />
                        {ackLoading[d.id] ? 'Saving...' : 'Acknowledge'}
                      </button>
                    ) : (
                      <span style={{ fontSize: 11, color: '#10b981' }}>✓ Done</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {/* New Directive Modal */}
      <AnimatePresence>
        {showModal && (
          <motion.div
            initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
            style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.7)', zIndex: 1000,
              display: 'flex', alignItems: 'center', justifyContent: 'center' }}
            onClick={e => e.target === e.currentTarget && setShowModal(false)}
          >
            <motion.div
              initial={{ scale: 0.9, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} exit={{ scale: 0.9, opacity: 0 }}
              className="glass-card" style={{ width: 520, padding: 32 }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 24 }}>
                <h2 style={{ fontSize: 20, fontWeight: 800 }}>Issue New Directive</h2>
                <button onClick={() => setShowModal(false)} style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--text-muted)' }}>
                  <X size={20} />
                </button>
              </div>

              <form onSubmit={handleSubmit} style={{ display: 'grid', gap: 16 }}>
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16 }}>
                  <div>
                    <label style={{ fontSize: 11, color: 'var(--text-muted)', display: 'block', marginBottom: 6 }}>TARGET BANK</label>
                    <select value={form.bank_id} onChange={e => setForm(p => ({ ...p, bank_id: e.target.value }))}
                      style={{ width: '100%', background: 'rgba(255,255,255,0.05)', border: '1px solid var(--border)',
                        padding: '10px 12px', borderRadius: 8, color: '#fff', fontSize: 13 }}>
                      <option value="">Select bank...</option>
                      {BANKS.map(b => <option key={b} value={b}>{b.toUpperCase()}</option>)}
                    </select>
                  </div>
                  <div>
                    <label style={{ fontSize: 11, color: 'var(--text-muted)', display: 'block', marginBottom: 6 }}>PRIORITY</label>
                    <select value={form.priority} onChange={e => setForm(p => ({ ...p, priority: e.target.value }))}
                      style={{ width: '100%', background: 'rgba(255,255,255,0.05)', border: '1px solid var(--border)',
                        padding: '10px 12px', borderRadius: 8, color: '#fff', fontSize: 13 }}>
                      {PRIORITIES.map(p => <option key={p} value={p}>{p}</option>)}
                    </select>
                  </div>
                </div>

                <div>
                  <label style={{ fontSize: 11, color: 'var(--text-muted)', display: 'block', marginBottom: 6 }}>SUBJECT</label>
                  <input value={form.subject} onChange={e => setForm(p => ({ ...p, subject: e.target.value }))}
                    placeholder="Directive subject..."
                    style={{ width: '100%', background: 'rgba(255,255,255,0.05)', border: '1px solid var(--border)',
                      padding: '10px 12px', borderRadius: 8, color: '#fff', fontSize: 13 }} />
                </div>

                <div>
                  <label style={{ fontSize: 11, color: 'var(--text-muted)', display: 'block', marginBottom: 6 }}>BODY</label>
                  <textarea value={form.body} onChange={e => setForm(p => ({ ...p, body: e.target.value }))}
                    rows={4} placeholder="Directive body / instructions..."
                    style={{ width: '100%', background: 'rgba(255,255,255,0.05)', border: '1px solid var(--border)',
                      padding: '10px 12px', borderRadius: 8, color: '#fff', fontSize: 13, resize: 'vertical' }} />
                </div>

                <div>
                  <label style={{ fontSize: 11, color: 'var(--text-muted)', display: 'block', marginBottom: 6 }}>DUE DATE</label>
                  <input type="date" value={form.due_date} onChange={e => setForm(p => ({ ...p, due_date: e.target.value }))}
                    style={{ width: '100%', background: 'rgba(255,255,255,0.05)', border: '1px solid var(--border)',
                      padding: '10px 12px', borderRadius: 8, color: '#fff', fontSize: 13 }} />
                </div>

                {formError && (
                  <div style={{ padding: '10px 14px', background: 'rgba(239,68,68,0.1)', border: '1px solid rgba(239,68,68,0.2)',
                    borderRadius: 8, color: '#ef4444', fontSize: 13 }}>
                    {formError}
                  </div>
                )}

                <div style={{ display: 'flex', gap: 12, justifyContent: 'flex-end', marginTop: 8 }}>
                  <button type="button" onClick={() => setShowModal(false)}
                    style={{ padding: '10px 20px', borderRadius: 8, background: 'rgba(255,255,255,0.05)',
                      border: '1px solid var(--border)', color: 'var(--text-secondary)', cursor: 'pointer', fontWeight: 600 }}>
                    Cancel
                  </button>
                  <button type="submit" className="btn btn-primary" disabled={submitting}>
                    <Send size={14} /> {submitting ? 'Sending...' : 'Send Directive'}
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
