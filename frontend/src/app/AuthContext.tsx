import React, { createContext, useContext, useEffect, useState } from "react";
import { apiFetch } from "../api/client";

export interface Membership {
  organization_id: string;
  role: string;
  is_active: boolean;
}

export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  memberships: Membership[];
}

interface AuthState {
  user: UserProfile | null;
  organizationId: string | null;
  role: string | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  selectOrganization: (orgId: string) => void;
}

const AuthContext = createContext<AuthState | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [organizationId, setOrganizationId] = useState<string | null>(
    localStorage.getItem("baton_org_id")
  );
  const [loading, setLoading] = useState<boolean>(true);

  const loadMe = async () => {
    const token = localStorage.getItem("baton_access_token");
    if (!token) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const me = await apiFetch<UserProfile>("/api/v1/auth/me", {}, false);
      setUser(me);
      const activeMems = me.memberships.filter((m) => m.is_active);
      if (activeMems.length > 0 && (!organizationId || !activeMems.some((m) => m.organization_id === organizationId))) {
        const firstOrg = activeMems[0].organization_id;
        setOrganizationId(firstOrg);
        localStorage.setItem("baton_org_id", firstOrg);
      }
    } catch {
      localStorage.removeItem("baton_access_token");
      localStorage.removeItem("baton_refresh_token");
      setUser(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadMe();
  }, []);

  const login = async (email: string, password: string) => {
    const tokens = await apiFetch<{ access_token: string; refresh_token: string }>(
      "/api/v1/auth/login",
      {
        method: "POST",
        body: JSON.stringify({ email, password }),
      },
      false
    );
    localStorage.setItem("baton_access_token", tokens.access_token);
    await loadMe();
  };

  const logout = async () => {
    try {
      await apiFetch("/api/v1/auth/logout", { method: "POST" }, false);
    } catch {
      // ignore if already expired
    }
    localStorage.removeItem("baton_access_token");
    localStorage.removeItem("baton_refresh_token");
    localStorage.removeItem("baton_org_id");
    setUser(null);
    setOrganizationId(null);
  };

  const selectOrganization = (orgId: string) => {
    setOrganizationId(orgId);
    localStorage.setItem("baton_org_id", orgId);
  };

  const activeMembership = user?.memberships.find(
    (m) => m.organization_id === organizationId && m.is_active
  );

  return (
    <AuthContext.Provider
      value={{
        user,
        organizationId,
        role: activeMembership?.role ?? null,
        loading,
        login,
        logout,
        selectOrganization,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
