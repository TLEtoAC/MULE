import { Outlet, NavLink, useNavigate, useLocation } from 'react-router-dom';
import { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  LayoutDashboard, Users, AlertTriangle, Briefcase, Network,
  Gavel, GitBranch, MessageSquare, ScrollText, Bell, LogOut,
  Shield, ChevronRight, Activity, X, ArrowLeftRight, Inbox
} from 'lucide-react';
import api from '../api';

const navGroups = [
  {
    label: 'Overview',
    items: [
      { to: '/app', icon: LayoutDashboard, label: 'Dashboard', end: true },
    ]
  },
  {
    label: 'Investigation',
    items: [
      { to: '/app/accounts',     icon: Users,          label: 'Accounts' },
      { to: '/app/transactions', icon: ArrowLeftRight, label: 'Transactions' },
      { to: '/app/alerts',       icon: AlertTriangle,  label: 'Alert Queue', badge: 'alerts' },
      { to: '/app/cases',        icon: Briefcase,      label: 'Cases' },
      { to: '/app/network',      icon: Network,        label: 'Network Graph' },
    ]
  },
  {
    label: 'Analytics',
    items: [
      { to: '/app/branches', icon: GitBranch, label: 'Branch Risk' },
      { to: '/app/rules',    icon: Gavel,     label: 'Fraud Rules' },
    ]
  },
  {
    label: 'Tools',
    items: [
      { to: '/app/ai-chat', icon: MessageSquare, label: 'AI Assistant' },
      { to: '/app/audit',   icon: ScrollText,    label: 'Audit Log' },
    ]
  },
  {
    label: 'Regulatory',
    items: [
      { to: '/app/rbi-directives', icon: Inbox, label: 'RBI Directives' },
    ]
  }
];

export default function Layout() {
  const navigate = useNavigate();
  const location = useLocation();
  const [bank, setBank] = useState(null);
  const [user, setUser] = useState(null);
  const [notifications, setNotifications] = useState([]);
  const [showNotifs, setShowNotifs] = useState(false);
  const [unread, setUnread] = useState(0);
  const [alertCount, setAlertCount] = useState(0);
  const [time, setTime] = useState(new Date());

  useEffect(() => {
    try {
      setBank(JSON.parse(localStorage.getItem('bank_info') || '{}'));
      setUser(JSON.parse(localStorage.getItem('bank_user') || '{}'));
    } catch {}
    fetchNotifications();
    fetchAlertCount();
    const interval = setInterval(() => { fetchNotifications(); fetchAlertCount(); setTime(new Date()); }, 30000);
    const clock = setInterval(() => setTime(new Date()), 1000);
    return () => { clearInterval(interval); clearInterval(clock); };
  }, []);

  const fetchNotifications = async () => {
    try {
      const { data } = await api.get('/notifications');
      setNotifications(data.notifications || []);
      setUnread(data.unread || 0);
    } catch {}
  };

  const fetchAlertCount = async () => {
    try {
      const { data } = await api.get('/alerts', { params: { is_read: '0', per_page: 1 } });
      setAlertCount(data.total || 0);
    } catch {}
  };

  const markAllRead = async () => {
    try {
      await api.post('/notifications/read-all');
      setUnread(0);
      fetchNotifications();
    } catch {}
  };

  const logout = () => {
    localStorage.removeItem('bank_token');
    localStorage.removeItem('bank_user');
    localStorage.removeItem('bank_info');
    navigate('/');
  };

  return (
    <div className="app-layout">
      {/* ── Sidebar ── */}
      <aside className="sidebar">
        {/* Logo */}
        <div style={{ marginBottom: 24, padding: '4px 4px 0' }}>
          <motion.div
            initial={{ opacity: 0, x: -20 }}
            animate={{ opacity: 1, x: 0 }}
            style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 12 }}
          >
            <div style={{
              width: 34, height: 34, borderRadius: 10,
              background: 'rgba(111,250,255,0.1)',
              border: '1px solid rgba(111,250,255,0.25)',
              display: 'flex', alignItems: 'center', justifyContent: 'center',
              boxShadow: '0 0 16px rgba(111,250,255,0.2)'
            }}>
              <Shield size={18} color="#6FFAFF" />
            </div>
            <div>
              <div style={{
                fontSize: 15, fontWeight: 800, letterSpacing: '0.1em',
                fontFamily: 'Rajdhani, sans-serif', textTransform: 'uppercase',
                color: '#f0f4f8'
              }}>DETECTRA</div>
              <div style={{ fontSize: 9, color: 'var(--text-muted)', fontWeight: 600, letterSpacing: '1.5px', textTransform: 'uppercase' }}>
                AML INTELLIGENCE
              </div>
            </div>
          </motion.div>

          {/* Bank pill with logo */}
          <div style={{
            background: 'rgba(111,250,255,0.04)',
            border: '1px solid rgba(111,250,255,0.12)',
            borderRadius: 10,
            padding: '8px 10px',
            display: 'flex',
            alignItems: 'center',
            gap: 8,
          }}>
            {bank?.theme?.logo_url || bank?.logo ? (
              <div style={{
                width: 28, height: 28, borderRadius: 6, background: 'white',
                display: 'flex', alignItems: 'center', justifyContent: 'center',
                overflow: 'hidden', flexShrink: 0
              }}>
                <img
                  src={bank?.logo || bank?.theme?.logo_url}
                  alt={bank?.name}
                  style={{ width: '100%', height: '100%', objectFit: 'contain', padding: 2 }}
                  onError={e => { e.target.style.display = 'none'; }}
                />
              </div>
            ) : (
              <Activity size={13} color="var(--color-cyan)" />
            )}
            <div style={{ minWidth: 0 }}>
              <div style={{ fontSize: 11, fontWeight: 700, color: 'var(--color-cyan)', letterSpacing: '0.03em', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                {bank?.name || 'Bank Portal'}
              </div>
              <div style={{ fontSize: 9, color: 'var(--text-muted)', letterSpacing: '1px', textTransform: 'uppercase' }}>
                Live
              </div>
            </div>
          </div>
        </div>

        {/* Nav */}
        <nav style={{ flex: 1 }}>
          {navGroups.map((group) => (
            <div key={group.label}>
              <div className="nav-section-label">{group.label}</div>
              {group.items.map(({ to, icon: Icon, label, end, badge }) => (
                <NavLink
                  key={to} to={to} end={end}
                  className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}
                >
                  <Icon size={15} />
                  <span style={{ flex: 1 }}>{label}</span>
                  {badge === 'alerts' && alertCount > 0 && (
                    <span style={{
                      background: 'var(--danger)', color: 'white',
                      borderRadius: 10, fontSize: 9, fontWeight: 800,
                      padding: '2px 6px', minWidth: 18, textAlign: 'center'
                    }}>{alertCount > 99 ? '99+' : alertCount}</span>
                  )}
                </NavLink>
              ))}
            </div>
          ))}
        </nav>

        {/* User footer */}
        <div style={{ borderTop: '1px solid var(--glass-border)', paddingTop: 14, marginTop: 8 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 10, padding: '0 4px' }}>
            <div style={{
              width: 30, height: 30, borderRadius: 8,
              background: 'rgba(111,250,255,0.08)',
              border: '1px solid rgba(111,250,255,0.15)',
              display: 'flex', alignItems: 'center', justifyContent: 'center',
              fontSize: 12, fontWeight: 700, color: 'var(--color-cyan)'
            }}>
              {user?.name?.[0] || 'U'}
            </div>
            <div style={{ flex: 1, minWidth: 0 }}>
              <div style={{ fontSize: 12, fontWeight: 600, color: 'var(--text-primary)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                {user?.name}
              </div>
              <div style={{ fontSize: 9, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '1px' }}>
                {user?.role}
              </div>
            </div>
          </div>
          <button onClick={logout} className="nav-item" style={{ color: 'var(--text-muted)' }}>
            <LogOut size={14} /> <span>Sign out</span>
          </button>
        </div>
      </aside>

      {/* ── Main ── */}
      <main className="main-content">
        {/* Top bar */}
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 24 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 11, color: 'var(--text-muted)', fontFamily: 'Rajdhani, sans-serif', letterSpacing: '0.1em', textTransform: 'uppercase' }}>
            <Activity size={12} color="var(--color-cyan)" />
            <span style={{ color: 'var(--color-cyan)' }}>Live</span>
            <ChevronRight size={11} />
            <span style={{ color: 'var(--text-secondary)' }}>
              {time.toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', second: '2-digit' })}
            </span>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            {/* Notification bell */}
            <div style={{ position: 'relative' }}>
              <motion.button
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
                onClick={() => setShowNotifs(!showNotifs)}
                style={{
                  position: 'relative',
                  background: 'rgba(111,250,255,0.05)',
                  border: '1px solid rgba(111,250,255,0.15)',
                  borderRadius: 10,
                  cursor: 'pointer', padding: '8px 10px',
                  display: 'flex', alignItems: 'center', gap: 6,
                  color: 'var(--text-secondary)', fontSize: 12
                }}
              >
                <Bell size={15} />
                {unread > 0 && (
                  <motion.span initial={{ scale: 0 }} animate={{ scale: 1 }} className="notif-badge">
                    {unread > 9 ? '9+' : unread}
                  </motion.span>
                )}
              </motion.button>

              <AnimatePresence>
                {showNotifs && (
                  <motion.div
                    initial={{ opacity: 0, y: -8, scale: 0.96 }}
                    animate={{ opacity: 1, y: 0, scale: 1 }}
                    exit={{ opacity: 0, y: -8, scale: 0.96 }}
                    transition={{ duration: 0.15 }}
                    className="glass-card"
                    style={{ position: 'absolute', top: 44, right: 0, width: 360, maxHeight: 440, overflowY: 'auto', zIndex: 200, padding: 16 }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 14 }}>
                      <span style={{ fontWeight: 700, fontSize: 13, fontFamily: 'Rajdhani, sans-serif', letterSpacing: '0.1em', textTransform: 'uppercase', color: 'var(--color-cyan)' }}>
                        Notifications
                      </span>
                      <div style={{ display: 'flex', gap: 6 }}>
                        <button onClick={markAllRead} className="btn btn-ghost btn-sm">Mark all read</button>
                        <button onClick={() => setShowNotifs(false)} className="btn btn-ghost btn-sm" style={{ padding: '6px 8px' }}><X size={13} /></button>
                      </div>
                    </div>
                    {notifications.length === 0 ? (
                      <div className="empty-state" style={{ padding: 30 }}>
                        <Bell size={28} />
                        <p>No notifications</p>
                      </div>
                    ) : notifications.slice(0, 15).map((n) => (
                      <div key={n.notif_id} style={{ padding: '10px 0', borderBottom: '1px solid var(--glass-border)', opacity: n.is_read ? 0.4 : 1 }}>
                        <div style={{ display: 'flex', alignItems: 'flex-start', gap: 8 }}>
                          <div style={{
                            width: 5, height: 5, borderRadius: '50%', marginTop: 6, flexShrink: 0,
                            background: n.severity === 'critical' ? 'var(--danger)' : n.severity === 'high' ? 'var(--warning)' : 'var(--color-cyan)',
                            boxShadow: n.severity === 'critical' ? '0 0 6px var(--danger)' : n.severity === 'high' ? '0 0 6px var(--warning)' : '0 0 6px var(--color-cyan)'
                          }} />
                          <div>
                            <div style={{ fontSize: 12, fontWeight: 600 }}>{n.title}</div>
                            <div style={{ fontSize: 11, color: 'var(--text-secondary)', marginTop: 2, lineHeight: 1.4 }}>{n.message}</div>
                            <div style={{ fontSize: 10, color: 'var(--text-muted)', marginTop: 4 }}>{n.created_at?.replace('T', ' ').slice(0, 16)}</div>
                          </div>
                        </div>
                      </div>
                    ))}
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          </div>
        </div>

        <motion.div
          key={location.pathname}
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.3, ease: 'easeOut' }}
        >
          <Outlet />
        </motion.div>
      </main>
    </div>
  );
}
