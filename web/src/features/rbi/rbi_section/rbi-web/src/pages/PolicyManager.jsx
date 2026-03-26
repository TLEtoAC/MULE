import { useState, useEffect } from 'react'
import { motion } from 'framer-motion'
import { Plus, AlertCircle, ToggleRight, ToggleLeft } from 'lucide-react'
import api from '../api';

export default function PolicyManager() {
  const [policies, setPolicies] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.get('/policies/global')
      .then(r => setPolicies(r.data))
      .catch(e => console.error(e))
      .finally(() => setLoading(false));
  }, []);
  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'end', marginBottom: 30 }}>
        <div>
          <h1 style={{ fontSize: 28, fontWeight: 900 }}>Global Policy Manager</h1>
          <p style={{ color: 'var(--text-secondary)' }}>Define and push mandatory fraud detection rules across the banking network.</p>
        </div>
        <button className="btn btn-primary"><Plus size={16} /> New System Rule</button>
      </div>

      <div className="glass-card" style={{ padding: 24, marginBottom: 30, background: 'rgba(212, 175, 55, 0.05)' }}>
         <div style={{ display: 'flex', gap: 16, alignItems: 'center' }}>
            <AlertCircle color="var(--primary)" size={32} />
            <div>
               <div style={{ fontWeight: 800, fontSize: 16 }}>Sovereign Mandate Active</div>
               <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>Changes made here will be pushed to the core engines of all 5 participating banks within 300ms.</div>
            </div>
         </div>
      </div>

      <div style={{ display: 'grid', gap: 16 }}>
        {policies.map(p => (
          <div key={p.id} className="glass-card" style={{ padding: '20px 24px', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <div>
              <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 4 }}>
                <span style={{ fontWeight: 800, fontSize: 16 }}>{p.name}</span>
                <span style={{ fontSize: 10, color: 'var(--text-muted)', fontFamily: 'monospace' }}>{p.id}</span>
              </div>
              <div style={{ fontSize: 13, color: 'var(--text-secondary)', maxWidth: 500 }}>{p.description}</div>
              <div style={{ display: 'flex', gap: 12, marginTop: 12 }}>
                 <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>Status: <span style={{ color: p.status === 'Active' ? 'var(--success)' : 'var(--text-muted)' }}>{p.status}</span></div>
                 <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>Deployed: {p.status === 'Active' ? 5 : 0} Banks</div>
              </div>
            </div>
            <div style={{ display: 'flex', gap: 12 }}>
               <button className="btn btn-ghost btn-sm">Edit</button>
               {p.status === 'Active' ? <ToggleRight color="var(--success)" size={32} /> : <ToggleLeft color="var(--text-muted)" size={32} />}
            </div>
          </div>
        ))}
      </div>
    </motion.div>
  );
}
