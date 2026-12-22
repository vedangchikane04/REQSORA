import { apiClient } from "@/lib/api-client";
import type {
  AuditLog,
  DashboardOverview,
  PaginatedResponse,
  ProjectDashboard,
} from "@/types/api";

export const dashboardService = {
  getOverview: async (): Promise<DashboardOverview> => {
    const { data } = await apiClient.get<DashboardOverview>("/dashboard/overview");
    return data;
  },
  getProjectDashboard: async (projectId: string): Promise<ProjectDashboard> => {
    const { data } = await apiClient.get<ProjectDashboard>(`/projects/${projectId}/dashboard`);
    return data;
  },
};

export const activityService = {
  listByOrganization: async (
    organizationId: string,
    page = 1,
    pageSize = 20
  ): Promise<PaginatedResponse<AuditLog>> => {
    const { data } = await apiClient.get<PaginatedResponse<AuditLog>>(
      `/organizations/${organizationId}/activities`,
      { params: { page, page_size: pageSize } }
    );
    return data;
  },
  listByProject: async (
    projectId: string,
    page = 1,
    pageSize = 20
  ): Promise<PaginatedResponse<AuditLog>> => {
    const { data } = await apiClient.get<PaginatedResponse<AuditLog>>(
      `/projects/${projectId}/activities`,
      { params: { page, page_size: pageSize } }
    );
    return data;
  },
};
