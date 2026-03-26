import { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Plus, Trash2, ToggleLeft, ToggleRight, Shield, Zap, AlertTriangle, Info } from 'lucide-react';
import api from '../api';

const FIELD_LABELS = {
  amount: 'Transaction Amount',
  risk_score: 'Risk Score',
  balance_after: 'Account Balance',
  tx_count: 'Transaction Count',
};

const OP_LABELS = { '>': 'greater than', '<': 'less than', '>=': '≥', '<=': '≤', '==': 'equals' };

const SEVERITY_META = {
  critical: { color: 'var(--danger)', bg: 'rgba(220,38,38,0.1)', icon: <AlertTriangle size={12} /> },
  high:     { color: '#fbbf24',       bg: 'rgba(245,158,11,0.1)', icon: <Zap size={12} /> },
  medium:   { color: '#a5b4fc',       bg: 'rgba(99,102,241,0.1)', icon: <Shield size={12} /> },
  low:      { color: '#34d399',       bg: 'rgba(16,185,129,0.1)', icon: <Info size={12} /> },
};

export default function Rules() {
  const [rules, setRules] = useState([]);
  const [showAdd, setShowAdd] = useState(false);
  const [form, setForm] = useState({ rule_name: '', field: 'amount', operator: '>', threshold: '', severity: 'high' });
  const [toggling, setToggling] = useState(null);
  const user = JSON.parse(localStorage.getItem('bank_user') || '{}');

  const fetchRules = () => api.get('/rules').then(r => setRules(r.data.rules || []));
  useEffect(() => { fetchRules(); }, []);

  const create = async (e) => {
    e.preventDefault();
    await api.post('/rules', { ...form, threshold: parseFloat(form.threshold) });
    setShowAdd(false);
    setForm({ rule_name: '', field: 'amount', operator: '>', threshold: '', severity: 'high' });
    fetchRules();
  };

  const toggle = async (id) => {
    setToggling(id);
    await api.post(`/rules/${id}/toggle`);
    await fetchRules();
    setToggling(null);
  };

  const deleteRule = async (id) => {
    if (!confirm('Delete this rule?')) return;
    await api.delete(`/rules/${id}`);
    fetchRules();
  };

  const activeCount = rules.filter(r => r.is_active).length;

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Fraud Rules Engine</h1>
          <div style={{ fontSize: 13, color: 'var(--text-secondary)', marginTop: 4 }}>
            {rules.length} rules · {activeCount} active
          </div>
        </div>
        {user.role === 'admin' && (
          <button className="btn btn-primary btn-sm" onClick={() => setShowAdd(!showAdd)}>
            <Plus size={14} /> New Rule
          </button>
        )}
      </div>

      {/* Stats */}
      <div style={{ display: 'flex', gap: 12, marginBottom: 20 }}>
        {Object.entries(SEVERITY_META).map(([sev, meta]) => {
          const count = rules.filter(r => r.severity === sev).length;
          return (
            <div key={sev} className="glass-card" style={{ flex: 1, padding: '12px 16px', borderLeft: `3px solid ${meta.color}` }}>
              <div style={{ fontSize: 20, fontWeight: 800, color: meta.color }}>{count}</div>
              <div style={{ fontSize: 11, color: 'var(--text-secondary)', textTransform: 'capitalize', marginTop: 2 }}>{sev} rules</div>
            </div>
          );
        })}
      </div>

      {/* Add Rule Form */}
      <AnimatePresence>
        {showAdd && (
          <motion.div className="glass-card" initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -10 }} style={{ marginBottom: 20 }}>
            <div style={{ fontSize: 13, fontWeight: 700, marginBottom: 16, color: 'var(--accent-light)', display: 'flex', alignItems: 'center', gap: 8 }}>
              <Shield size={14} /> Create Custom Rule
            </div>
            <form onSubmit={create} style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 12 }}>
              <input className="input" placeholder="Rule Name *" value={form.rule_name} onChange={e => setForm({ ...form, rule_name: e.target.value })} required />
              <select className="input" value={form.field} onChange={e => setForm({ ...form, field: e.target.value })}>
                {Object.entries(FIELD_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
              </select>
              <select className="input" value={form.operator} onChange={e => setForm({ ...form, operator: e.target.value })}>
                {Object.entries(OP_LABELS).map(([k, v]) => <option key={k} value={k}>{k} ({v})</option>)}
              </select>
              <input className="input" type="number" placeholder="Threshold value *" value={form.threshold} onChange={e => setForm({ ...form, threshold: e.target.value })} required />
              <select className="input" value={form.severity} onChange={e => setForm({ ...form, severity: e.target.value })}>
                <option value="critical">Critical</option>
                <option value="high">High</option>
                <option value="medium">Medium</option>
                <option value="low">Low</option>
              </select>
              <div style={{ display: 'flex', gap: 8 }}>
                <button type="button" className="btn btn-ghost" style={{ flex: 1 }} onClick={() => setShowAdd(false)}>Cancel</button>
                <button type="submit" className="btn btn-success" style={{ flex: 1 }}>Create</button>
              </div>
            </form>
            {/* Preview */}
            {form.rule_name && form.threshold && (
              <div style={{ marginTop: 14, padding: '10px 14px', background: 'rgba(99,102,241,0.06)', borderRadius: 8, border: '1px solid rgba(99,102,241,0.15)', fontSize: 12, color: 'var(--text-secondary)' }}>
                Preview: If <strong style={{ color: 'var(--accent-light)' }}>{FIELD_LABELS[form.field]}</strong> {OP_LABELS[form.operator]} <strong style={{ color: 'var(--text-primary)' }}>{parseFloat(form.threshold || 0).toLocaleString()}</strong> → trigger <span className={`badge badge-${form.severity}`}>{form.severity}</span> alert
              </div>
            )}
          </motion.div>
        )}
      </AnimatePresence>

      {/* Rules List */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
        <AnimatePresence>
          {rules.map((r, i) => {
            const meta = SEVERITY_META[r.severity] || SEVERITY_META.medium;
            return (
              <motion.div key={r.rule_id} className="glass-card" layout
                initial={{ opacity: 0, x: -20 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: 20 }}
                transition={{ delay: i * 0.04 }}
                style={{
                  padding: '18px 22px',
                  borderLeft: `3px solid ${r.is_active ? meta.color : 'var(--border)'}`,
                  opacity: r.is_active ? 1 : 0.55,
                  transition: 'opacity 0.3s, border-color 0.3s',
                }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <div style={{ flex: 1 }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 6 }}>
                      <span style={{ fontWeight: 700, fontSize: 14 }}>{r.rule_name}</span>
                      <span className={`badge badge-${r.severity}`} style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
                        {meta.icon} {r.severity}
                      </span>
                      {!r.is_active && <span className="tag" style={{ fontSize: 10 }}>Disabled</span>}
                    </div>
                    <div style={{ fontSize: 13, color: 'var(--text-secondary)', marginBottom: 4 }}>
                      If <strong style={{ color: 'var(--accent-light)' }}>{FIELD_LABELS[r.field] || r.field}</strong>{' '}
                      <span style={{ color: 'var(--text-muted)' }}>{OP_LABELS[r.operator] || r.operator}</span>{' '}
                      <strong style={{ color: 'var(--text-primary)' }}>{(r.threshold || 0).toLocaleString()}</strong>
                      {' '}→ trigger <span className={`badge badge-${r.severity}`}>{r.severity}</span> alert
                    </div>
                    <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>
                      Created by {r.created_by} · {r.created_at?.slice(0, 10)}
                    </div>
                  </div>

                  <div style={{ display: 'flex', gap: 8, alignItems: 'center', marginLeft: 16 }}>
                    <button className="btn btn-ghost btn-sm" title={r.is_active ? 'Disable rule' : 'Enable rule'}
                      onClick={() => toggle(r.rule_id)}
                      disabled={toggling === r.rule_id}
                      style={{ padding: '8px 10px' }}>
                      {toggling === r.rule_id ? (
                        <div style={{ width: 16, height: 16, border: '2px solid var(--accent)', borderTopColor: 'transparent', borderRadius: '50%', animation: 'spin-slow 0.8s linear infinite' }} />
                      ) : r.is_active ? (
                        <ToggleRight size={22} color="var(--success)" />
                      ) : (
                        <ToggleLeft size={22} color="var(--text-muted)" />
                      )}
                    </button>
                    {user.role === 'admin' && (
                      <button className="btn btn-danger btn-sm" style={{ padding: '8px 10px' }} onClick={() => deleteRule(r.rule_id)}>
                        <Trash2 size={13} />
                      </button>
                    )}
                  </div>
                </div>
              </motion.div>
            );
          })}
        </AnimatePresence>

        {rules.length === 0 && (
          <div className="glass-card">
            <div className="empty-state">
              <Shield size={36} />
              <p>No custom rules yet</p>
              {user.role === 'admin' && <button className="btn btn-primary btn-sm" onClick={() => setShowAdd(true)}>Create First Rule</button>}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
