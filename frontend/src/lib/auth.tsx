"use client";

import { useQueryClient } from "@tanstack/react-query";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import {
  apiFetch,
  refreshSession,
  setAccessToken,
} from "@/lib/api";
import type { MeResponse, TokenResponse, User } from "@/lib/types";

type AuthStatus = "loading" | "authenticated" | "anonymous";

interface LoginInput {
  email: string;
  password: string;
}

interface RegisterInput {
  owner_full_name: string;
  email: string;
  password: string;
  tenant_name: string;
  school_name: string;
  phone?: string;
  timezone?: string;
  currency?: string;
}

interface AuthContextValue {
  status: AuthStatus;
  user: User | null;
  tenantName: string | null;
  schoolName: string | null;
  login: (input: LoginInput) => Promise<void>;
  register: (input: RegisterInput) => Promise<void>;
  logout: () => Promise<void>;
  hasPermission: (permission: string) => boolean;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [status, setStatus] = useState<AuthStatus>("loading");
  const [user, setUser] = useState<User | null>(null);
  const [tenantName, setTenantName] = useState<string | null>(null);
  const [schoolName, setSchoolName] = useState<string | null>(null);

  const loadMe = useCallback(async () => {
    const data = await apiFetch<MeResponse>("/auth/me");
    setUser(data.user);
    setTenantName(data.tenant_name);
    setSchoolName(data.school_name);
    setStatus("authenticated");
    return data;
  }, []);

  const reset = useCallback(() => {
    setAccessToken(null);
    setUser(null);
    setTenantName(null);
    setSchoolName(null);
    setStatus("anonymous");
    queryClient.clear();
  }, [queryClient]);

  useEffect(() => {
    let mounted = true;
    (async () => {
      const refreshed = await refreshSession();
      if (!mounted) return;
      if (!refreshed) {
        setStatus("anonymous");
        return;
      }
      try {
        await loadMe();
      } catch {
        if (mounted) reset();
      }
    })();
    const onUnauthorized = () => reset();
    window.addEventListener("s360:unauthorized", onUnauthorized);
    return () => {
      mounted = false;
      window.removeEventListener("s360:unauthorized", onUnauthorized);
    };
  }, [loadMe, reset]);

  const login = useCallback(
    async (input: LoginInput) => {
      const tokens = await apiFetch<TokenResponse>(
        "/auth/login",
        { method: "POST", body: JSON.stringify(input) },
        false,
      );
      setAccessToken(tokens.access_token);
      await loadMe();
    },
    [loadMe],
  );

  const register = useCallback(
    async (input: RegisterInput) => {
      const tokens = await apiFetch<TokenResponse>(
        "/auth/register",
        {
          method: "POST",
          body: JSON.stringify({
            timezone: "Asia/Kolkata",
            currency: "INR",
            ...input,
          }),
        },
        false,
      );
      setAccessToken(tokens.access_token);
      await loadMe();
    },
    [loadMe],
  );

  const logout = useCallback(async () => {
    try {
      await apiFetch("/auth/logout", { method: "POST" }, false);
    } catch {
      // Ignore network errors; clearing the local session is what matters.
    }
    reset();
  }, [reset]);

  const value = useMemo<AuthContextValue>(
    () => ({
      status,
      user,
      tenantName,
      schoolName,
      login,
      register,
      logout,
      hasPermission: (permission: string) =>
        Boolean(user?.is_super_admin || user?.permissions.includes("*") || user?.permissions.includes(permission)),
    }),
    [status, user, tenantName, schoolName, login, register, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return context;
}
