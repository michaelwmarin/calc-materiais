"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { usePathname } from "next/navigation";
import { api } from "@/lib/api";
import { withBasePath } from "@/lib/basePath";
import type { UserProfile } from "@/types/domain";

interface AuthContextValue {
  user: UserProfile | null;
  loading: boolean;
  loggingOut: boolean;
  refreshUser: () => Promise<UserProfile | null>;
  setUser: (user: UserProfile | null) => void;
  logout: () => Promise<void>;
}

/** Páginas abertas a visitantes, que não usam a conta: consultar a sessão só daria um 401. */
const PUBLIC_PAGES = ["/calcular", "/privacidade", "/termos"];

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const [loggingOut, setLoggingOut] = useState(false);

  const refreshUser = useCallback(async () => {
    try {
      const profile = await api.me();
      setUser(profile);
      return profile;
    } catch {
      setUser(null);
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  const isPublicPage = PUBLIC_PAGES.includes(usePathname());
  useEffect(() => {
    if (!isPublicPage) void refreshUser();
  }, [isPublicPage, refreshUser]);

  const logout = useCallback(async () => {
    setLoggingOut(true);
    try {
      await api.logout();
    } catch {
      // Proceed to clear client state and force navigation even if session already expired
    } finally {
      setUser(null);
      setLoggingOut(false);
      window.location.assign(withBasePath("/login"));
    }
  }, []);

  const value = useMemo(
    () => ({
      user,
      loading,
      loggingOut,
      refreshUser,
      setUser,
      logout,
    }),
    [user, loading, loggingOut, refreshUser, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth deve ser utilizado dentro de AuthProvider.");
  }
  return ctx;
}
