import { useState } from 'react';
import { motion } from 'framer-motion';
import { FileText, CheckCircle, AlertCircle, ChevronRight } from 'lucide-react';
import api from '../api';

const BANKS = [
  { id: 'axis', name: 'Axis Bank' },
  { id: 'bom', name: 'Bank of Maharashtra' },
  { id: 'hdfc', name: 'HDFC Bank' },
  { id: 'pnb', name: 'Punjab National Bank' },
  { id: 'sbi', name: 'State Bank of India' },
];

const inputStyle = {
  width: '100%', background: 'rgba(255,255,255,0.04)',
  border: '1px solid var(--border)', padding: '10px 14px',
  borderRadius: 8, color: '#fff', fontSize: 14
};

export default function STRBuilder() {
  const [step, setStep] = useState(1);
  const [form, setForm] = useState({
    bank_id: '', account_id: '', report_type: 'STR',
    reason: '', priority: 'High', fiu_reference: ''
  });
  const [suggestions, setSuggestions] = useState([]);
  const [loadingSugg, setLoadingSugg] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);
  const [success, setSuccess] = useState(null);

  const handleBankChange = (bank_id) => {
    setForm(f => ({ ...f, bank_id, account_id: '' }));
    setSuggestions([]);
    if (!bank_id) return;
    setLoadingSugg(true);
    api.get(`/str/flagged-accounts?bank_id=${bank_id}`)
      .then(r => setSuggestions(r.data))
      .catch(() => setSuggestions([]))
      .finally(() => setLoadingSugg(false));
  };

  const handleSubmit = async () => {
    setError(null);
    setSubmitting(true);
    try {
      const res = await api.post('/reports/str', form);
      setSuccess(res.data.id);
      setStep(3);
    } catch (e) {
      setError(e.response?.data?.error || 'Submission failed');
    } finally {
      setSubmitting(false);
    }
  };

  const reset = () => {
    setForm({ bank_id: '', account_id: '', report_type: 'STR', reason: '', priority: 'High', fiu_reference: '' });
    setSuggestions([]);
    setSuccess(null);
    setError(null);
    setStep(1);
  };

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
      <div style={{ marginBottom: 30 }}>
        <h1 style={{ fontSize: 28, fontWeight: 900 }}>STR / CTR Report Builder</h1>
        <p style={{ color: 'var(--text-secondary)' }}>Draft and submit regulatory reports directly to FIU-IND.</p>
      </div>

      {/* Step indicator */}
      <div style={{ display: 'flex', gap: 8, marginBottom: 30, alignItems: 'center' }}>
        {['Select Bank & Account', 'Report Details', 'Confirmation'].map((label, i) => (
          <div key={label} style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <div style={{
              width: 28, height: 28, borderRadius: '50%', display: 'flex', alignItems: 'center', justifyContent: 'center',
              background: step > i + 1 ? 'var(--success)' : step === i + 1 ? 'var(--primary)' : 'rgba(255,255,255,0.05)',
              color: step >= i + 1 ? '#000' : 'var(--text-muted)', fontSize: 12, fontWeight: 700
            }}>{i + 1}</div>
            <span style={{ fontSize: 12, color: step === i + 1 ? 'var(--primary)' : 'var(--text-muted)' }}>{label}</span>
            {i < 2 && <ChevronRight size={14} color="var(--text-muted)" />}
          </div>
        ))}
      </div>

      <div className="glass-card" style={{ padding: 32, maxWidth: 700 }}>
        {step === 1 && (
          <div style={{ display: 'grid', gap: 20 }}>
            <div>
              <label style={{ fontSize: 12, color: 'var(--text-muted)', display: 'block', marginBottom: 8 }}>Source Bank *</label>
              <select style={inputStyle} value={form.bank_id} onChange={e => handleBankChange(e.target.value)}>
                <option value="">Select bank...</option>
                {BANKS.map(b => <option key={b.id} value={b.id}>{b.name}</option>)}
              </select>
            </div>

            {form.bank_id && (
              <div>
                <label style={{ fontSize: 12, color: 'var(--text-muted)', display: 'block', marginBottom: 8 }}>
                  Account ID * {loadingSugg && <span style={{ color: 'var(--primary)' }}>(loading suggestions...)</span>}
                </label>
                <input style={inputStyle} value={form.account_id}
                  onChange={e => setForm(f => ({ ...f, account_id: e.target.value }))}
                  placeholder="Enter account ID or select below" />
                {suggestions.length > 0 && (
                  <div style={{ marginTop: 10 }}>
                    <div style={{ fontSize: 11, color: 'var(--text-muted)', marginBottom: 6 }}>Top flagged accounts:</div>
                    <div style={{ display: 'grid', gap: 6 }}>
                      {suggestions.map(s => (
                        <div key={s.account_id}
                          onClick={() => setForm(f => ({ ...f, account_id: s.account_id }))}
                          style={{
                            padding: '8px 12px', borderRadius: 6, cursor: 'pointer',
                            background: form.account_id === s.account_id ? 'rgba(212,175,55,0.15)' : 'rgba(255,255,255,0.03)',
                            border: `1px solid ${form.account_id === s.account_id ? 'var(--primary)' : 'transparent'}`,
                            display: 'flex', justifyContent: 'space-between', fontSize: 13
                          }}>
                          <span>{s.account_id} — {s.name}</span>
                          <span style={{ color: 'var(--danger)', fontWeight: 700 }}>{s.risk_score?.toFixed(2)}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}

            <button className="btn btn-primary"
              disabled={!form.bank_id || !form.account_id}
              onClick={() => setStep(2)}
              style={{ alignSelf: 'flex-start' }}>
              Next <ChevronRight size={16} />
            </button>
          </div>
        )}

        {step === 2 && (
          <div style={{ display: 'grid', gap: 20 }}>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16 }}>
              <div>
                <label style={{ fontSize: 12, color: 'var(--text-muted)', display: 'block', marginBottom: 8 }}>Report Type *</label>
                <select style={inputStyle} value={form.report_type} onChange={e => setForm(f => ({ ...f, report_type: e.target.value }))}>
                  <option value="STR">STR — Suspicious Transaction Report</option>
                  <option value="CTR">CTR — Cash Transaction Report</option>
                </select>
              </div>
              <div>
                <label style={{ fontSize: 12, color: 'var(--text-muted)', display: 'block', marginBottom: 8 }}>Priority *</label>
                <select style={inputStyle} value={form.priority} onChange={e => setForm(f => ({ ...f, priority: e.target.value }))}>
                  <option value="Low">Low</option>
                  <option value="High">High</option>
                  <option value="Critical">Critical</option>
                </select>
              </div>
            </div>

            <div>
              <label style={{ fontSize: 12, color: 'var(--text-muted)', display: 'block', marginBottom: 8 }}>Reason / Narrative *</label>
              <textarea style={{ ...inputStyle, minHeight: 120, resize: 'vertical' }}
                value={form.reason}
                onChange={e => setForm(f => ({ ...f, reason: e.target.value }))}
                placeholder="Describe the suspicious activity..." />
            </div>

            <div>
              <label style={{ fontSize: 12, color: 'var(--text-muted)', display: 'block', marginBottom: 8 }}>FIU Reference (optional)</label>
              <input style={inputStyle} value={form.fiu_reference}
                onChange={e => setForm(f => ({ ...f, fiu_reference: e.target.value }))}
                placeholder="FIU-IND reference number if available" />
            </div>

            {error && (
              <div style={{ color: 'var(--danger)', fontSize: 13, display: 'flex', gap: 8, alignItems: 'center' }}>
                <AlertCircle size={14} /> {error}
              </div>
            )}

            <div style={{ display: 'flex', gap: 12 }}>
              <button className="btn btn-ghost" onClick={() => setStep(1)}>Back</button>
              <button className="btn btn-primary" disabled={!form.reason || submitting} onClick={handleSubmit}>
                {submitting ? 'Submitting...' : 'Submit Report'}
              </button>
            </div>
          </div>
        )}

        {step === 3 && (
          <div style={{ textAlign: 'center', padding: '20px 0' }}>
            <CheckCircle size={48} color="var(--success)" style={{ marginBottom: 16 }} />
            <h2 style={{ fontSize: 22, marginBottom: 8 }}>Report Submitted</h2>
            <div style={{ color: 'var(--text-secondary)', marginBottom: 16 }}>Report ID:</div>
            <div style={{ fontFamily: 'monospace', fontSize: 20, color: 'var(--primary)', marginBottom: 24 }}>{success}</div>
            <p style={{ color: 'var(--text-muted)', fontSize: 13, marginBottom: 24 }}>
              The report has been filed and is now visible in the Compliance Hub.
            </p>
            <button className="btn btn-primary" onClick={reset}>File Another Report</button>
          </div>
        )}
      </div>
    </motion.div>
  );
}
