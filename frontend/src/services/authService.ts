import { apiClient } from "@/lib/api-client";
import type { AuthResponse, CurrentUserResponse } from "@/types/api";

export interface RegisterPayload {
  email: string;
  password: string;
  full_name: string;
  organization_name?: string;
}

export interface LoginPayload {
  email: string;
  password: string;
}

export const authService = {
  register: async (payload: RegisterPayload): Promise<AuthResponse> => {
    const { data } = await apiClient.post<AuthResponse>("/auth/register", payload);
    return data;
  },
  login: async (payload: LoginPayload): Promise<AuthResponse> => {
    const { data } = await apiClient.post<AuthResponse>("/auth/login", payload);
    return data;
  },
  logout: async (): Promise<void> => {
    await apiClient.post("/auth/logout");
  },
  me: async (): Promise<CurrentUserResponse> => {
    const { data } = await apiClient.get<CurrentUserResponse>("/auth/me");
    return data;
  },
  updateProfile: async (payload: {
    full_name?: string;
    current_password?: string;
    new_password?: string;
  }): Promise<CurrentUserResponse> => {
    const { data } = await apiClient.patch<CurrentUserResponse>("/auth/me", payload);
    return data;
  },
};
