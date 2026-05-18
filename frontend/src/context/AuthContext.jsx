import { createContext, useContext, useEffect, useState } from 'react';
import { api } from '../lib/api';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try { setUser((await api('/me')).user); }
      catch { setUser(null); }
      finally { setLoading(false); }
    })();
  }, []);

  async function login(email, password) {
    const res = await api('/auth/login', { method: 'POST', body: JSON.stringify({ email, password }) });
    setUser(res.user);
  }

  async function register(email, password) {
    const res = await api('/auth/register', { method: 'POST', body: JSON.stringify({ email, password }) });
    setUser(res.user);
  }

  async function logout() { await api('/auth/logout', { method: 'POST' }); setUser(null); }

  return <AuthContext.Provider value={{ user, loading, login, register, logout }}>{children}</AuthContext.Provider>;
}
export function useAuth() { return useContext(AuthContext); }
