import React, { useState, useEffect, useCallback } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import { User } from '../types';
import { authService, SignUpInput, type UserPlan } from './authService';
import { AuthContext } from './authContext';

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const navigate = useNavigate();
  const location = useLocation();

  const [user, setUser] = useState<User | null>(() => authService.getCurrentUser());
  // the session is an HttpOnly cookie the page cannot see: ask the server once on load
  const [authReady, setAuthReady] = useState<boolean>(false);
  const [designsToday, setDesignsToday] = useState<number | undefined>(undefined);
  const [dailyLimit, setDailyLimit] = useState<number | undefined>(undefined);
  const [plan, setPlan] = useState<UserPlan | undefined>(undefined);

  useEffect(() => {
    authService.setUnauthorizedHandler(() => {
      setUser(null);
      if (!location.pathname.startsWith('/login')) {
        const returnTo = encodeURIComponent(location.pathname + location.search);
        navigate(`/login?returnTo=${returnTo}`, {
          replace: true,
          state: { sessionEnded: true },
        });
      }
    });
    return () => authService.setUnauthorizedHandler(null);
  }, [navigate, location.pathname, location.search]);

  useEffect(() => {
    let alive = true;
    authService
      .fetchMe()
      .then((res) => {
        if (!alive) return;
        if (res) {
          setUser(res.user);
          setDesignsToday(res.designs_today);
          setDailyLimit(res.daily_limit);
          setPlan(res.plan);
        } else {
          setUser(null);
        }
      })
      .catch(() => {
        if (alive) setUser(null);
      })
      .finally(() => {
        if (alive) setAuthReady(true);
      });
    return () => {
      alive = false;
    };
  }, []);

  const refreshMe = useCallback(async () => {
    const res = await authService.fetchMe();
    if (res) {
      setUser(res.user);
      setDesignsToday(res.designs_today);
      setDailyLimit(res.daily_limit);
      setPlan(res.plan);
    } else {
      setUser(null);
    }
  }, []);

  const login = async (email: string, password: string): Promise<User> => {
    const next = await authService.login(email, password);
    setUser(next);
    setAuthReady(true);
    return next;
  };

  const signup = async (input: SignUpInput): Promise<User> => {
    const next = await authService.register(input);
    setUser(next);
    setAuthReady(true);
    return next;
  };

  const verifyTwoFactor = async (challenge: string, code: string): Promise<User> => {
    const next = await authService.verifyTwoFactor(challenge, code);
    setUser(next);
    setAuthReady(true);
    return next;
  };

  const logoutEverywhere = async () => {
    await authService.logoutEverywhere();
    setUser(null);
    setDesignsToday(undefined);
    setDailyLimit(undefined);
  };

  const logout = async () => {
    await authService.logout();
    setUser(null);
    setDesignsToday(undefined);
    setDailyLimit(undefined);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated: !!user,
        authReady,
        designsToday,
        dailyLimit,
        plan,
        login,
        signup,
        refreshMe,
        logout,
        verifyTwoFactor,
        logoutEverywhere,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};
