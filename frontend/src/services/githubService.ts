import { apiClient } from "@/lib/api-client";
import type {
  GitHubInstallation,
  GitHubInstallUrlResponse,
  GitHubRepository,
  GitHubStatusResponse,
  OrganizationDevelopmentActivity,
  ProjectDevelopmentActivity,
  ProjectGitHubOverview,
  ProjectGitHubSyncResponse,
  ProjectRepoMapping,
  RepoSyncResult,
} from "@/types/api";

export const githubService = {
  async getStatus(): Promise<GitHubStatusResponse> {
    const { data } = await apiClient.get<GitHubStatusResponse>("/integrations/github/status");
    return data;
  },

  async getInstallUrl(): Promise<GitHubInstallUrlResponse> {
    const { data } = await apiClient.post<GitHubInstallUrlResponse>(
      "/integrations/github/install-url"
    );
    return data;
  },

  async completeCallback(payload: {
    installation_id: number;
    setup_action?: string | null;
    state: string;
    code?: string | null;
  }): Promise<{ installation: GitHubInstallation; repositories: GitHubRepository[] }> {
    const { data } = await apiClient.post<{
      installation: GitHubInstallation;
      repositories: GitHubRepository[];
    }>("/integrations/github/callback", payload);
    return data;
  },

  async disconnectInstallation(): Promise<void> {
    await apiClient.delete("/integrations/github/installation");
  },

  async listRepositories(params?: {
    search?: string;
    mapped_filter?: "mapped" | "unmapped" | "";
  }): Promise<GitHubRepository[]> {
    const query: Record<string, string> = {};
    if (params?.search?.trim()) query.search = params.search.trim();
    if (params?.mapped_filter) query.mapped_filter = params.mapped_filter;
    const { data } = await apiClient.get<GitHubRepository[]>(
      "/integrations/github/repositories",
      { params: query }
    );
    return data;
  },

  async refreshRepositories(): Promise<GitHubRepository[]> {
    const { data } = await apiClient.post<GitHubRepository[]>(
      "/integrations/github/repositories/refresh"
    );
    return data;
  },

  async getOrganizationActivity(params?: {
    event_type?: string;
    page?: number;
    page_size?: number;
  }): Promise<OrganizationDevelopmentActivity> {
    const query: Record<string, string | number> = {};
    if (params?.event_type) query.event_type = params.event_type;
    if (params?.page) query.page = params.page;
    if (params?.page_size) query.page_size = params.page_size;
    const { data } = await apiClient.get<OrganizationDevelopmentActivity>(
      "/integrations/github/activity",
      { params: query }
    );
    return data;
  },

  async getProjectOverview(projectId: string): Promise<ProjectGitHubOverview> {
    const { data } = await apiClient.get<ProjectGitHubOverview>(
      `/projects/${projectId}/integrations/github`
    );
    return data;
  },

  async mapRepositoryToProject(
    projectId: string,
    payload: { github_repository_id: string; trigger_initial_sync?: boolean }
  ): Promise<{ mapping: ProjectRepoMapping; sync_result: RepoSyncResult | null }> {
    const { data } = await apiClient.post<{
      mapping: ProjectRepoMapping;
      sync_result: RepoSyncResult | null;
    }>(`/projects/${projectId}/integrations/github/mappings`, {
      github_repository_id: payload.github_repository_id,
      trigger_initial_sync: payload.trigger_initial_sync ?? true,
    });
    return data;
  },

  async unmapRepositoryFromProject(projectId: string, mappingId: string): Promise<void> {
    await apiClient.delete(`/projects/${projectId}/integrations/github/mappings/${mappingId}`);
  },

  async syncProjectRepositories(
    projectId: string,
    githubRepositoryId?: string
  ): Promise<ProjectGitHubSyncResponse> {
    const { data } = await apiClient.post<ProjectGitHubSyncResponse>(
      `/projects/${projectId}/integrations/github/sync`,
      githubRepositoryId ? { github_repository_id: githubRepositoryId } : {}
    );
    return data;
  },

  async getProjectDevelopmentActivity(
    projectId: string,
    params?: { event_type?: string; page?: number; page_size?: number }
  ): Promise<ProjectDevelopmentActivity> {
    const query: Record<string, string | number> = {};
    if (params?.event_type) query.event_type = params.event_type;
    if (params?.page) query.page = params.page;
    if (params?.page_size) query.page_size = params.page_size;
    const { data } = await apiClient.get<ProjectDevelopmentActivity>(
      `/projects/${projectId}/development-activity`,
      { params: query }
    );
    return data;
  },
};
