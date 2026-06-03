import React, { useState, useEffect, useRef } from 'react';
import { useAuth } from '../../lib/auth';
import { auth as authApi } from '../../lib/api';

const NAV_GROUPS = [
    {
        label: 'Core',
        items: [
            { label: 'Home', hash: '' },
            { label: 'RBI Brain', hash: 'rbi' },
            { label: 'Banks', hash: 'banks' },
            { label: 'Network', hash: 'network' },
        ]
    },
    {
        label: 'Analysis',
        items: [
            { label: 'Spiral & Timeline', hash: 'spiral' },
            { label: 'Sankey', hash: 'sankey' },
        ]
    },
    {
        label: 'Operations',
        items: [
            { label: 'Enforcement', hash: 'enforcement' },
            { label: 'Alerts', hash: 'alerts' },
            { label: 'User', hash: 'user' },
            { label: 'Audit', hash: 'audit' },
        ]
    },
];

const ACTION_BUTTONS = [
    { label: 'Upload & Analyze', hash: 'analysis' },
    { label: 'SAR Intel', hash: 'sar' },
];

export default function Navbar() {
    const [currentHash, setCurrentHash] = useState('');
    const [mobileOpen, setMobileOpen] = useState(false);
    const [showAuth, setShowAuth] = useState(false);
    const [loginUser, setLoginUser] = useState('');
    const [loginPass, setLoginPass] = useState('');
    const [loginError, setLoginError] = useState('');
    const [availableUsers, setAvailableUsers] = useState([]);
    const authRef = useRef(null);
    const { user, login, logout, ROLE_LABELS } = useAuth();

    useEffect(() => {
        const onHash = () => setCurrentHash(window.location.hash.slice(1) || '');
        window.addEventListener('hashchange', onHash);
        onHash();
        return () => window.removeEventListener('hashchange', onHash);
    }, []);

    useEffect(() => {
        if (showAuth && availableUsers.length === 0) {
            authApi.users().then(d => setAvailableUsers(d.users || [])).catch(() => { });
        }
    }, [showAuth, availableUsers.length]);

    // Close auth dropdown when clicking outside
    useEffect(() => {
        const handleClick = (e) => {
            if (authRef.current && !authRef.current.contains(e.target)) setShowAuth(false);
        };
        document.addEventListener('mousedown', handleClick);
        return () => document.removeEventListener('mousedown', handleClick);
    }, []);

    const handleLogin = async (e) => {
        e.preventDefault();
        setLoginError('');
        try {
            await login(loginUser, loginPass);
            setShowAuth(false);
            setLoginUser('');
            setLoginPass('');
        } catch (err) {
            setLoginError(err.message);
        }
    };

    const handleQuickLogin = async (username, password) => {
        setLoginError('');
        try {
            await login(username, password);
            setShowAuth(false);
        } catch (err) {
            setLoginError(err.message);
        }
    };

    const roleInfo = user ? (ROLE_LABELS[user.role] || { label: user.role, color: 'text-gray-400', bg: 'bg-gray-500/20 border-gray-500/40' }) : null;

    return (
        <nav className="fixed top-4 left-1/2 -translate-x-1/2 w-[97%] max-w-7xl z-50">
            <div className="glass px-4 py-2.5 rounded-full border border-white/10 flex items-center justify-between shadow-[0_4px_30px_rgba(0,0,0,0.5)]">

                {/* Logo */}
                <div className="flex items-center gap-2 shrink-0">
                    <img src="/assets/detectra-logo.png" alt="Detectra Logo" className="h-7 w-auto object-contain" />
                    <span className="text-base font-[Rajdhani] font-bold tracking-[0.15em] text-white hidden sm:inline">DETECTRA</span>
                </div>

                {/* Nav links — grouped */}
                <div className="hidden xl:flex items-center gap-1 bg-black/20 px-3 py-1 rounded-full border border-white/5">
                    {NAV_GROUPS.map(group => (
                        <React.Fragment key={group.label}>
                            {group.items.map(({ label, hash }) => (
                                <button
                                    key={hash}
                                    onClick={() => { window.location.hash = hash ? `#${hash}` : ''; setMobileOpen(false); }}
                                    className={`text-[9px] font-[Inter] uppercase tracking-[0.12em] transition-colors bg-transparent border-none cursor-pointer whitespace-nowrap px-2 py-1 rounded-full ${currentHash === hash
                                        ? 'text-[#6FFAFF] bg-[#6FFAFF]/10'
                                        : 'text-gray-400 hover:text-white'
                                        }`}
                                >
                                    {label}
                                </button>
                            ))}
                            <div className="w-px h-3 bg-white/10 mx-1" />
                        </React.Fragment>
                    ))}
                </div>

                {/* Right side: actions + auth */}
                <div className="flex items-center gap-2 shrink-0">
                    {/* Action buttons */}
                    <div className="hidden md:flex gap-1.5">
                        {ACTION_BUTTONS.map(({ label, hash }) => (
                            <button
                                key={hash}
                                onClick={() => window.location.hash = `#${hash}`}
                                className={`px-3 py-1.5 rounded-full text-[9px] font-bold uppercase tracking-widest transition-all cursor-pointer ${currentHash === hash
                                    ? 'bg-[#6FFAFF] text-black border border-[#6FFAFF]'
                                    : 'bg-[#6FFAFF]/10 border border-[#6FFAFF]/30 text-[#6FFAFF] hover:bg-[#6FFAFF] hover:text-black'
                                    }`}
                            >
                                {label}
                            </button>
                        ))}
                    </div>

                    {/* Auth badge */}
                    <div className="relative" ref={authRef}>
                        <button onClick={() => setShowAuth(!showAuth)}
                            className={`px-3 py-1.5 rounded-full text-[9px] font-bold uppercase tracking-widest border transition-all cursor-pointer ${user
                                ? `${roleInfo.bg} ${roleInfo.color}`
                                : 'bg-white/5 border-white/10 text-gray-400 hover:text-white hover:border-white/30'
                                }`}>
                            {user ? user.name.split(' ')[0] : '🔒 Login'}
                        </button>

                        {/* Auth dropdown */}
                        {showAuth && (
                            <div className="absolute right-0 top-full mt-2 w-72 glass rounded-2xl border border-white/10 p-4 shadow-2xl">
                                {user ? (
                                    <div>
                                        <div className="text-sm font-bold text-white mb-1">{user.name}</div>
                                        <div className={`text-[9px] uppercase tracking-widest ${roleInfo.color} mb-1`}>{roleInfo.label}</div>
                                        {user.bank && <div className="text-[10px] text-gray-400 mb-3">Bank: {user.bank}</div>}
                                        <div className="text-[9px] text-gray-600 mb-3">
                                            Logged in: {new Date(user.login_time).toLocaleString()}
                                        </div>
                                        <button onClick={() => { logout(); setShowAuth(false); }}
                                            className="w-full px-4 py-2 rounded-lg bg-red-500/10 border border-red-500/30 text-red-400 text-[10px] font-bold uppercase tracking-widest hover:bg-red-500 hover:text-white transition-all">
                                            Logout
                                        </button>
                                    </div>
                                ) : (
                                    <div>
                                        <form onSubmit={handleLogin} className="mb-3">
                                            <input value={loginUser} onChange={e => setLoginUser(e.target.value)}
                                                placeholder="Username"
                                                className="w-full bg-black/40 border border-white/10 rounded-lg px-3 py-2 text-white placeholder-gray-600 text-xs mb-2 focus:outline-none focus:border-[#6FFAFF]/60" />
                                            <input type="password" value={loginPass} onChange={e => setLoginPass(e.target.value)}
                                                placeholder="Password"
                                                className="w-full bg-black/40 border border-white/10 rounded-lg px-3 py-2 text-white placeholder-gray-600 text-xs mb-2 focus:outline-none focus:border-[#6FFAFF]/60" />
                                            {loginError && <p className="text-red-400 text-[10px] mb-2">⚠ {loginError}</p>}
                                            <button type="submit"
                                                className="w-full px-4 py-2 rounded-lg bg-[#6FFAFF]/10 border border-[#6FFAFF]/30 text-[#6FFAFF] text-[10px] font-bold uppercase tracking-widest hover:bg-[#6FFAFF] hover:text-black transition-all">
                                                Sign In
                                            </button>
                                        </form>

                                        <div className="border-t border-white/5 pt-2">
                                            <p className="text-[9px] text-gray-600 uppercase tracking-widest mb-2">Quick Login (Demo)</p>
                                            <div className="grid grid-cols-2 gap-1">
                                                {[
                                                    { u: 'regulator', p: 'rbi2024', l: 'Regulator' },
                                                    { u: 'investigator', p: 'inv2024', l: 'Investigator' },
                                                    { u: 'hdfc_officer', p: 'hdfc2024', l: 'Bank Officer' },
                                                    { u: 'user', p: 'user2024', l: 'End User' },
                                                ].map(q => (
                                                    <button key={q.u} onClick={() => handleQuickLogin(q.u, q.p)}
                                                        className="px-2 py-1.5 rounded-lg bg-white/5 border border-white/5 text-[9px] text-gray-400 hover:text-white hover:border-[#6FFAFF]/30 transition-all truncate">
                                                        {q.l}
                                                    </button>
                                                ))}
                                            </div>
                                        </div>
                                    </div>
                                )}
                            </div>
                        )}
                    </div>

                    {/* Mobile hamburger */}
                    <button className="xl:hidden px-2 py-1 text-gray-400 hover:text-white"
                        onClick={() => setMobileOpen(!mobileOpen)}>
                        <div className="space-y-1">
                            <div className={`w-4 h-0.5 bg-current transition-transform ${mobileOpen ? 'rotate-45 translate-y-1.5' : ''}`} />
                            <div className={`w-4 h-0.5 bg-current transition-opacity ${mobileOpen ? 'opacity-0' : ''}`} />
                            <div className={`w-4 h-0.5 bg-current transition-transform ${mobileOpen ? '-rotate-45 -translate-y-1.5' : ''}`} />
                        </div>
                    </button>
                </div>
            </div>

            {/* Mobile menu */}
            {mobileOpen && (
                <div className="xl:hidden mt-2 glass rounded-2xl border border-white/10 p-4 shadow-2xl">
                    <div className="grid grid-cols-3 gap-1">
                        {NAV_GROUPS.flatMap(g => g.items).concat(ACTION_BUTTONS.map(b => ({ label: b.label, hash: b.hash }))).map(({ label, hash }) => (
                            <button key={hash + label}
                                onClick={() => { window.location.hash = hash ? `#${hash}` : ''; setMobileOpen(false); }}
                                className={`px-2 py-2 rounded-lg text-[9px] font-bold uppercase tracking-widest transition-all ${currentHash === hash ? 'bg-[#6FFAFF]/15 text-[#6FFAFF]' : 'text-gray-400 hover:text-white'}`}>
                                {label}
                            </button>
                        ))}
                    </div>
                </div>
            )}
        </nav>
    );
}
