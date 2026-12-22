import axios, { AxiosError } from "axios";

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api";

const TOKEN_KEY = "reqsora_access_token";
const ORG_KEY = "reqsora_active_org_id";
const LEGACY_TOKEN_KEY = "dg_access_token";
const LEGACY_ORG_KEY = "dg_active_org_id";

export const tokenStorage = {
  getToken: (): string | null => {
    const current = localStorage.getItem(TOKEN_KEY);
    if (current) return current;
    const legacy = localStorage.getItem(LEGACY_TOKEN_KEY);
    if (legacy) {
      localStorage.setItem(TOKEN_KEY, legacy);
      localStorage.removeItem(LEGACY_TOKEN_KEY);
    }
    return legacy;
  },
  setToken: (token: string): void => {
    localStorage.removeItem(LEGACY_TOKEN_KEY);
    localStorage.setItem(TOKEN_KEY, token);
  },
  clearToken: (): void => {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(LEGACY_TOKEN_KEY);
  },
  getActiveOrgId: (): string | null => {
    const current = localStorage.getItem(ORG_KEY);
    if (current) return current;
    const legacy = localStorage.getItem(LEGACY_ORG_KEY);
    if (legacy) {
      localStorage.setItem(ORG_KEY, legacy);
      localStorage.removeItem(LEGACY_ORG_KEY);
    }
    return legacy;
  },
  setActiveOrgId: (orgId: string): void => {
    localStorage.removeItem(LEGACY_ORG_KEY);
    localStorage.setItem(ORG_KEY, orgId);
  },
  clearActiveOrgId: (): void => {
    localStorage.removeItem(ORG_KEY);
    localStorage.removeItem(LEGACY_ORG_KEY);
  },
};

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    "Content-Type": "application/json",
  },
  timeout: 15000,
});

apiClient.interceptors.request.use((config) => {
  const token = tokenStorage.getToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  const activeOrgId = tokenStorage.getActiveOrgId();
  if (activeOrgId && !config.headers["X-Organization-ID"]) {
    config.headers["X-Organization-ID"] = activeOrgId;
  }
  return config;
});

export function getApiErrorMessage(error: unknown, fallback = "Something went wrong."): string {
  if (error instanceof AxiosError) {
    const detail = error.response?.data?.detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail) && detail.length > 0) {
      const first = detail[0];
      if (first?.msg) return String(first.msg);
    }
    if (error.message) return error.message;
  }
  if (error instanceof Error) return error.message;
  return fallback;
}
