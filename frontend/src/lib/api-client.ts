import axios, { AxiosError } from "axios";

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api";

const TOKEN_KEY = "dg_access_token";
const ORG_KEY = "dg_active_org_id";

export const tokenStorage = {
  getToken: (): string | null => localStorage.getItem(TOKEN_KEY),
  setToken: (token: string): void => localStorage.setItem(TOKEN_KEY, token),
  clearToken: (): void => localStorage.removeItem(TOKEN_KEY),
  getActiveOrgId: (): string | null => localStorage.getItem(ORG_KEY),
  setActiveOrgId: (orgId: string): void => localStorage.setItem(ORG_KEY, orgId),
  clearActiveOrgId: (): void => localStorage.removeItem(ORG_KEY),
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
