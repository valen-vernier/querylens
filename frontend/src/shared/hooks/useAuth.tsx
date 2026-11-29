import {
  apiFetch,
  clearTokens,
  getAccessToken,
  saveTokens,
  UNAUTHORIZED_EVENT,
} from "@/shared/api/client";
import type { TokenResponse, UserRead, UserRole } from "@/types/api";
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import type { ReactElement, ReactNode } from "react";

interface AuthContextValue {
  user: UserRead | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => void;
  refresh: () => Promise<void>;
  hasRole: (role: UserRole) => boolean;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }): ReactElement {
  const [user, setUser] = useState<UserRead | null>(null);
  const [isLoading, setIsLoading] = useState(() => getAccessToken() !== null);

  const refresh = useCallback(async (): Promise<void> => {
    try {
      setUser(await apiFetch<UserRead>("/auth/me"));
    } catch {
      clearTokens();
      setUser(null);
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    const handleUnauthorized = (): void => {
      setUser(null);
    };
    window.addEventListener(UNAUTHORIZED_EVENT, handleUnauthorized);
    return () => window.removeEventListener(UNAUTHORIZED_EVENT, handleUnauthorized);
  }, []);

  useEffect(() => {
    if (getAccessToken() === null) {
      return;
    }
    void Promise.resolve().then(() => refresh());
  }, [refresh]);

  const login = useCallback(
    async (email: string, password: string): Promise<void> => {
      const tokens = await apiFetch<TokenResponse>("/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      saveTokens(tokens);
      setIsLoading(true);
      await refresh();
    },
    [refresh],
  );

  const logout = useCallback((): void => {
    clearTokens();
    setUser(null);
  }, []);

  const hasRole = useCallback(
    (role: UserRole): boolean => user?.roles.includes(role) ?? false,
    [user],
  );

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      isAuthenticated: user !== null,
      isLoading,
      login,
      logout,
      refresh,
      hasRole,
    }),
    [hasRole, isLoading, login, logout, refresh, user],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext);
  if (value === null) {
    throw new Error("useAuth debe usarse dentro de AuthProvider");
  }
  return value;
}
