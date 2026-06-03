import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { auth as authApi, setToken, clearToken, getToken } from './api';

const AuthContext = createContext(null);

const ROLE_LABELS = {
    regulator: { label: 'RBI Regulator', color: 'text-purple-400', bg: 'bg-purple-500/20 border-purple-500/40' },
    bank_officer: { label: 'Bank Officer', color: 'text-blue-400', bg: 'bg-blue-500/20 border-blue-500/40' },
    investigator: { label: 'Investigator', color: 'text-orange-400', bg: 'bg-orange-500/20 border-orange-500/40' },
    user: { label: 'End User', color: 'text-green-400', bg: 'bg-green-500/20 border-green-500/40' },
};

export function AuthProvider({ children }) {
    const [user, setUser] = useState(null);
    const [loading, setLoading] = useState(true);

    // Check existing session on mount
    useEffect(() => {
        const token = getToken();
        if (token) {
            authApi.profile()
                .then(data => setUser(data))
                .catch(() => { clearToken(); })
                .finally(() => setLoading(false));
        } else {
            setLoading(false);
        }
    }, []);

    const login = useCallback(async (username, password) => {
        const data = await authApi.login(username, password);
        setToken(data.token);
        setUser(data);
        return data;
    }, []);

    const logout = useCallback(async () => {
        try { await authApi.logout(); } catch { }
        clearToken();
        setUser(null);
    }, []);

    const hasPermission = useCallback((page) => {
        if (!user) return false;
        const perms = user.permissions || [];
        if (perms.includes('all')) return true;
        return perms.includes(page);
    }, [user]);

    return (
        <AuthContext.Provider value={{ user, login, logout, loading, hasPermission, ROLE_LABELS }}>
            {children}
        </AuthContext.Provider>
    );
}

export function useAuth() {
    return useContext(AuthContext);
}
