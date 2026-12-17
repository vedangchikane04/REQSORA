import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { tokenStorage } from "@/lib/api-client";
import { authService, type LoginPayload, type RegisterPayload } from "@/services/authService";
import type { OrganizationMembershipSummary, User } from "@/types/api";

interface AuthContextValue {
  user: User | null;
  organizations: OrganizationMembershipSummary[];
  activeOrganization: OrganizationMembershipSummary | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (payload: LoginPayload) => Promise<void>;
  register: (payload: RegisterPayload) => Promise<void>;
  logout: () => Promise<void>;
  switchOrganization: (organizationId: string) => void;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const queryClient = useQueryClient();
  const [user, setUser] = useState<User | null>(null);
  const [organizations, setOrganizations] = useState<OrganizationMembershipSummary[]>([]);
  const [activeOrgId, setActiveOrgId] = useState<string | null>(() =>
    tokenStorage.getActiveOrgId()
  );
  const [isLoading, setIsLoading] = useState<boolean>(() => Boolean(tokenStorage.getToken()));

  const syncOrgSelection = useCallback(
    (orgs: OrganizationMembershipSummary[], preferredId?: string | null) => {
      const candidate = preferredId ?? tokenStorage.getActiveOrgId();
      const valid = orgs.find((o) => o.organization_id === candidate);
      const selected = valid?.organization_id ?? orgs[0]?.organization_id ?? null;
      if (selected) {
        tokenStorage.setActiveOrgId(selected);
      } else {
        tokenStorage.clearActiveOrgId();
      }
      setActiveOrgId(selected);
    },
    []
  );

  const refreshUser = useCallback(async () => {
    const token = tokenStorage.getToken();
    if (!token) {
      setUser(null);
      setOrganizations([]);
      setActiveOrgId(null);
      setIsLoading(false);
      return;
    }

    try {
      const res = await authService.me();
      setUser(res.user);
      setOrganizations(res.organizations);
      syncOrgSelection(res.organizations);
    } catch {
      tokenStorage.clearToken();
      tokenStorage.clearActiveOrgId();
      setUser(null);
      setOrganizations([]);
      setActiveOrgId(null);
    } finally {
      setIsLoading(false);
    }
  }, [syncOrgSelection]);

  useEffect(() => {
    void refreshUser();
  }, [refreshUser]);

  const login = useCallback(
    async (payload: LoginPayload) => {
      const res = await authService.login(payload);
      tokenStorage.setToken(res.access_token);
      setUser(res.user);
      setOrganizations(res.organizations);
      syncOrgSelection(res.organizations);
      queryClient.clear();
    },
    [queryClient, syncOrgSelection]
  );

  const register = useCallback(
    async (payload: RegisterPayload) => {
      const res = await authService.register(payload);
      tokenStorage.setToken(res.access_token);
      setUser(res.user);
      setOrganizations(res.organizations);
      syncOrgSelection(res.organizations, res.organizations[0]?.organization_id ?? null);
      queryClient.clear();
    },
    [queryClient, syncOrgSelection]
  );

  const logout = useCallback(async () => {
    try {
      if (tokenStorage.getToken()) {
        await authService.logout();
      }
    } catch {
      // Ignore network errors during client-side sign-out cleanup
    } finally {
      tokenStorage.clearToken();
      tokenStorage.clearActiveOrgId();
      setUser(null);
      setOrganizations([]);
      setActiveOrgId(null);
      queryClient.clear();
    }
  }, [queryClient]);

  const switchOrganization = useCallback(
    (organizationId: string) => {
      const exists = organizations.some((o) => o.organization_id === organizationId);
      if (!exists) return;
      tokenStorage.setActiveOrgId(organizationId);
      setActiveOrgId(organizationId);
      queryClient.invalidateQueries();
    },
    [organizations, queryClient]
  );

  const activeOrganization = useMemo(
    () => organizations.find((o) => o.organization_id === activeOrgId) ?? organizations[0] ?? null,
    [organizations, activeOrgId]
  );

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      organizations,
      activeOrganization,
      isAuthenticated: Boolean(user),
      isLoading,
      login,
      register,
      logout,
      switchOrganization,
      refreshUser,
    }),
    [
      user,
      organizations,
      activeOrganization,
      isLoading,
      login,
      register,
      logout,
      switchOrganization,
      refreshUser,
    ]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
