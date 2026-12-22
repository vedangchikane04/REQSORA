import type {
  GitHubStatusResponse,
  GoogleDriveStatusResponse,
  JiraStatusResponse,
  SlackStatusResponse,
} from "@/types/api";

export type ConnectionStatusLabel =
  | "Available to connect"
  | "Setup required"
  | "Connecting"
  | "Connected"
  | "Syncing"
  | "Connected · Healthy"
  | "Action required"
  | "Disconnected";

export interface DerivedConnectionState {
  status: ConnectionStatusLabel;
  detail: string;
  lastSyncedAt: string | null;
  lastError: string | null;
  mappedCount: number;
}

export function deriveGitHubConnectionState(
  data?: GitHubStatusResponse | null,
  options?: { isConnecting?: boolean; isError?: boolean; authenticated?: boolean }
): DerivedConnectionState {
  if (options?.isConnecting) {
    return {
      status: "Connecting",
      detail: "Redirecting to GitHub App installation flow.",
      lastSyncedAt: null,
      lastError: null,
      mappedCount: 0,
    };
  }
  if (!options?.authenticated) {
    return {
      status: "Setup required",
      detail: "Sign in to an organization workspace to inspect live GitHub App status.",
      lastSyncedAt: null,
      lastError: null,
      mappedCount: 0,
    };
  }
  if (options?.isError || !data) {
    return {
      status: "Action required",
      detail: "Unable to read GitHub App status from backend API.",
      lastSyncedAt: null,
      lastError: "Status check failed",
      mappedCount: 0,
    };
  }
  if (!data.app_configured) {
    return {
      status: "Setup required",
      detail: "Backend GitHub App credentials are not configured.",
      lastSyncedAt: null,
      lastError: null,
      mappedCount: 0,
    };
  }
  const inst = data.installation;
  if (!data.connected || !inst) {
    return {
      status: "Available to connect",
      detail: `GitHub App (${data.app_slug || "configured"}) is ready for installation.`,
      lastSyncedAt: null,
      lastError: null,
      mappedCount: 0,
    };
  }
  if (inst.status === "DISCONNECTED" || inst.status === "SUSPENDED") {
    return {
      status: "Disconnected",
      detail: inst.last_error || "GitHub App installation is suspended or disconnected.",
      lastSyncedAt: inst.last_synced_at,
      lastError: inst.last_error,
      mappedCount: data.mapped_project_count,
    };
  }
  if (inst.last_sync_status === "SYNCING") {
    return {
      status: "Syncing",
      detail: `Synchronizing repositories for ${inst.account_login}.`,
      lastSyncedAt: inst.last_synced_at,
      lastError: inst.last_error,
      mappedCount: data.mapped_project_count,
    };
  }
  if (
    inst.last_error ||
    inst.last_sync_status === "FAILED" ||
    inst.last_sync_status === "ERROR" ||
    inst.last_sync_status === "PARTIAL"
  ) {
    return {
      status: "Action required",
      detail: inst.last_error || "A recent GitHub synchronization reported an issue.",
      lastSyncedAt: inst.last_synced_at,
      lastError: inst.last_error,
      mappedCount: data.mapped_project_count,
    };
  }
  if (inst.last_sync_status === "SUCCESS" && inst.last_synced_at) {
    return {
      status: "Connected · Healthy",
      detail: `${inst.account_login} · ${data.repository_count} repositories accessible.`,
      lastSyncedAt: inst.last_synced_at,
      lastError: null,
      mappedCount: data.mapped_project_count,
    };
  }
  return {
    status: "Connected",
    detail: `${inst.account_login} authorized; run initial repository sync to verify data flow.`,
    lastSyncedAt: inst.last_synced_at,
    lastError: null,
    mappedCount: data.mapped_project_count,
  };
}

export function deriveJiraConnectionState(
  data?: JiraStatusResponse | null,
  options?: { isConnecting?: boolean; isError?: boolean; authenticated?: boolean }
): DerivedConnectionState {
  if (options?.isConnecting) {
    return {
      status: "Connecting",
      detail: "Starting Atlassian OAuth 2.0 (3LO) authorization.",
      lastSyncedAt: null,
      lastError: null,
      mappedCount: 0,
    };
  }
  if (!options?.authenticated) {
    return {
      status: "Setup required",
      detail: "Sign in to inspect workspace OAuth connection and Jira Cloud project mappings.",
      lastSyncedAt: null,
      lastError: null,
      mappedCount: 0,
    };
  }
  if (options?.isError || !data) {
    return {
      status: "Action required",
      detail: "Unable to query Jira Cloud integration status.",
      lastSyncedAt: null,
      lastError: "Status check failed",
      mappedCount: 0,
    };
  }
  if (!data.configured) {
    return {
      status: "Setup required",
      detail: "Set JIRA_CLIENT_ID and JIRA_CLIENT_SECRET on the backend.",
      lastSyncedAt: null,
      lastError: null,
      mappedCount: 0,
    };
  }
  if (!data.connected || data.connections.length === 0) {
    return {
      status: "Available to connect",
      detail: "Jira Cloud OAuth 2.0 is configured and ready to authorize.",
      lastSyncedAt: null,
      lastError: null,
      mappedCount: 0,
    };
  }
  const primary = data.connections[0];
  const anyError = data.connections.find((c) => c.last_error || c.last_sync_status === "FAILED");
  if (primary.last_sync_status === "SYNCING") {
    return {
      status: "Syncing",
      detail: `Syncing Jira issues from ${primary.site_name}.`,
      lastSyncedAt: primary.last_synced_at,
      lastError: primary.last_error,
      mappedCount: data.mapped_project_count,
    };
  }
  if (anyError || primary.status !== "ACTIVE") {
    return {
      status: "Action required",
      detail: anyError?.last_error || "Jira Cloud connection or recent sync requires attention.",
      lastSyncedAt: primary.last_synced_at,
      lastError: anyError?.last_error || null,
      mappedCount: data.mapped_project_count,
    };
  }
  if (primary.last_sync_status === "SUCCESS" && primary.last_synced_at) {
    return {
      status: "Connected · Healthy",
      detail: `${primary.site_name} · ${data.issue_count} synced issue(s).`,
      lastSyncedAt: primary.last_synced_at,
      lastError: null,
      mappedCount: data.mapped_project_count,
    };
  }
  return {
    status: "Connected",
    detail: `${primary.site_name} authorized; map a Jira project and run sync.`,
    lastSyncedAt: primary.last_synced_at,
    lastError: null,
    mappedCount: data.mapped_project_count,
  };
}

export function deriveSlackConnectionState(
  data?: SlackStatusResponse | null,
  options?: { isConnecting?: boolean; isError?: boolean; authenticated?: boolean }
): DerivedConnectionState {
  if (options?.isConnecting) {
    return {
      status: "Connecting",
      detail: "Starting Slack OAuth v2 workspace authorization.",
      lastSyncedAt: null,
      lastError: null,
      mappedCount: 0,
    };
  }
  if (!options?.authenticated) {
    return {
      status: "Setup required",
      detail: "Sign in to inspect workspace Slack connection and channel mappings.",
      lastSyncedAt: null,
      lastError: null,
      mappedCount: 0,
    };
  }
  if (options?.isError || !data) {
    return {
      status: "Action required",
      detail: "Unable to query Slack integration status.",
      lastSyncedAt: null,
      lastError: "Status check failed",
      mappedCount: 0,
    };
  }
  if (!data.configured) {
    return {
      status: "Setup required",
      detail: "Set SLACK_CLIENT_ID and SLACK_CLIENT_SECRET on the backend.",
      lastSyncedAt: null,
      lastError: null,
      mappedCount: 0,
    };
  }
  if (!data.connected || data.workspaces.length === 0) {
    return {
      status: "Available to connect",
      detail: "Slack OAuth v2 is configured and ready to authorize.",
      lastSyncedAt: null,
      lastError: null,
      mappedCount: 0,
    };
  }
  const primary = data.workspaces[0];
  const anyError = data.workspaces.find((w) => w.last_error || w.last_sync_status === "FAILED");
  if (primary.last_sync_status === "SYNCING") {
    return {
      status: "Syncing",
      detail: `Syncing channels in ${primary.team_name}.`,
      lastSyncedAt: primary.last_synced_at,
      lastError: primary.last_error,
      mappedCount: data.mapped_channel_count,
    };
  }
  if (anyError || primary.status !== "ACTIVE") {
    return {
      status: "Action required",
      detail: anyError?.last_error || "Slack workspace or recent sync requires attention.",
      lastSyncedAt: primary.last_synced_at,
      lastError: anyError?.last_error || null,
      mappedCount: data.mapped_channel_count,
    };
  }
  if (primary.last_sync_status === "SUCCESS" && primary.last_synced_at) {
    return {
      status: "Connected · Healthy",
      detail: `${primary.team_name} · ${data.message_count} discussion message(s) ingested.`,
      lastSyncedAt: primary.last_synced_at,
      lastError: null,
      mappedCount: data.mapped_channel_count,
    };
  }
  return {
    status: "Connected",
    detail: `${primary.team_name} authorized; map authorized channels to ingest threads.`,
    lastSyncedAt: primary.last_synced_at,
    lastError: null,
    mappedCount: data.mapped_channel_count,
  };
}

export function deriveDriveConnectionState(
  data?: GoogleDriveStatusResponse | null,
  options?: { isConnecting?: boolean; isError?: boolean; authenticated?: boolean }
): DerivedConnectionState {
  if (options?.isConnecting) {
    return {
      status: "Connecting",
      detail: "Starting Google OAuth 2.0 authorization.",
      lastSyncedAt: null,
      lastError: null,
      mappedCount: 0,
    };
  }
  if (!options?.authenticated) {
    return {
      status: "Setup required",
      detail: "Sign in to inspect Google Drive authorization and synced folders.",
      lastSyncedAt: null,
      lastError: null,
      mappedCount: 0,
    };
  }
  if (options?.isError || !data) {
    return {
      status: "Action required",
      detail: "Unable to query Google Drive integration status.",
      lastSyncedAt: null,
      lastError: "Status check failed",
      mappedCount: 0,
    };
  }
  if (!data.configured) {
    return {
      status: "Setup required",
      detail: "Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET on the backend.",
      lastSyncedAt: null,
      lastError: null,
      mappedCount: 0,
    };
  }
  const conn = data.connection;
  if (!data.connected || !conn) {
    return {
      status: "Available to connect",
      detail: "Google Drive OAuth 2.0 is configured and ready to authorize.",
      lastSyncedAt: null,
      lastError: null,
      mappedCount: 0,
    };
  }
  if (conn.status === "DISCONNECTED") {
    return {
      status: "Disconnected",
      detail: conn.last_error || "Google Drive connection was disconnected.",
      lastSyncedAt: conn.last_synced_at,
      lastError: conn.last_error,
      mappedCount: data.mapped_folder_count,
    };
  }
  if (conn.last_sync_status === "SYNCING") {
    return {
      status: "Syncing",
      detail: `Syncing documents from ${conn.google_account_email}.`,
      lastSyncedAt: conn.last_synced_at,
      lastError: conn.last_error,
      mappedCount: data.mapped_folder_count,
    };
  }
  if (
    conn.last_error ||
    conn.last_sync_status === "FAILED" ||
    conn.last_sync_status === "PARTIAL"
  ) {
    return {
      status: "Action required",
      detail: conn.last_error || "A recent Google Drive folder sync encountered an error.",
      lastSyncedAt: conn.last_synced_at,
      lastError: conn.last_error,
      mappedCount: data.mapped_folder_count,
    };
  }
  if (conn.last_sync_status === "SUCCESS" && conn.last_synced_at) {
    return {
      status: "Connected · Healthy",
      detail: `${conn.google_account_email} · ${data.document_count} document(s) processed.`,
      lastSyncedAt: conn.last_synced_at,
      lastError: null,
      mappedCount: data.mapped_folder_count,
    };
  }
  return {
    status: "Connected",
    detail: `${conn.google_account_email} authorized; map folders to ingest SOWs and specs.`,
    lastSyncedAt: conn.last_synced_at,
    lastError: null,
    mappedCount: data.mapped_folder_count,
  };
}
