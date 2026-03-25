import { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import { Search, Plus, Trash2, Eye, Filter, TrendingUp, Users, ShieldAlert, RefreshCw } from 'lucide-react';
import api from '../api';

const RISK_TIERS = ['All', 'Critical', 'High', 'Medium', 'Low'];
const TIER_COLORS = { Critical: 'critical', High: 'high', Medium: 'medium', Low: 'low' };

function SkeletonRow() {
  return (
    <tr>
      {[...Array(7)].map((_, i) => (
        <td key={i}><div style={{ height: 14, background: 'rgba(255,255,255,0.04)', borderRadius: 4, width: i === 0 ? 120 : i === 1 ? 140 : 80, animation: 'shimmer 1.5s ease-in-out infinite' }} /></td>
      ))}
    </tr>
  );
}

export default function Accounts() {
  const navigate = useNavigate();
  const [accounts, setAccounts] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const [riskFilter, setRiskFilter] = useState('All');
  const [muleOnly, setMuleOnly] = useState(false);
  const [loading, setLoading] = useState(false);
  const [showAdd, setShowAdd] = useState(false);
  const [form, setForm] = useState({ account_id: '', customer_id: '', name: '', phone_number: '', account_type: 'savings', branch_code: '' });
  const user = JSON.parse(localStorage.getItem('bank_user') || '{}');
  const PER_PAGE = 30;

  const fetchAccounts = useCallback(() => {
    setLoading(true);
    const params = { page, per_page: PER_PAGE, search };
    if (riskFilter !== 'All') params.risk = riskFilter;
    if (muleOnly) params.mule = 1;
    api.get('/accounts', { params })
      .then(r => { setAccounts(r.data.accounts || []); setTotal(r.data.total || 0); })
      .finally(() => setLoading(false));
  }, [page, search, riskFilter, muleOnly]);

  useEffect(() => { fetchAccounts(); }, [fetchAccounts]);

  const addAccount = async (e) => {
    e.preventDefault();
    try {
      await api.post('/accounts', form);
      setShowAdd(false);
      setForm({ account_id: '', customer_id: '', name: '', phone_number: '', account_type: 'savings', branch_code: '' });
      fetchAccounts();
    } catch (err) { alert(err.response?.data?.error || 'Failed'); }
  };

  const deleteAccount = async (id, e) => {
    e.stopPropagation();
    if (!confirm(`Delete account ${id}? This cannot be undone.`)) return;
    try { await api.delete(`/accounts/${id}`); fetchAccounts(); } catch (err) { alert(err.response?.data?.error || 'Failed'); }
  };

  const totalPages = Math.ceil(total / PER_PAGE);

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Accounts</h1>
          <div style={{ fontSize: 13, color: 'var(--text-secondary)', marginTop: 4 }}>
            {total.toLocaleString()} accounts · Page {page} of {totalPages || 1}
          </div>
        </div>
        <div style={{ display: 'flex', gap: 10, alignItems: 'center' }}>
          <div style={{ position: 'relative' }}>
            <Search size={15} style={{ position: 'absolute', left: 12, top: 11, color: 'var(--text-secondary)' }} />
            <input className="input" placeholder="Search ID, name, customer..." value={search}
              onChange={e => { setSearch(e.target.value); setPage(1); }}
              style={{ paddingLeft: 36, width: 280 }} />
          </div>
          <button className="btn btn-ghost btn-sm" onClick={fetchAccounts} title="Refresh">
            <RefreshCw size={14} style={{ animation: loading ? 'spin-slow 1s linear infinite' : 'none' }} />
          </button>
          {['admin', 'supervisor'].includes(user.role) && (
            <button className="btn btn-primary btn-sm" onClick={() => setShowAdd(!showAdd)}>
              <Plus size={14} /> Add Account
            </button>
          )}
        </div>
      </div>

      {/* Filter chips */}
      <div style={{ display: 'flex', gap: 8, marginBottom: 20, flexWrap: 'wrap', alignItems: 'center' }}>
        <Filter size={14} color="var(--text-muted)" />
        {RISK_TIERS.map(tier => (
          <button key={tier} onClick={() => { setRiskFilter(tier); setPage(1); }}
            className="btn btn-sm"
            style={{
              background: riskFilter === tier ? (tier === 'All' ? 'var(--accent)' : `var(--${TIER_COLORS[tier] || 'accent'})`) : 'transparent',
              color: riskFilter === tier ? 'white' : 'var(--text-secondary)',
              border: `1px solid ${riskFilter === tier ? 'transparent' : 'var(--border)'}`,
              opacity: riskFilter === tier ? 1 : 0.7,
            }}>
            {tier}
          </button>
        ))}
        <button onClick={() => { setMuleOnly(!muleOnly); setPage(1); }}
          className="btn btn-sm"
          style={{
            background: muleOnly ? 'rgba(239,68,68,0.2)' : 'transparent',
            color: muleOnly ? 'var(--danger)' : 'var(--text-secondary)',
            border: `1px solid ${muleOnly ? 'rgba(239,68,68,0.4)' : 'var(--border)'}`,
          }}>
          <ShieldAlert size={12} /> Mules Only
        </button>
      </div>

      {/* Add Account Form */}
      <AnimatePresence>
        {showAdd && (
          <motion.div className="glass-card" initial={{ opacity: 0, y: -10, height: 0 }} animate={{ opacity: 1, y: 0, height: 'auto' }}
            exit={{ opacity: 0, y: -10, height: 0 }} style={{ marginBottom: 20, overflow: 'hidden' }}>
            <div style={{ fontSize: 13, fontWeight: 700, marginBottom: 14, color: 'var(--accent-light)' }}>
              <Plus size={14} style={{ marginRight: 6 }} />New Account
            </div>
            <form onSubmit={addAccount} style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 12 }}>
              <input className="input" placeholder="Account ID" value={form.account_id} onChange={e => setForm({ ...form, account_id: e.target.value })} required />
              <input className="input" placeholder="Customer ID" value={form.customer_id} onChange={e => setForm({ ...form, customer_id: e.target.value })} required />
              <input className="input" placeholder="Full Name" value={form.name} onChange={e => setForm({ ...form, name: e.target.value })} required />
              <input className="input" placeholder="Phone Number" value={form.phone_number} onChange={e => setForm({ ...form, phone_number: e.target.value })} />
              <input className="input" placeholder="Branch Code" value={form.branch_code} onChange={e => setForm({ ...form, branch_code: e.target.value })} />
              <div style={{ display: 'flex', gap: 8 }}>
                <select className="input" value={form.account_type} onChange={e => setForm({ ...form, account_type: e.target.value })}>
                  <option value="savings">Savings</option>
                  <option value="current">Current</option>
                  <option value="salary">Salary</option>
                </select>
                <button type="submit" className="btn btn-success" style={{ whiteSpace: 'nowrap' }}>Add</button>
              </div>
            </form>
          </motion.div>
        )}
      </AnimatePresence>

      <motion.div className="glass-card" initial={{ opacity: 0 }} animate={{ opacity: 1 }} style={{ padding: 0, overflow: 'hidden' }}>
        <table className="data-table">
          <thead>
            <tr>
              <th>Account ID</th>
              <th>Name</th>
              <th>Branch</th>
              <th>Type</th>
              <th>Risk Score</th>
              <th>Risk Tier</th>
              <th>Status</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {loading ? (
              [...Array(8)].map((_, i) => <SkeletonRow key={i} />)
            ) : accounts.length === 0 ? (
              <tr><td colSpan={8}>
                <div className="empty-state">
                  <Users size={36} />
                  <p>No accounts found</p>
                </div>
              </td></tr>
            ) : accounts.map((a, i) => (
              <motion.tr key={a.account_id} initial={{ opacity: 0, x: -10 }} animate={{ opacity: 1, x: 0 }}
                transition={{ delay: i * 0.02 }} onClick={() => navigate(`/app/accounts/${a.account_id}`)}
                style={{
                  borderLeft: a.is_mule ? '3px solid var(--danger)' : a.risk_tier === 'Critical' ? '3px solid rgba(239,68,68,0.4)' : '3px solid transparent',
                  background: a.is_mule ? 'rgba(239,68,68,0.03)' : undefined,
                }}>
                <td style={{ fontWeight: 700, fontFamily: 'monospace', fontSize: 12, color: 'var(--accent-light)' }}>{a.account_id}</td>
                <td style={{ fontWeight: 500 }}>{a.name || '—'}</td>
                <td style={{ fontSize: 12, color: 'var(--text-secondary)' }}>{a.branch_code || '—'}</td>
                <td><span className="tag" style={{ fontSize: 10 }}>{a.account_type || 'savings'}</span></td>
                <td>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    <div style={{ flex: 1, height: 4, background: 'rgba(255,255,255,0.06)', borderRadius: 2, minWidth: 60 }}>
                      <div style={{
                        height: '100%', borderRadius: 2,
                        width: `${Math.min(a.final_risk_score || 0, 100)}%`,
                        background: (a.final_risk_score || 0) > 70 ? 'var(--danger)' : (a.final_risk_score || 0) > 40 ? 'var(--warning)' : 'var(--success)',
                        transition: 'width 0.8s ease',
                      }} />
                    </div>
                    <span style={{ fontSize: 12, fontWeight: 600, minWidth: 36 }}>
                      {a.final_risk_score != null ? a.final_risk_score.toFixed(1) : '—'}
                    </span>
                  </div>
                </td>
                <td>
                  {a.risk_tier ? (
                    <span className={`badge badge-${TIER_COLORS[a.risk_tier] || 'low'}`}>{a.risk_tier}</span>
                  ) : <span style={{ color: 'var(--text-muted)' }}>—</span>}
                </td>
                <td>
                  {a.is_mule
                    ? <span className="badge badge-critical" style={{ animation: 'glow-pulse 2s ease-in-out infinite' }}>⚠ MULE</span>
                    : <span style={{ color: 'var(--text-muted)', fontSize: 12 }}>Clean</span>}
                </td>
                <td onClick={e => e.stopPropagation()}>
                  <div style={{ display: 'flex', gap: 4 }}>
                    <button className="btn btn-ghost btn-sm" title="View Profile" onClick={() => navigate(`/app/accounts/${a.account_id}`)}>
                      <Eye size={13} />
                    </button>
                    {user.role === 'admin' && (
                      <button className="btn btn-danger btn-sm" title="Delete" onClick={(e) => deleteAccount(a.account_id, e)}>
                        <Trash2 size={13} />
                      </button>
                    )}
                  </div>
                </td>
              </motion.tr>
            ))}
          </tbody>
        </table>

        {/* Pagination */}
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '16px 20px', borderTop: '1px solid var(--border)' }}>
          <span style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
            Showing {((page - 1) * PER_PAGE) + 1}–{Math.min(page * PER_PAGE, total)} of {total.toLocaleString()}
          </span>
          <div style={{ display: 'flex', gap: 6 }}>
            <button className="btn btn-ghost btn-sm" disabled={page <= 1} onClick={() => setPage(1)}>«</button>
            <button className="btn btn-ghost btn-sm" disabled={page <= 1} onClick={() => setPage(p => p - 1)}>‹ Prev</button>
            {[...Array(Math.min(5, totalPages))].map((_, i) => {
              const p = Math.max(1, Math.min(page - 2, totalPages - 4)) + i;
              return (
                <button key={p} className={`btn btn-sm ${p === page ? 'btn-primary' : 'btn-ghost'}`} onClick={() => setPage(p)}>{p}</button>
              );
            })}
            <button className="btn btn-ghost btn-sm" disabled={page >= totalPages} onClick={() => setPage(p => p + 1)}>Next ›</button>
            <button className="btn btn-ghost btn-sm" disabled={page >= totalPages} onClick={() => setPage(totalPages)}>»</button>
          </div>
        </div>
      </motion.div>
    </div>
  );
}
