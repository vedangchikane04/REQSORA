import { apiClient } from "@/lib/api-client";
import type {
  PaginatedResponse,
  ProjectPriority,
  ProjectRequirement,
  RequirementStatus,
} from "@/types/api";

export interface RequirementListParams {
  search?: string;
  status?: RequirementStatus | "";
  priority?: ProjectPriority | "";
  category?: string;
  sort_by?: string;
  sort_order?: "asc" | "desc";
  page?: number;
  page_size?: number;
}

export interface RequirementPayload {
  requirement_code: string;
  title: string;
  description?: string | null;
  category?: string | null;
  priority: ProjectPriority;
  acceptance_criteria?: string | null;
  current_status: RequirementStatus;
}

export const requirementService = {
  listByProject: async (
    projectId: string,
    params: RequirementListParams = {}
  ): Promise<PaginatedResponse<ProjectRequirement>> => {
    const cleaned = Object.fromEntries(
      Object.entries(params).filter(([, v]) => v !== "" && v !== undefined && v !== null)
    );
    const { data } = await apiClient.get<PaginatedResponse<ProjectRequirement>>(
      `/projects/${projectId}/requirements`,
      { params: cleaned }
    );
    return data;
  },
  create: async (
    projectId: string,
    payload: RequirementPayload
  ): Promise<ProjectRequirement> => {
    const { data } = await apiClient.post<ProjectRequirement>(
      `/projects/${projectId}/requirements`,
      payload
    );
    return data;
  },
  update: async (
    requirementId: string,
    payload: Partial<RequirementPayload>
  ): Promise<ProjectRequirement> => {
    const { data } = await apiClient.patch<ProjectRequirement>(
      `/requirements/${requirementId}`,
      payload
    );
    return data;
  },
  remove: async (requirementId: string): Promise<void> => {
    await apiClient.delete(`/requirements/${requirementId}`);
  },
  approve: async (
    requirementId: string,
    decisionNotes?: string
  ): Promise<ProjectRequirement> => {
    const { data } = await apiClient.post<ProjectRequirement>(
      `/requirements/${requirementId}/approve`,
      decisionNotes ? { decision_notes: decisionNotes } : {}
    );
    return data;
  },
  reject: async (
    requirementId: string,
    decisionNotes?: string
  ): Promise<ProjectRequirement> => {
    const { data } = await apiClient.post<ProjectRequirement>(
      `/requirements/${requirementId}/reject`,
      decisionNotes ? { decision_notes: decisionNotes } : {}
    );
    return data;
  },
};
