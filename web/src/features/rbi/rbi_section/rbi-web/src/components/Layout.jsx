import { Outlet, Link, useLocation } from 'react-router-dom';
import {
  LayoutDashboard, Share2, Map,
  ShieldCheck, FileCheck, History,
  Search, Globe, Layers, MessageSquare,
  FileWarning, Inbox, AlertOctagon, TrendingUp, Shield
} from 'lucide-react';
import { motion } from 'framer-motion';

const menuItems = [
  { to: '/rbi/dashboard',   icon: LayoutDashboard, label: 'Super Dashboard',  group: 'Overview' },
  { to: '/rbi/mule-cloud',  icon: Share2,           label: 'Mule Cloud',       group: 'Intelligence' },
  { to: '/rbi/heatmap',     icon: Map,              label: 'Risk Heatmap',     group: 'Intelligence' },
  { to: '/rbi/clusters',    icon: Layers,           label: 'Mule Clusters',    group: 'Intelligence' },
  { to: '/rbi/trends',      icon: TrendingUp,       label: 'Trend Analysis',   group: 'Intelligence' },
  { to: '/rbi/compliance',  icon: FileCheck,        label: 'Compliance Hub',   group: 'Regulatory' },
  { to: '/rbi/policies',    icon: ShieldCheck,      label: 'Global Policies',  group: 'Regulatory' },
  { to: '/rbi/directives',  icon: Inbox,            label: 'Directive Inbox',  group: 'Regulatory' },
  { to: '/rbi/escalations', icon: AlertOctagon,     label: 'Escalations',      group: 'Regulatory' },
  { to: '/rbi/str-builder', icon: FileWarning,      label: 'STR/CTR Builder',  group: 'Regulatory' },
  { to: '/rbi/audit',       icon: History,          label: 'System Audit',     group: 'Tools' },
  { to: '/rbi/ai-chat',     icon: MessageSquare,    label: 'AI Analyst',       group: 'Tools' },
];

const groups = ['Overview', 'Intelligence', 'Regulatory', 'Tools'];

export default function Layout() {
  const location = useLocation();

  return (
    <div style={{ display: 'flex', minHeight: '100vh', background: 'var(--color-void)' }}>
      {/* ── Sidebar ── */}
      <aside style={{
        width: 'var(--sidebar-width)',
        background: 'rgba(5,5,5,0.95)',
        borderRight: '1px solid var(--glass-border)',
        display: 'flex',
        flexDirection: 'column',
        position: 'fixed',
        height: '100vh',
        overflowY: 'auto',
        padding: '20px 14px',
        zIndex: 100
      }}>
        {/* Logo */}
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
              RBI OVERSIGHT
            </div>
          </div>
        </motion.div>

        {/* RBI pill */}
        <div style={{
          background: 'rgba(111,250,255,0.06)',
          border: '1px solid rgba(111,250,255,0.15)',
          borderRadius: 8,
          padding: '6px 10px',
          fontSize: 11,
          fontWeight: 600,
          color: 'var(--color-cyan)',
          display: 'flex',
          alignItems: 'center',
          gap: 6,
          letterSpacing: '0.05em',
          marginBottom: 20
        }}>
          <Globe size={11} />
          INDIA-CTRL-01
        </div>

        {/* Nav groups */}
        <nav style={{ flex: 1 }}>
          {groups.map(group => {
            const items = menuItems.filter(m => m.group === group);
            return (
              <div key={group}>
                <div style={{
                  fontSize: 9, fontWeight: 700, textTransform: 'uppercase',
                  letterSpacing: '2px', color: 'var(--text-muted)',
                  padding: '0 12px', margin: '18px 0 6px',
                  fontFamily: 'Rajdhani, sans-serif'
                }}>{group}</div>
                {items.map(item => {
                  const active = location.pathname === item.to;
                  return (
                    <Link
                      key={item.to}
                      to={item.to}
                      style={{
                        display: 'flex', alignItems: 'center', gap: 10,
                        padding: '9px 12px', borderRadius: 10,
                        color: active ? 'var(--color-cyan)' : 'var(--text-secondary)',
                        textDecoration: 'none', fontSize: 13, fontWeight: active ? 600 : 500,
                        transition: 'all 0.2s ease', marginBottom: 2,
                        background: active ? 'rgba(111,250,255,0.08)' : 'transparent',
                        border: `1px solid ${active ? 'rgba(111,250,255,0.2)' : 'transparent'}`,
                        position: 'relative',
                        textShadow: active ? '0 0 12px rgba(111,250,255,0.4)' : 'none'
                      }}
                    >
                      {active && (
                        <span style={{
                          position: 'absolute', left: 0, top: '20%', bottom: '20%',
                          width: 2, background: 'var(--color-cyan)',
                          borderRadius: '0 2px 2px 0',
                          boxShadow: '0 0 8px var(--color-cyan)'
                        }} />
                      )}
                      <item.icon size={15} />
                      <span>{item.label}</span>
                    </Link>
                  );
                })}
              </div>
            );
          })}
        </nav>

        {/* Footer */}
        <div style={{ borderTop: '1px solid var(--glass-border)', paddingTop: 14, marginTop: 8 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '0 4px' }}>
            <div style={{
              width: 30, height: 30, borderRadius: 8,
              background: 'rgba(111,250,255,0.08)',
              border: '1px solid rgba(111,250,255,0.15)',
              display: 'flex', alignItems: 'center', justifyContent: 'center'
            }}>
              <Shield size={14} color="var(--color-cyan)" />
            </div>
            <div>
              <div style={{ fontSize: 12, fontWeight: 600, color: 'var(--text-primary)' }}>Nodal Officer</div>
              <div style={{ fontSize: 9, color: 'var(--color-cyan)', textTransform: 'uppercase', letterSpacing: '1px' }}>Sovereign Access</div>
            </div>
          </div>
        </div>
      </aside>

      {/* ── Main Content ── */}
      <div style={{ flex: 1, marginLeft: 'var(--sidebar-width)', padding: '28px 32px', minHeight: '100vh' }}>
        {/* Top bar */}
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 28 }}>
          {/* Search */}
          <div style={{ position: 'relative', width: 380 }}>
            <Search style={{ position: 'absolute', left: 12, top: '50%', transform: 'translateY(-50%)', color: 'var(--text-muted)' }} size={14} />
            <input
              style={{
                width: '100%',
                background: 'rgba(255,255,255,0.03)',
                border: '1px solid var(--glass-border)',
                padding: '9px 12px 9px 38px',
                borderRadius: 10,
                color: 'var(--text-primary)',
                fontSize: 13,
                outline: 'none',
                fontFamily: 'Inter, sans-serif',
                transition: 'border-color 0.2s'
              }}
              onFocus={e => e.target.style.borderColor = 'rgba(111,250,255,0.3)'}
              onBlur={e => e.target.style.borderColor = 'var(--glass-border)'}
              placeholder="Search node ID, PAN, or Case ID..."
            />
          </div>

          {/* Status indicator */}
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 11, color: 'var(--text-muted)', fontFamily: 'Rajdhani, sans-serif', letterSpacing: '0.1em', textTransform: 'uppercase' }}>
            <span style={{
              width: 6, height: 6, borderRadius: '50%',
              background: 'var(--color-cyan)',
              boxShadow: '0 0 8px var(--color-cyan)',
              display: 'inline-block'
            }} />
            <span style={{ color: 'var(--color-cyan)' }}>Live</span>
            <span style={{ color: 'var(--text-muted)' }}>·</span>
            <span>Central Oversight Active</span>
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
      </div>
    </div>
  );
}
