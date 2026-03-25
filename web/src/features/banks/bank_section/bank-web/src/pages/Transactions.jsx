import { useState, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import { Search, TrendingUp, TrendingDown, Filter, RefreshCw, ExternalLink } from 'lucide-react';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from 'recharts';
import api from '../api';

const DIR_COLORS = { in: 'var(--success)', out: 'var(--danger)' };

export default function Transactions() {
  const navigate = useNavigate();
  const [results, setResults] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [searched, setSearched] = useState(false);
  const [filters, setFilters] = useState({
    account_id: '',
    direction: '',
    label: '',
    min_amount: '',
    max_amount: '',
  });
  const PER_PAGE = 50;

  const search = useCallback((p = 1) => {
    setLoading(true);
    setSearched(true);
    const params = { page: p, per_page: PER_PAGE };
    if (filters.account_id) params.account_id = filters.account_id;
    if (filters.direction) params.direction = filters.direction;
    if (filters.label) params.label = filters.label;
    if (filters.min_amount) params.min_amount = filters.min_amount;
    if (filters.max_amount) params.max_amount = filters.max_amount;

    api.get('/transactions', { params })
      .then(r => { setResults(r.data.transactions || []); setTotal(r.data.total || 0); setPage(p); })
      .catch(() => { setResults([]); setTotal(0); })
      .finally(() => setLoading(false));
  }, [filters]);

  const chartData = (() => {
    const byDay = {};
    results.forEach(t => {
      const day = (t.timestamp || '').slice(0, 10);
      if (!day) return;
      if (!byDay[day]) byDay[day] = { day, in: 0, out: 0 };
      if (t.direction === 'in') byDay[day].in += t.amount || 0;
      else byDay[day].out += t.amount || 0;
    });
    return Object.values(byDay).sort((a, b) => a.day.localeCompare(b.day)).slice(-20);
  })();

  const totalPages = Math.ceil(total / PER_PAGE);
  const totalIn = results.filter(t => t.direction === 'in').reduce((s, t) => s + (t.amount || 0), 0);
  const totalOut = results.filter(t => t.direction === 'out').reduce((s, t) => s + (t.amount || 0), 0);
  const muleCount = results.filter(t => t.label === 'mule').length;

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Transaction Search</h1>
          <div style={{ fontSize: 13, color: 'var(--text-secondary)', marginTop: 4 }}>
            {searched ? `${total.toLocaleString()} transactions found` : 'Search across all transactions'}
          </div>
        </div>
        <button className="btn btn-ghost btn-sm" onClick={() => search(page)}>
          <RefreshCw size={13} style={{ animation: loading ? 'spin-slow 1s linear infinite' : 'none' }} />
        </button>
      </div>

      {/* Filter bar */}
      <div className="glass-card" style={{ marginBottom: 20, padding: '16px 20px' }}>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(5, 1fr) auto', gap: 10, alignItems: 'end' }}>
          <div>
            <div style={{ fontSize: 11, color: 'var(--text-muted)', marginBottom: 5 }}>Account ID</div>
            <input
              className="input"
              placeholder="e.g. SBI12345"
              value={filters.account_id}
              onChange={e => setFilters({ ...filters, account_id: e.target.value })}
              onKeyDown={e => e.key === 'Enter' && search(1)}
            />
          </div>
          <div>
            <div style={{ fontSize: 11, color: 'var(--text-muted)', marginBottom: 5 }}>Direction</div>
            <select className="input" value={filters.direction} onChange={e => setFilters({ ...filters, direction: e.target.value })}>
              <option value="">All</option>
              <option value="in">Inbound</option>
              <option value="out">Outbound</option>
            </select>
          </div>
          <div>
            <div style={{ fontSize: 11, color: 'var(--text-muted)', marginBottom: 5 }}>Label</div>
            <select className="input" value={filters.label} onChange={e => setFilters({ ...filters, label: e.target.value })}>
              <option value="">All</option>
              <option value="mule">Mule</option>
              <option value="normal">Normal</option>
            </select>
          </div>
          <div>
            <div style={{ fontSize: 11, color: 'var(--text-muted)', marginBottom: 5 }}>Min Amount (₹)</div>
            <input
              className="input"
              type="number"
              placeholder="0"
              value={filters.min_amount}
              onChange={e => setFilters({ ...filters, min_amount: e.target.value })}
            />
          </div>
          <div>
            <div style={{ fontSize: 11, color: 'var(--text-muted)', marginBottom: 5 }}>Max Amount (₹)</div>
            <input
              className="input"
              type="number"
              placeholder="∞"
              value={filters.max_amount}
              onChange={e => setFilters({ ...filters, max_amount: e.target.value })}
            />
          </div>
          <button className="btn btn-primary" onClick={() => search(1)} disabled={loading}>
            <Search size={14} /> Search
          </button>
        </div>
      </div>

      {/* Stats row */}
      {searched && (
        <motion.div initial={{ opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }}
          style={{ display: 'flex', gap: 12, marginBottom: 20 }}>
          {[
            { label: 'Total Matched', value: total.toLocaleString(), color: 'var(--accent)' },
            { label: 'Total Inbound', value: `₹${totalIn.toLocaleString('en-IN', { maximumFractionDigits: 0 })}`, color: 'var(--success)', icon: <TrendingUp size={14} /> },
            { label: 'Total Outbound', value: `₹${totalOut.toLocaleString('en-IN', { maximumFractionDigits: 0 })}`, color: 'var(--danger)', icon: <TrendingDown size={14} /> },
            { label: 'Mule Flagged', value: muleCount, color: 'var(--warning)' },
          ].map(s => (
            <div key={s.label} className="glass-card" style={{ flex: 1, padding: '14px 18px', textAlign: 'center' }}>
              <div style={{ fontSize: 20, fontWeight: 800, color: s.color, display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 6 }}>
                {s.icon}{s.value}
              </div>
              <div style={{ fontSize: 11, color: 'var(--text-secondary)', marginTop: 4 }}>{s.label}</div>
            </div>
          ))}
        </motion.div>
      )}

      {/* Chart */}
      {searched && chartData.length > 1 && (
        <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="glass-card" style={{ marginBottom: 20, padding: '16px 20px' }}>
          <div style={{ fontSize: 12, fontWeight: 700, color: 'var(--text-secondary)', marginBottom: 12 }}>
            <Filter size={12} style={{ marginRight: 6 }} />
            Daily Volume (current page)
          </div>
          <ResponsiveContainer width="100%" height={160}>
            <BarChart data={chartData} margin={{ top: 0, right: 0, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
              <XAxis dataKey="day" tick={{ fontSize: 10, fill: 'var(--text-muted)' }} tickLine={false} />
              <YAxis tick={{ fontSize: 10, fill: 'var(--text-muted)' }} tickLine={false} axisLine={false}
                tickFormatter={v => `₹${(v / 1000).toFixed(0)}k`} />
              <Tooltip
                contentStyle={{ background: 'var(--bg-card)', border: '1px solid var(--border)', borderRadius: 8, fontSize: 11 }}
                formatter={(v, name) => [`₹${v.toLocaleString('en-IN')}`, name === 'in' ? 'Inbound' : 'Outbound']}
              />
              <Bar dataKey="in" fill={DIR_COLORS.in} radius={[3, 3, 0, 0]} />
              <Bar dataKey="out" fill={DIR_COLORS.out} radius={[3, 3, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </motion.div>
      )}

      {/* Results table */}
      {searched && (
        <div className="glass-card" style={{ padding: 0, overflow: 'hidden' }}>
          <table className="data-table">
            <thead>
              <tr>
                <th>Tx ID</th>
                <th>Account</th>
                <th>Counterparty</th>
                <th>Direction</th>
                <th>Amount</th>
                <th>Label</th>
                <th>Timestamp</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {results.map((t, i) => (
                <motion.tr key={t.transaction_id || i} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: i * 0.01 }}>
                  <td style={{ fontFamily: 'monospace', fontSize: 11, color: 'var(--text-muted)' }}>
                    {t.transaction_id}
                  </td>
                  <td>
                    <span
                      style={{ fontFamily: 'monospace', fontSize: 12, color: 'var(--accent-light)', cursor: 'pointer' }}
                      onClick={() => navigate(`/app/accounts/${t.account_id}`)}
                    >
                      {t.account_id}
                    </span>
                  </td>
                  <td style={{ fontFamily: 'monospace', fontSize: 12, color: 'var(--text-secondary)' }}>
                    {t.counterparty || '—'}
                  </td>
                  <td>
                    <span style={{
                      display: 'inline-flex', alignItems: 'center', gap: 4,
                      color: t.direction === 'in' ? 'var(--success)' : 'var(--danger)',
                      fontSize: 12, fontWeight: 600
                    }}>
                      {t.direction === 'in' ? <TrendingUp size={12} /> : <TrendingDown size={12} />}
                      {t.direction}
                    </span>
                  </td>
                  <td style={{ fontWeight: 700 }}>₹{(t.amount || 0).toLocaleString('en-IN')}</td>
                  <td>
                    {t.label === 'mule'
                      ? <span className="badge badge-critical">mule</span>
                      : <span className="badge badge-low">normal</span>
                    }
                  </td>
                  <td style={{ fontSize: 11, color: 'var(--text-muted)' }}>
                    {t.timestamp?.replace('T', ' ').slice(0, 16)}
                  </td>
                  <td>
                    <button
                      className="btn btn-ghost btn-sm"
                      style={{ padding: '4px 8px' }}
                      onClick={() => navigate(`/app/accounts/${t.account_id}`)}
                    >
                      <ExternalLink size={12} />
                    </button>
                  </td>
                </motion.tr>
              ))}
            </tbody>
          </table>

          {results.length === 0 && (
            <div className="empty-state">
              <Search size={32} />
              <p>No transactions found</p>
            </div>
          )}

          {/* Pagination */}
          {totalPages > 1 && (
            <div style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', gap: 8, padding: '14px 20px', borderTop: '1px solid var(--border)' }}>
              <button className="btn btn-ghost btn-sm" disabled={page <= 1} onClick={() => search(page - 1)}>← Prev</button>
              <span style={{ fontSize: 12, color: 'var(--text-secondary)' }}>Page {page} of {totalPages}</span>
              <button className="btn btn-ghost btn-sm" disabled={page >= totalPages} onClick={() => search(page + 1)}>Next →</button>
            </div>
          )}
        </div>
      )}

      {/* Empty initial state */}
      {!searched && (
        <div className="empty-state" style={{ marginTop: 60 }}>
          <Search size={40} />
          <p>Use the filters above to search transactions</p>
        </div>
      )}
    </div>
  );
}
