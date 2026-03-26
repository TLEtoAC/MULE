import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import { Shield, LogIn, ChevronRight, ChevronDown, Check } from 'lucide-react';
import api from '../api';

export default function Login({ onLogin }) {
  const navigate = useNavigate();
  const [banks, setBanks] = useState([]);
  const [bankId, setBankId] = useState('');
  const [selectedBank, setSelectedBank] = useState(null);
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (localStorage.getItem('bank_token')) { navigate('/app'); return; }
    api.get('/auth/banks').then(r => setBanks(r.data.banks || [])).catch(() => {});
  }, []);

  const handleSelectBank = (bank) => {
    setBankId(bank.id);
    setSelectedBank(bank);
    setDropdownOpen(false);
    setError('');
  };

  const handleLogin = async (e) => {
    e.preventDefault();
    setError(''); setLoading(true);
    try {
      const { data } = await api.post('/auth/login', { email, password, bank_id: bankId });
      localStorage.setItem('bank_token', data.token);
      localStorage.setItem('bank_user', JSON.stringify(data.user));
      localStorage.setItem('bank_info', JSON.stringify(data.bank));
      onLogin?.();
      navigate('/app');
    } catch (err) {
      setError(err.response?.data?.error || 'Login failed');
    } finally { setLoading(false); }
  };

  return (
    <div className="login-page">
      {/* CRT scanline */}
      <div style={{
        position: 'fixed', inset: 0, pointerEvents: 'none', zIndex: 0, opacity: 0.03,
        background: 'linear-gradient(rgba(18,16,16,0) 50%,rgba(0,0,0,0.25) 50%)',
        backgroundSize: '100% 2px'
      }} />

      <motion.div
        initial={{ opacity: 0, scale: 0.96, y: 16 }}
        animate={{ opacity: 1, scale: 1, y: 0 }}
        transition={{ duration: 0.5, ease: 'easeOut' }}
        style={{ position: 'relative', zIndex: 1 }}
      >
        <div className="glass-card login-box">
          {/* Header */}
          <div style={{ textAlign: 'center', marginBottom: 32 }}>
            <AnimatePresence mode="wait">
              {selectedBank?.logo ? (
                <motion.div
                  key={selectedBank.id}
                  initial={{ opacity: 0, scale: 0.85 }}
                  animate={{ opacity: 1, scale: 1 }}
                  exit={{ opacity: 0, scale: 0.85 }}
                  transition={{ duration: 0.3 }}
                  style={{ marginBottom: 14 }}
                >
                  <div style={{
                    width: 80, height: 80, borderRadius: 18, margin: '0 auto 10px',
                    background: 'white',
                    border: '1px solid rgba(111,250,255,0.2)',
                    display: 'flex', alignItems: 'center', justifyContent: 'center',
                    overflow: 'hidden',
                    boxShadow: '0 0 24px rgba(111,250,255,0.15)'
                  }}>
                    <img
                      src={selectedBank.logo}
                      alt={selectedBank.name}
                      style={{ width: '100%', height: '100%', objectFit: 'contain', padding: 8 }}
                      onError={e => { e.target.style.display = 'none'; }}
                    />
                  </div>
                  <div style={{
                    fontSize: 13, fontWeight: 700, color: 'var(--text-primary)',
                    letterSpacing: '0.03em'
                  }}>{selectedBank.name}</div>
                  <div style={{ fontSize: 10, color: 'var(--text-muted)', marginTop: 2, letterSpacing: '0.05em' }}>
                    AML Intelligence Portal
                  </div>
                </motion.div>
              ) : (
                <motion.div
                  key="default"
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  exit={{ opacity: 0 }}
                  style={{ marginBottom: 14 }}
                >
                  <div style={{
                    width: 56, height: 56, borderRadius: 16, margin: '0 auto 14px',
                    background: 'rgba(111,250,255,0.08)',
                    border: '1px solid rgba(111,250,255,0.25)',
                    display: 'flex', alignItems: 'center', justifyContent: 'center',
                    boxShadow: '0 0 24px rgba(111,250,255,0.2)'
                  }}>
                    <Shield size={28} color="#6FFAFF" />
                  </div>
                  <div style={{
                    fontSize: 20, fontWeight: 800, letterSpacing: '0.15em',
                    fontFamily: 'Rajdhani, sans-serif', textTransform: 'uppercase',
                    color: '#f0f4f8', marginBottom: 4
                  }}>DETECTRA</div>
                  <div style={{ fontSize: 12, color: 'var(--text-secondary)', letterSpacing: '0.05em' }}>
                    Bank Intelligence Portal
                  </div>
                </motion.div>
              )}
            </AnimatePresence>

            <div style={{ height: 1, background: 'linear-gradient(90deg, transparent, rgba(111,250,255,0.2), transparent)' }} />
          </div>

          <form onSubmit={handleLogin}>
            {/* Custom bank selector with logos */}
            <div style={{ marginBottom: 16 }}>
              <label style={{
                fontSize: 10, fontWeight: 700, color: 'var(--text-muted)',
                display: 'block', marginBottom: 7, letterSpacing: '1.5px',
                textTransform: 'uppercase', fontFamily: 'Rajdhani, sans-serif'
              }}>Select Bank</label>

              <div style={{ position: 'relative' }}>
                <button
                  type="button"
                  onClick={() => setDropdownOpen(o => !o)}
                  style={{
                    width: '100%', display: 'flex', alignItems: 'center', gap: 10,
                    background: 'rgba(255,255,255,0.03)',
                    border: `1px solid ${dropdownOpen ? 'rgba(111,250,255,0.4)' : 'var(--glass-border)'}`,
                    borderRadius: 10, padding: '10px 14px',
                    color: selectedBank ? 'var(--text-primary)' : 'var(--text-muted)',
                    cursor: 'pointer', transition: 'border-color 0.2s',
                    boxShadow: dropdownOpen ? '0 0 0 3px rgba(111,250,255,0.08)' : 'none'
                  }}
                >
                  {selectedBank?.logo && (
                    <div style={{
                      width: 24, height: 24, borderRadius: 6, background: 'white',
                      display: 'flex', alignItems: 'center', justifyContent: 'center',
                      overflow: 'hidden', flexShrink: 0
                    }}>
                      <img src={selectedBank.logo} alt="" style={{ width: '100%', height: '100%', objectFit: 'contain', padding: 2 }}
                        onError={e => { e.target.style.display = 'none'; }} />
                    </div>
                  )}
                  <span style={{ flex: 1, textAlign: 'left', fontSize: 13.5 }}>
                    {selectedBank ? selectedBank.name : 'Choose your bank...'}
                  </span>
                  <ChevronDown size={14} style={{ color: 'var(--text-muted)', transform: dropdownOpen ? 'rotate(180deg)' : 'none', transition: 'transform 0.2s' }} />
                </button>

                <AnimatePresence>
                  {dropdownOpen && (
                    <motion.div
                      initial={{ opacity: 0, y: -6, scale: 0.98 }}
                      animate={{ opacity: 1, y: 0, scale: 1 }}
                      exit={{ opacity: 0, y: -6, scale: 0.98 }}
                      transition={{ duration: 0.15 }}
                      style={{
                        position: 'absolute', top: 'calc(100% + 6px)', left: 0, right: 0,
                        background: 'rgba(8,8,14,0.98)',
                        border: '1px solid rgba(111,250,255,0.2)',
                        borderRadius: 12, zIndex: 50, overflow: 'hidden',
                        boxShadow: '0 8px 32px rgba(0,0,0,0.5)'
                      }}
                    >
                      {banks.length === 0 ? (
                        <div style={{ padding: '12px 16px', fontSize: 12, color: 'var(--text-muted)' }}>
                          Loading banks...
                        </div>
                      ) : banks.map((bank, i) => (
                        <motion.button
                          key={bank.id}
                          type="button"
                          initial={{ opacity: 0, x: -8 }}
                          animate={{ opacity: 1, x: 0 }}
                          transition={{ delay: i * 0.04 }}
                          onClick={() => handleSelectBank(bank)}
                          style={{
                            width: '100%', display: 'flex', alignItems: 'center', gap: 12,
                            padding: '10px 14px', background: 'transparent', border: 'none',
                            borderBottom: i < banks.length - 1 ? '1px solid rgba(255,255,255,0.04)' : 'none',
                            cursor: 'pointer', transition: 'background 0.15s',
                            color: 'var(--text-primary)'
                          }}
                          onMouseEnter={e => e.currentTarget.style.background = 'rgba(111,250,255,0.06)'}
                          onMouseLeave={e => e.currentTarget.style.background = 'transparent'}
                        >
                          {/* Bank logo thumbnail */}
                          <div style={{
                            width: 32, height: 32, borderRadius: 8, background: 'white',
                            display: 'flex', alignItems: 'center', justifyContent: 'center',
                            overflow: 'hidden', flexShrink: 0,
                            border: '1px solid rgba(255,255,255,0.1)'
                          }}>
                            {bank.logo ? (
                              <img src={bank.logo} alt={bank.name}
                                style={{ width: '100%', height: '100%', objectFit: 'contain', padding: 3 }}
                                onError={e => { e.target.style.display = 'none'; }} />
                            ) : (
                              <Shield size={16} color="#6FFAFF" />
                            )}
                          </div>
                          <span style={{ flex: 1, textAlign: 'left', fontSize: 13, fontWeight: 500 }}>
                            {bank.name}
                          </span>
                          {bankId === bank.id && (
                            <Check size={14} color="#6FFAFF" />
                          )}
                        </motion.button>
                      ))}
                    </motion.div>
                  )}
                </AnimatePresence>
              </div>
            </div>

            <div style={{ marginBottom: 16 }}>
              <label style={{
                fontSize: 10, fontWeight: 700, color: 'var(--text-muted)',
                display: 'block', marginBottom: 7, letterSpacing: '1.5px',
                textTransform: 'uppercase', fontFamily: 'Rajdhani, sans-serif'
              }}>Email</label>
              <input
                className="input" type="email" value={email}
                onChange={e => setEmail(e.target.value)}
                placeholder="analyst@bank.detectra.in" required
              />
            </div>

            <div style={{ marginBottom: 28 }}>
              <label style={{
                fontSize: 10, fontWeight: 700, color: 'var(--text-muted)',
                display: 'block', marginBottom: 7, letterSpacing: '1.5px',
                textTransform: 'uppercase', fontFamily: 'Rajdhani, sans-serif'
              }}>Password</label>
              <input
                className="input" type="password" value={password}
                onChange={e => setPassword(e.target.value)}
                placeholder="••••••••" required
              />
            </div>

            {error && (
              <motion.div
                initial={{ opacity: 0, y: -4 }} animate={{ opacity: 1, y: 0 }}
                style={{
                  background: 'rgba(239,68,68,0.08)', border: '1px solid rgba(239,68,68,0.2)',
                  borderRadius: 10, padding: '10px 14px', marginBottom: 16,
                  color: '#f87171', fontSize: 13, display: 'flex', alignItems: 'center', gap: 8
                }}
              >
                <span style={{ width: 5, height: 5, borderRadius: '50%', background: '#ef4444', flexShrink: 0 }} />
                {error}
              </motion.div>
            )}

            <button
              type="submit"
              className="btn btn-primary"
              style={{
                width: '100%', justifyContent: 'center', padding: '12px 20px',
                fontSize: 13, letterSpacing: '0.1em',
                fontFamily: 'Rajdhani, sans-serif', textTransform: 'uppercase'
              }}
              disabled={loading || !bankId}
            >
              {loading ? (
                <>
                  <span style={{
                    width: 14, height: 14, border: '2px solid rgba(111,250,255,0.3)',
                    borderTopColor: 'var(--color-cyan)', borderRadius: '50%',
                    animation: 'spin-slow 0.8s linear infinite', display: 'inline-block'
                  }} />
                  Authenticating...
                </>
              ) : (
                <><LogIn size={16} /> Sign In <ChevronRight size={14} /></>
              )}
            </button>
          </form>

          <div style={{ marginTop: 24, textAlign: 'center', fontSize: 10, color: 'var(--text-muted)', letterSpacing: '0.05em' }}>
            JWT Secured · End-to-End Encrypted · Isolated Database
          </div>
        </div>
      </motion.div>
    </div>
  );
}
