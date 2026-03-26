import { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import { History, Search, Download, CheckCircle, XCircle } from 'lucide-react';
import api from '../api';

export default function BankAudit() {
  const [data, setData] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.get('/banks/compliance')
      .then(r => setData(r.data))
      .catch(e => console.error(e))
      .finally(() => setLoading(false));
  }, []);

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'end', marginBottom: 30 }}>
        <div>
          <h1 style={{ fontSize: 28, fontWeight: 900 }}>System-Wide Audit</h1>
          <p style={{ color: 'var(--text-secondary)' }}>Monitoring bank-level compliance and resolution efficiency.</p>
        </div>
        <button className="btn btn-ghost"><Download size={16} /> Export Audit Ledger</button>
      </div>

      <div className="glass-card">
        <table className="data-table">
          <thead>
            <tr>
              <th>Entity</th>
              <th>Compliance Score</th>
              <th>Avg Resolution Time</th>
              <th>Alert Responsiveness</th>
              <th>Last Audit Date</th>
              <th>Status</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {data.map((b, i) => (
              <tr key={i}>
                <td style={{ fontWeight: 800 }}>{b.bank}</td>
                <td>
                   <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                      <span style={{ fontWeight: 700 }}>{b.audit_score.toFixed(1)}%</span>
                      <div style={{ width: 60, height: 4, background: 'rgba(255,255,255,0.05)', borderRadius: 2 }}>
                         <div style={{ width: `${b.audit_score}%`, height: '100%', background: b.audit_score > 80 ? 'var(--success)' : 'var(--warning)', borderRadius: 2 }} />
                      </div>
                   </div>
                </td>
                <td>2.4h</td>
                <td>
                   <span className={`badge ${b.alert_responsiveness === 'High' ? 'badge-gold' : 'badge-critical'}`}>
                      {b.alert_responsiveness}
                   </span>
                </td>
                <td style={{ fontSize: 12, color: 'var(--text-secondary)' }}>{b.last_audit}</td>
                <td>
                   <CheckCircle size={16} color="var(--success)" />
                </td>
                <td>
                   <button className="btn btn-ghost btn-sm">View Logs</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </motion.div>
  );
}
