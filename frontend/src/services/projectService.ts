import { apiClient } from "@/lib/api-client";
import type {
  PaginatedResponse,
  Project,
  ProjectPriority,
  ProjectStatus,
} from "@/types/api";

export interface ProjectListParams {
  search?: string;
  status?: ProjectStatus | "";
  priority?: ProjectPriority | "";
  sort_by?: string;
  sort_order?: "asc" | "desc";
  page?: number;
  page_size?: number;
}

export interface ProjectPayload {
  name: string;
  description?: string | null;
  status: ProjectStatus;
  priority: ProjectPriority;
  start_date?: string | null;
  target_date?: string | null;
}

export const projectService = {
  list: async (params: ProjectListParams = {}): Promise<PaginatedResponse<Project>> => {
    const cleaned = Object.fromEntries(
      Object.entries(params).filter(([, v]) => v !== "" && v !== undefined && v !== null)
    );
    const { data } = await apiClient.get<PaginatedResponse<Project>>("/projects", {
      params: cleaned,
    });
    return data;
  },
  get: async (projectId: string): Promise<Project> => {
    const { data } = await apiClient.get<Project>(`/projects/${projectId}`);
    return data;
  },
  create: async (payload: ProjectPayload): Promise<Project> => {
    const { data } = await apiClient.post<Project>("/projects", payload);
    return data;
  },
  update: async (projectId: string, payload: Partial<ProjectPayload>): Promise<Project> => {
    const { data } = await apiClient.patch<Project>(`/projects/${projectId}`, payload);
    return data;
  },
  remove: async (projectId: string): Promise<void> => {
    await apiClient.delete(`/projects/${projectId}`);
  },
};
