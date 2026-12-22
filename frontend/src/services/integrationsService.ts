import { apiClient } from "@/lib/api-client";
import type {
  DriveFolderMapping,
  GoogleDriveConnection,
  GoogleDriveFolder,
  GoogleDriveStatusResponse,
  IntegrationSyncLog,
  JiraConnection,
  JiraIssue,
  JiraProjectMapping,
  JiraRemoteProject,
  JiraStatusResponse,
  OAuthUrlResponse,
  PaginatedResponse,
  SlackChannelMapping,
  SlackMessageItem,
  SlackRemoteChannel,
  SlackStatusResponse,
  SlackWorkspace,
} from "@/types/api";

export const integrationsService = {
  async listSyncLogs(params?: {
    provider?: string;
    project_id?: string;
  }): Promise<IntegrationSyncLog[]> {
    const { data } = await apiClient.get<IntegrationSyncLog[]>("/integrations/sync-logs", {
      params,
    });
    return data;
  },

  // --- Jira ---
  async getJiraStatus(): Promise<JiraStatusResponse> {
    const { data } = await apiClient.get<JiraStatusResponse>("/integrations/jira/status");
    return data;
  },
  async getJiraOAuthUrl(): Promise<OAuthUrlResponse> {
    const { data } = await apiClient.post<OAuthUrlResponse>("/integrations/jira/oauth-url");
    return data;
  },
  async completeJiraCallback(payload: { code: string; state: string }): Promise<JiraConnection[]> {
    const { data } = await apiClient.post<JiraConnection[]>(
      "/integrations/jira/callback",
      payload
    );
    return data;
  },
  async disconnectJira(connectionId: string): Promise<void> {
    await apiClient.delete(`/integrations/jira/connections/${connectionId}`);
  },
  async discoverJiraProjects(connectionId: string): Promise<JiraRemoteProject[]> {
    const { data } = await apiClient.get<JiraRemoteProject[]>(
      `/integrations/jira/connections/${connectionId}/projects`
    );
    return data;
  },
  async getProjectJiraOverview(projectId: string): Promise<{
    connected: boolean;
    connections: JiraConnection[];
    mappings: JiraProjectMapping[];
    issue_count: number;
    recent_sync_logs: IntegrationSyncLog[];
  }> {
    const { data } = await apiClient.get(`/projects/${projectId}/integrations/jira`);
    return data;
  },
  async mapJiraProject(
    projectId: string,
    payload: {
      jira_connection_id: string;
      jira_project_key: string;
      jira_project_name: string;
      jira_project_id?: string;
      trigger_initial_sync?: boolean;
    }
  ): Promise<{ mapping: JiraProjectMapping }> {
    const { data } = await apiClient.post(`/projects/${projectId}/integrations/jira/mappings`, {
      ...payload,
      trigger_initial_sync: payload.trigger_initial_sync ?? true,
    });
    return data;
  },
  async unmapJiraProject(projectId: string, mappingId: string): Promise<void> {
    await apiClient.delete(`/projects/${projectId}/integrations/jira/mappings/${mappingId}`);
  },
  async syncJiraProject(projectId: string, mappingId?: string): Promise<unknown[]> {
    const { data } = await apiClient.post(`/projects/${projectId}/integrations/jira/sync`, {
      mapping_id: mappingId ?? null,
      incremental: true,
    });
    return data;
  },
  async listProjectJiraIssues(
    projectId: string,
    params?: { search?: string; status?: string }
  ): Promise<PaginatedResponse<JiraIssue>> {
    const { data } = await apiClient.get<PaginatedResponse<JiraIssue>>(
      `/projects/${projectId}/integrations/jira/issues`,
      { params }
    );
    return data;
  },

  // --- Slack ---
  async getSlackStatus(): Promise<SlackStatusResponse> {
    const { data } = await apiClient.get<SlackStatusResponse>("/integrations/slack/status");
    return data;
  },
  async getSlackOAuthUrl(): Promise<OAuthUrlResponse> {
    const { data } = await apiClient.post<OAuthUrlResponse>("/integrations/slack/oauth-url");
    return data;
  },
  async completeSlackCallback(payload: { code: string; state: string }): Promise<SlackWorkspace> {
    const { data } = await apiClient.post<SlackWorkspace>(
      "/integrations/slack/callback",
      payload
    );
    return data;
  },
  async disconnectSlack(workspaceId: string): Promise<void> {
    await apiClient.delete(`/integrations/slack/workspaces/${workspaceId}`);
  },
  async discoverSlackChannels(workspaceId: string): Promise<SlackRemoteChannel[]> {
    const { data } = await apiClient.get<SlackRemoteChannel[]>(
      `/integrations/slack/workspaces/${workspaceId}/channels`
    );
    return data;
  },
  async getProjectSlackOverview(projectId: string): Promise<{
    connected: boolean;
    workspaces: SlackWorkspace[];
    mappings: SlackChannelMapping[];
    message_count: number;
    recent_sync_logs: IntegrationSyncLog[];
  }> {
    const { data } = await apiClient.get(`/projects/${projectId}/integrations/slack`);
    return data;
  },
  async mapSlackChannel(
    projectId: string,
    payload: {
      slack_workspace_id: string;
      channel_id: string;
      channel_name: string;
      is_private?: boolean;
      trigger_initial_sync?: boolean;
    }
  ): Promise<{ mapping: SlackChannelMapping }> {
    const { data } = await apiClient.post(`/projects/${projectId}/integrations/slack/mappings`, {
      ...payload,
      trigger_initial_sync: payload.trigger_initial_sync ?? true,
    });
    return data;
  },
  async unmapSlackChannel(projectId: string, mappingId: string): Promise<void> {
    await apiClient.delete(`/projects/${projectId}/integrations/slack/mappings/${mappingId}`);
  },
  async syncSlackProject(projectId: string, mappingId?: string): Promise<unknown[]> {
    const { data } = await apiClient.post(`/projects/${projectId}/integrations/slack/sync`, {
      mapping_id: mappingId ?? null,
      incremental: true,
    });
    return data;
  },
  async listProjectSlackMessages(
    projectId: string,
    params?: { search?: string }
  ): Promise<PaginatedResponse<SlackMessageItem>> {
    const { data } = await apiClient.get<PaginatedResponse<SlackMessageItem>>(
      `/projects/${projectId}/integrations/slack/messages`,
      { params }
    );
    return data;
  },

  // --- Google Drive ---
  async getDriveStatus(): Promise<GoogleDriveStatusResponse> {
    const { data } = await apiClient.get<GoogleDriveStatusResponse>(
      "/integrations/google-drive/status"
    );
    return data;
  },
  async getDriveOAuthUrl(): Promise<OAuthUrlResponse> {
    const { data } = await apiClient.post<OAuthUrlResponse>(
      "/integrations/google-drive/oauth-url"
    );
    return data;
  },
  async completeDriveCallback(payload: {
    code: string;
    state: string;
  }): Promise<GoogleDriveConnection> {
    const { data } = await apiClient.post<GoogleDriveConnection>(
      "/integrations/google-drive/callback",
      payload
    );
    return data;
  },
  async disconnectDrive(): Promise<void> {
    await apiClient.delete("/integrations/google-drive/connection");
  },
  async listDriveFolders(): Promise<GoogleDriveFolder[]> {
    const { data } = await apiClient.get<GoogleDriveFolder[]>(
      "/integrations/google-drive/folders"
    );
    return data;
  },
  async getProjectDriveOverview(projectId: string): Promise<{
    connected: boolean;
    connection: GoogleDriveConnection | null;
    mappings: DriveFolderMapping[];
    document_count: number;
    recent_sync_logs: IntegrationSyncLog[];
  }> {
    const { data } = await apiClient.get(`/projects/${projectId}/integrations/google-drive`);
    return data;
  },
  async mapDriveFolder(
    projectId: string,
    payload: { drive_folder_id: string; folder_name: string; trigger_initial_sync?: boolean }
  ): Promise<{ mapping: DriveFolderMapping }> {
    const { data } = await apiClient.post(
      `/projects/${projectId}/integrations/google-drive/mappings`,
      {
        ...payload,
        trigger_initial_sync: payload.trigger_initial_sync ?? true,
      }
    );
    return data;
  },
  async unmapDriveFolder(projectId: string, mappingId: string): Promise<void> {
    await apiClient.delete(
      `/projects/${projectId}/integrations/google-drive/mappings/${mappingId}`
    );
  },
  async syncDriveProject(projectId: string, mappingId?: string): Promise<unknown[]> {
    const { data } = await apiClient.post(
      `/projects/${projectId}/integrations/google-drive/sync`,
      { mapping_id: mappingId ?? null }
    );
    return data;
  },
};
