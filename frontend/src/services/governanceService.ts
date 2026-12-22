import { apiClient } from "@/lib/api-client";
import type {
  ApprovalItem,
  AutomationConfigItem,
  AutomationEventItem,
  ChangeRequestItem,
  GeneratedReportItem,
  NotificationItem,
  NotificationPreferenceItem,
  OutboundDeliveryItem,
} from "@/types/api";

export const governanceService = {
  // --- Change Requests & Approvals ---
  async listChangeRequests(projectId?: string): Promise<ChangeRequestItem[]> {
    const { data } = await apiClient.get<ChangeRequestItem[]>("/change-requests", {
      params: projectId ? { project_id: projectId } : undefined,
    });
    return data;
  },
  async createChangeRequest(
    projectId: string,
    payload: {
      title: string;
      description?: string;
      source_type?: string;
      scope_impact?: string;
      schedule_impact?: string;
      cost_impact?: string;
      submit_immediately?: boolean;
    }
  ): Promise<ChangeRequestItem> {
    const { data } = await apiClient.post<ChangeRequestItem>(
      `/projects/${projectId}/change-requests`,
      payload
    );
    return data;
  },
  async updateChangeRequest(
    crId: string,
    payload: { status?: string; scope_impact?: string; schedule_impact?: string }
  ): Promise<ChangeRequestItem> {
    const { data } = await apiClient.patch<ChangeRequestItem>(`/change-requests/${crId}`, payload);
    return data;
  },
  async runCrAiImpact(crId: string): Promise<ChangeRequestItem> {
    const { data } = await apiClient.post<ChangeRequestItem>(`/change-requests/${crId}/ai-impact`);
    return data;
  },
  async decideChangeRequest(
    crId: string,
    decision: "APPROVED" | "REJECTED",
    decisionNotes?: string
  ): Promise<ChangeRequestItem> {
    const { data } = await apiClient.post<ChangeRequestItem>(`/change-requests/${crId}/decide`, {
      decision,
      decision_notes: decisionNotes,
    });
    return data;
  },
  async listApprovals(projectId?: string): Promise<ApprovalItem[]> {
    const { data } = await apiClient.get<ApprovalItem[]>("/approvals", {
      params: projectId ? { project_id: projectId } : undefined,
    });
    return data;
  },
  async decideApproval(
    approvalId: string,
    decision: "APPROVED" | "REJECTED",
    decisionNotes?: string
  ): Promise<ApprovalItem> {
    const { data } = await apiClient.post<ApprovalItem>(`/approvals/${approvalId}/decide`, {
      decision,
      decision_notes: decisionNotes,
    });
    return data;
  },

  // --- Automations (n8n infrastructure) ---
  async listEventTypes(): Promise<string[]> {
    const { data } = await apiClient.get<string[]>("/automations/event-types");
    return data;
  },
  async listAutomationConfigs(projectId?: string): Promise<AutomationConfigItem[]> {
    const { data } = await apiClient.get<AutomationConfigItem[]>("/automations/configs", {
      params: projectId ? { project_id: projectId } : undefined,
    });
    return data;
  },
  async createAutomationConfig(payload: {
    project_id?: string | null;
    name: string;
    description?: string;
    trigger_event_type: string;
    n8n_base_url?: string;
    webhook_url: string;
    auth_header_name?: string;
    shared_secret?: string;
    enabled?: boolean;
  }): Promise<AutomationConfigItem> {
    const { data } = await apiClient.post<AutomationConfigItem>("/automations/configs", payload);
    return data;
  },
  async updateAutomationConfig(
    configId: string,
    payload: { enabled?: boolean; webhook_url?: string; trigger_event_type?: string }
  ): Promise<AutomationConfigItem> {
    const { data } = await apiClient.patch<AutomationConfigItem>(
      `/automations/configs/${configId}`,
      payload
    );
    return data;
  },
  async deleteAutomationConfig(configId: string): Promise<void> {
    await apiClient.delete(`/automations/configs/${configId}`);
  },
  async testAutomationConfig(
    configId: string
  ): Promise<{ success: boolean; http_status_code: number | null; message: string }> {
    const { data } = await apiClient.post(`/automations/configs/${configId}/test`);
    return data;
  },
  async listAutomationEvents(): Promise<AutomationEventItem[]> {
    const { data } = await apiClient.get<AutomationEventItem[]>("/automations/events");
    return data;
  },
  async retryAutomationEvent(eventId: string): Promise<AutomationEventItem> {
    const { data } = await apiClient.post<AutomationEventItem>(
      `/automations/events/${eventId}/retry`
    );
    return data;
  },
  async listOutboundDeliveries(): Promise<OutboundDeliveryItem[]> {
    const { data } = await apiClient.get<OutboundDeliveryItem[]>("/automations/deliveries");
    return data;
  },

  // --- Notifications ---
  async listNotifications(
    unreadOnly = false
  ): Promise<{ unread_count: number; items: NotificationItem[] }> {
    const { data } = await apiClient.get("/notifications", {
      params: { unread_only: unreadOnly },
    });
    return data;
  },
  async markNotificationRead(notificationId: string): Promise<void> {
    await apiClient.post(`/notifications/${notificationId}/read`);
  },
  async markAllNotificationsRead(): Promise<void> {
    await apiClient.post("/notifications/read-all");
  },
  async getNotificationPreferences(): Promise<NotificationPreferenceItem> {
    const { data } = await apiClient.get<NotificationPreferenceItem>(
      "/notifications/preferences"
    );
    return data;
  },
  async updateNotificationPreferences(payload: {
    in_app_enabled: boolean;
    email_enabled: boolean;
    muted_event_types: string[];
  }): Promise<NotificationPreferenceItem> {
    const { data } = await apiClient.put<NotificationPreferenceItem>(
      "/notifications/preferences",
      payload
    );
    return data;
  },

  // --- Reports ---
  async listReports(projectId?: string): Promise<GeneratedReportItem[]> {
    const { data } = await apiClient.get<GeneratedReportItem[]>("/reports", {
      params: projectId ? { project_id: projectId } : undefined,
    });
    return data;
  },
  async generateReport(payload: {
    project_id?: string | null;
    report_type: string;
    title?: string;
  }): Promise<GeneratedReportItem> {
    const { data } = await apiClient.post<GeneratedReportItem>("/reports/generate", payload);
    return data;
  },
  async downloadReportPdf(reportId: string, filename: string): Promise<void> {
    const { data } = await apiClient.get<Blob>(`/reports/${reportId}/pdf`, {
      responseType: "blob",
    });
    const url = URL.createObjectURL(data);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  },
};
