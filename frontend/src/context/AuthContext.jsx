import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import apiClient from '../api/client';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    try {
      const saved = localStorage.getItem('ims_user');
      return saved ? JSON.parse(saved) : null;
    } catch {
      return null;
    }
  });
  const [initializing, setInitializing] = useState(true);

  const logout = useCallback(() => {
    localStorage.removeItem('ims_access_token');
    localStorage.removeItem('ims_refresh_token');
    localStorage.removeItem('ims_user');
    setUser(null);
  }, []);

  const refreshProfile = useCallback(async () => {
    const token = localStorage.getItem('ims_access_token');
    if (!token) {
      setInitializing(false);
      return;
    }
    try {
      const res = await apiClient.get('/auth/me');
      const profile = res.data?.data;
      setUser(profile);
      localStorage.setItem('ims_user', JSON.stringify(profile));
    } catch {
      logout();
    } finally {
      setInitializing(false);
    }
  }, [logout]);

  useEffect(() => {
    refreshProfile();
    const handleExpired = () => logout();
    window.addEventListener('ims:auth-expired', handleExpired);
    return () => window.removeEventListener('ims:auth-expired', handleExpired);
  }, [refreshProfile, logout]);

  const login = async (identifier, password) => {
    const res = await apiClient.post('/auth/login', { identifier, password });
    const payload = res.data?.data;
    localStorage.setItem('ims_access_token', payload.access_token);
    localStorage.setItem('ims_refresh_token', payload.refresh_token);
    localStorage.setItem('ims_user', JSON.stringify(payload.user));
    setUser(payload.user);
    return payload.user;
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated: Boolean(user),
        isAdmin: user?.role === 'admin',
        initializing,
        login,
        logout,
        refreshProfile,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
