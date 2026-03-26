import { useState, useEffect } from 'react'
import { motion } from 'framer-motion'
import { Download, Clock, CheckCircle2, FileCheck } from 'lucide-react'
import api from '../api';

export default function ComplianceHub() {
  const [reports, setReports] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.get('/reports/str')
      .then(r => setReports(r.data))
      .catch(e => console.error(e))
      .finally(() => setLoading(false));
  }, []);
  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'end', marginBottom: 30 }}>
        <div>
          <h1 style={{ fontSize: 28, fontWeight: 900 }}>Compliance Hub</h1>
          <p style={{ color: 'var(--text-secondary)' }}>Centralized monitoring and filing of STR/CTR regulatory reports.</p>
        </div>
        <button className="btn btn-primary"><Download size={16} /> Bulk Export FIU-IND</button>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 20, marginBottom: 30 }}>
        {[
          { label: 'Pending STRs', value: 14, icon: Clock, color: 'var(--warning)' },
          { label: 'Filed this month', value: 342, icon: CheckCircle2, color: 'var(--success)' },
          { label: 'Audit Exceptions', value: 3, icon: FileCheck, color: 'var(--danger)' },
        ].map(s => (
          <div key={s.label} className="glass-card" style={{ padding: 20, display: 'flex', alignItems: 'center', gap: 16 }}>
             <div style={{ background: 'rgba(255,255,255,0.03)', padding: 12, borderRadius: 12 }}>
                <s.icon size={24} color={s.color} />
             </div>
             <div>
                <div style={{ fontSize: 24, fontWeight: 800 }}>{s.value}</div>
                <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>{s.label}</div>
             </div>
          </div>
        ))}
      </div>

      <div className="glass-card">
         <table className="data-table">
           <thead>
             <tr>
               <th>Report ID</th>
               <th>Source Bank</th>
               <th>Type</th>
               <th>Date Received</th>
               <th>Priority</th>
               <th>Status</th>
               <th>Action</th>
             </tr>
           </thead>
           <tbody>
             {reports.map(r => (
               <tr key={r.id}>
                 <td style={{ fontWeight: 700, color: 'var(--primary)' }}>{r.id}</td>
                 <td>{r.bank_id.toUpperCase()}</td>
                 <td>{r.priority === 'Critical' ? 'STR' : 'CTR'}</td>
                 <td>{r.created_at?.slice(0, 10)}</td>
                 <td>
                    <span className={`badge ${r.priority === 'Critical' ? 'badge-critical' : 'badge-gold'}`}>{r.priority}</span>
                 </td>
                 <td style={{ fontSize: 12, color: 'var(--text-secondary)' }}>{r.status}</td>
                 <td>
                    <button className="btn btn-ghost btn-sm">Review</button>
                 </td>
               </tr>
             ))}
           </tbody>
         </table>
      </div>
    </motion.div>
  );
}
