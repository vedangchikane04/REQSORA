export type OrgRole = "OWNER" | "ADMIN" | "PROJECT_MANAGER" | "MEMBER" | "VIEWER";

export type ProjectStatus =
  | "PLANNING"
  | "ACTIVE"
  | "ON_HOLD"
  | "COMPLETED"
  | "CANCELLED";

export type ProjectPriority = "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";

export type RequirementStatus =
  | "NOT_STARTED"
  | "IN_PROGRESS"
  | "EVIDENCE_FOUND"
  | "NEEDS_VERIFICATION"
  | "VERIFIED"
  | "BLOCKED"
  | "INCOMPLETE"
  | "UNCERTAIN";

export interface User {
  id: string;
  email: string;
  full_name: string;
  created_at: string;
  updated_at: string;
}

export interface OrganizationMembershipSummary {
  organization_id: string;
  organization_name: string;
  organization_slug: string;
  role: OrgRole;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  expires_in_minutes: number;
  user: User;
  organizations: OrganizationMembershipSummary[];
}

export interface CurrentUserResponse {
  user: User;
  organizations: OrganizationMembershipSummary[];
}

export interface Organization {
  id: string;
  name: string;
  slug: string;
  role?: OrgRole | null;
  member_count?: number | null;
  project_count?: number | null;
  created_at: string;
  updated_at: string;
}

export interface OrganizationMember {
  id: string;
  organization_id: string;
  user_id: string;
  email: string;
  full_name: string;
  role: OrgRole;
  created_at: string;
}

export interface Project {
  id: string;
  organization_id: string;
  name: string;
  description: string | null;
  status: ProjectStatus;
  priority: ProjectPriority;
  start_date: string | null;
  target_date: string | null;
  created_by: string | null;
  requirement_count: number;
  verified_requirement_count: number;
  progress_percentage: number;
  created_at: string;
  updated_at: string;
}

export interface ProjectRequirement {
  id: string;
  project_id: string;
  organization_id: string;
  requirement_code: string;
  title: string;
  description: string | null;
  category: string | null;
  priority: ProjectPriority;
  acceptance_criteria: string | null;
  current_status: RequirementStatus;
  confidence_score: number | null;
  approval_status?: string;
  approved_by?: string | null;
  approved_at?: string | null;
  source_type?: string;
  source_document_id?: string | null;
  created_at: string;
  updated_at: string;
}

export interface AuditLog {
  id: string;
  organization_id: string | null;
  project_id: string | null;
  actor_type: string;
  actor_id: string | null;
  actor_name: string | null;
  action: string;
  entity_type: string;
  entity_id: string | null;
  metadata: Record<string, unknown> | null;
  created_at: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface DashboardOverview {
  organization_id: string;
  organization_name: string;
  metrics: {
    total_projects: number;
    active_projects: number;
    at_risk_projects?: number;
    total_requirements: number;
    open_delivery_risks: number | null;
    risk_intelligence_enabled: boolean;
    open_scope_drift_findings?: number;
    requirements_awaiting_verification: number;
    requirements_without_evidence?: number;
    pending_approvals: number;
  };
  project_status_breakdown: { status: string; count: number }[];
  requirement_status_breakdown: { status: string; count: number }[];
  integration_health?: IntegrationHealthItem[];
  projects: {
    id: string;
    name: string;
    status: ProjectStatus;
    priority: ProjectPriority;
    target_date: string | null;
    requirement_count: number;
    verified_requirement_count: number;
    progress_percentage: number;
  }[];
  recent_activities: AuditLog[];
}

export interface IntegrationHealthItem {
  provider: string;
  configured: boolean;
  connected: boolean;
  status: string;
  last_synced_at: string | null;
  last_error: string | null;
  mapped_count: number;
}

export interface ProjectDashboard {
  project_id: string;
  project_name: string;
  project_status: string;
  target_date: string | null;
  health_score: number | null;
  health_status: string;
  requirement_count: number;
  verified_requirement_count: number;
  requirement_coverage_pct: number;
  evidence_completeness_pct: number;
  scope_drift_count: number;
  open_risks_count: number;
  blockers_count: number;
  pending_approvals_count: number;
  pull_requests_count: number;
  commits_count: number;
  jira_issues_count: number;
  slack_messages_count: number;
  documents_count: number;
  risk_history: { recorded_at: string; overall_risk_score: number; risk_level: string }[];
  upcoming_milestones: { title: string; due_date: string; status: string }[];
  recent_activities: AuditLog[];
}

export interface GitHubInstallation {
  id: string;
  organization_id: string;
  installation_id: number;
  account_login: string;
  account_type: string;
  account_avatar_url: string | null;
  target_type: string | null;
  repository_selection: string;
  permissions: Record<string, string> | null;
  status: string;
  installed_by_user_id: string | null;
  installed_at: string;
  last_synced_at: string | null;
  last_sync_status: string | null;
  last_error: string | null;
  created_at: string;
  updated_at: string;
}

export interface GitHubStatusResponse {
  app_configured: boolean;
  webhook_configured: boolean;
  app_slug: string | null;
  connected: boolean;
  installation: GitHubInstallation | null;
  repository_count: number;
  mapped_project_count: number;
}

export interface GitHubInstallUrlResponse {
  install_url: string;
  state: string;
  expires_in_minutes: number;
  app_slug: string;
}

export interface MappedProjectSummary {
  mapping_id: string;
  project_id: string;
  project_name: string;
  sync_enabled: boolean;
  last_synced_at: string | null;
  last_sync_status: string | null;
  last_sync_error: string | null;
}

export interface GitHubRepository {
  id: string;
  organization_id: string;
  github_installation_id: string;
  github_repo_id: number;
  owner_login: string;
  name: string;
  full_name: string;
  default_branch: string | null;
  is_private: boolean;
  archived: boolean;
  html_url: string | null;
  description: string | null;
  language: string | null;
  pushed_at: string | null;
  is_active: boolean;
  last_synced_at: string | null;
  last_sync_status: string | null;
  last_sync_error: string | null;
  mapped_projects: MappedProjectSummary[];
  created_at: string;
  updated_at: string;
}

export interface ProjectRepoMapping {
  id: string;
  organization_id: string;
  project_id: string;
  github_repository_id: string;
  repository_full_name: string;
  repository_html_url: string | null;
  default_branch: string | null;
  is_private: boolean;
  sync_enabled: boolean;
  last_synced_at: string | null;
  last_sync_status: string | null;
  last_sync_error: string | null;
  created_at: string;
  updated_at: string;
}

export interface RepoSyncResult {
  github_repository_id: string;
  full_name: string;
  status: string;
  branches_synced: number;
  commits_synced: number;
  pull_requests_synced: number;
  reviews_synced: number;
  check_runs_synced: number;
  error: string | null;
  synced_at: string;
}

export interface ProjectGitHubSyncResponse {
  project_id: string;
  results: RepoSyncResult[];
}

export interface DevelopmentActivitySummary {
  pull_request_count: number;
  open_pr_count: number;
  merged_pr_count: number;
  commit_count: number;
  review_count: number;
  check_run_count: number;
  branch_count: number;
  last_synced_at: string | null;
}

export interface ProjectGitHubOverview {
  connected: boolean;
  installation_status: string | null;
  mappings: ProjectRepoMapping[];
  summary: DevelopmentActivitySummary;
}

export interface PullRequestReview {
  id: string;
  organization_id: string;
  project_id: string;
  pull_request_id: string;
  external_review_id: number;
  reviewer_handle: string | null;
  state: string;
  body: string | null;
  commit_sha: string | null;
  html_url: string | null;
  submitted_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface CICheckRun {
  id: string;
  organization_id: string;
  project_id: string;
  github_repository_id: string | null;
  pull_request_id: string | null;
  external_check_id: number;
  source_type: string;
  name: string;
  head_sha: string;
  head_branch: string | null;
  status: string;
  conclusion: string | null;
  details_url: string | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface PullRequestItem {
  id: string;
  organization_id: string;
  project_id: string;
  github_repository_id: string | null;
  external_pr_id: number | null;
  external_pr_number: number;
  repository_name: string;
  title: string;
  author_handle: string | null;
  status: string;
  draft: boolean;
  base_branch: string | null;
  head_branch: string | null;
  opened_at: string | null;
  closed_at: string | null;
  merged_at: string | null;
  last_synced_at: string | null;
  url: string | null;
  review_count: number;
  latest_review_state: string | null;
  ci_status: string | null;
  reviews: PullRequestReview[];
  created_at: string;
  updated_at: string;
}

export interface GitHubBranch {
  id: string;
  organization_id: string;
  project_id: string;
  github_repository_id: string;
  name: string;
  head_sha: string | null;
  is_default: boolean;
  is_protected: boolean;
  last_commit_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface DevelopmentEvent {
  id: string;
  organization_id: string;
  project_id: string;
  github_repository_id: string | null;
  source_provider: string;
  event_type: string;
  external_id: string | null;
  author_identifier: string | null;
  branch_name: string | null;
  html_url: string | null;
  title: string;
  payload: Record<string, unknown> | null;
  occurred_at: string;
  created_at: string;
}

export interface ProjectDevelopmentActivity {
  summary: DevelopmentActivitySummary;
  pull_requests: PullRequestItem[];
  branches: GitHubBranch[];
  check_runs: CICheckRun[];
  events: PaginatedResponse<DevelopmentEvent>;
}

export interface OrganizationDevelopmentActivity {
  summary: DevelopmentActivitySummary;
  pull_requests: PullRequestItem[];
  check_runs: CICheckRun[];
  events: PaginatedResponse<DevelopmentEvent>;
}

export interface IntegrationSyncLog {
  id: string;
  organization_id: string;
  project_id: string | null;
  provider: string;
  sync_mode: string;
  status: string;
  items_synced: number;
  details: Record<string, unknown> | null;
  error_message: string | null;
  triggered_by_user_id: string | null;
  started_at: string;
  completed_at: string | null;
}

export interface OAuthUrlResponse {
  auth_url: string;
  state: string;
  expires_in_minutes: number;
}

export interface JiraConnection {
  id: string;
  organization_id: string;
  cloud_id: string;
  site_url: string;
  site_name: string;
  scopes: string | null;
  status: string;
  connected_at: string;
  last_synced_at: string | null;
  last_sync_status: string | null;
  last_error: string | null;
}

export interface JiraRemoteProject {
  id: string;
  key: string;
  name: string;
  project_type_key: string | null;
}

export interface JiraStatusResponse {
  configured: boolean;
  webhook_configured: boolean;
  connected: boolean;
  connections: JiraConnection[];
  mapped_project_count: number;
  issue_count: number;
  recent_sync_logs: IntegrationSyncLog[];
}

export interface JiraProjectMapping {
  id: string;
  organization_id: string;
  project_id: string;
  jira_connection_id: string;
  jira_project_id: string | null;
  jira_project_key: string;
  jira_project_name: string;
  sync_enabled: boolean;
  last_synced_at: string | null;
  last_sync_status: string | null;
  last_sync_error: string | null;
}

export interface JiraIssue {
  id: string;
  project_id: string;
  issue_key: string;
  issue_type: string;
  summary: string;
  description: string | null;
  status: string;
  status_category: string | null;
  priority: string | null;
  assignee_name: string | null;
  reporter_name: string | null;
  epic_key: string | null;
  sprint_name: string | null;
  labels: string[] | null;
  components: string[] | null;
  external_url: string | null;
  external_updated_at: string | null;
}

export interface SlackWorkspace {
  id: string;
  organization_id: string;
  team_id: string;
  team_name: string;
  bot_user_id: string | null;
  scopes: string | null;
  status: string;
  connected_at: string;
  last_synced_at: string | null;
  last_sync_status: string | null;
  last_error: string | null;
}

export interface SlackRemoteChannel {
  id: string;
  name: string;
  is_private: boolean;
  is_member: boolean;
  num_members: number | null;
}

export interface SlackStatusResponse {
  configured: boolean;
  signing_secret_configured: boolean;
  connected: boolean;
  workspaces: SlackWorkspace[];
  mapped_channel_count: number;
  message_count: number;
  recent_sync_logs: IntegrationSyncLog[];
}

export interface SlackChannelMapping {
  id: string;
  project_id: string;
  slack_workspace_id: string;
  channel_id: string;
  channel_name: string;
  is_private: boolean;
  last_synced_at: string | null;
  last_sync_status: string | null;
  last_sync_error: string | null;
}

export interface SlackMessageItem {
  id: string;
  project_id: string;
  channel_id: string;
  channel_name: string | null;
  message_ts: string;
  thread_ts: string | null;
  is_thread_reply: boolean;
  user_name: string | null;
  text: string;
  permalink: string | null;
  posted_at: string;
}

export interface GoogleDriveConnection {
  id: string;
  organization_id: string;
  google_account_email: string;
  scopes: string | null;
  status: string;
  connected_at: string;
  last_synced_at: string | null;
  last_sync_status: string | null;
  last_error: string | null;
}

export interface GoogleDriveFolder {
  id: string;
  name: string;
  modified_time: string | null;
  web_view_link: string | null;
}

export interface GoogleDriveStatusResponse {
  configured: boolean;
  connected: boolean;
  connection: GoogleDriveConnection | null;
  mapped_folder_count: number;
  document_count: number;
  recent_sync_logs: IntegrationSyncLog[];
}

export interface DriveFolderMapping {
  id: string;
  project_id: string;
  drive_folder_id: string;
  folder_name: string;
  last_synced_at: string | null;
  last_sync_status: string | null;
  last_sync_error: string | null;
}

export interface DocumentItem {
  id: string;
  organization_id: string;
  project_id: string;
  title: string;
  filename: string;
  source_type: string;
  external_file_id: string | null;
  external_url: string | null;
  mime_type: string | null;
  file_size_bytes: number;
  document_type: string;
  classification_confidence: number | null;
  processing_status: string;
  processing_error: string | null;
  current_version_number: number;
  checksum_sha256: string | null;
  last_processed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface DocumentDetail {
  document: DocumentItem;
  versions: {
    id: string;
    version_number: number;
    checksum_sha256: string;
    page_count: number | null;
    word_count: number;
    created_at: string;
  }[];
  jobs: {
    id: string;
    status: string;
    attempt_count: number;
    error_message: string | null;
    started_at: string | null;
    completed_at: string | null;
  }[];
  chunks: {
    id: string;
    chunk_index: number;
    page_number: number | null;
    section_title: string | null;
    content: string;
    token_count: number;
    embedding_provider: string | null;
    embedding_model: string | null;
  }[];
}

export interface DocumentSearchResponse {
  query: string;
  retrieval_backend: string;
  embedding_provider: string;
  hits: {
    chunk_id: string;
    document_id: string;
    document_title: string;
    document_type: string;
    page_number: number | null;
    section_title: string | null;
    content: string;
    score: number;
    retrieval_backend: string;
  }[];
}

export interface RequirementAISuggestion {
  id: string;
  project_id: string;
  requirement_id: string | null;
  source_document_id: string | null;
  suggested_title: string;
  requirement_type: string;
  intent: string | null;
  acceptance_criteria: string | null;
  dependencies: string[] | null;
  deliverables: string[] | null;
  constraints: string[] | null;
  ambiguities: string[] | null;
  missing_information: string[] | null;
  conflicting_requirements: string[] | null;
  client_commitments: string[] | null;
  confidence_score: number | null;
  review_status: string;
  created_at: string;
}

export interface RequirementEvidenceItem {
  id: string;
  requirement_id: string;
  evidence_type: string;
  source_type: string | null;
  source_identifier: string | null;
  source_url: string | null;
  relevant_text: string | null;
  summary: string | null;
  evidence_status: string;
  confidence_score: number | null;
  ai_explanation: string | null;
  review_status: string;
  created_at: string;
}

export interface TraceabilityMatrix {
  project_id: string;
  total_requirements: number;
  fully_supported_count: number;
  partially_supported_count: number;
  no_evidence_count: number;
  conflicting_evidence_count: number;
  awaiting_review_count: number;
  rows: {
    requirement_id: string;
    requirement_code: string;
    title: string;
    current_status: string;
    approval_status: string;
    priority: string;
    traceability_state: string;
    evidence_count: number;
    approved_evidence_count: number;
    documents_count: number;
    jira_issues_count: number;
    github_links_count: number;
    slack_links_count: number;
    change_requests_count: number;
    approvals_count: number;
    evidence_items: RequirementEvidenceItem[];
  }[];
}

export interface ScopeDriftFinding {
  id: string;
  project_id: string;
  title: string;
  description: string | null;
  change_type: string;
  severity: string;
  status: string;
  review_status: string;
  detected_source: string | null;
  confidence_score: number | null;
  recommended_action: string | null;
  detected_at: string;
}

export interface RiskDetectionItem {
  id: string;
  project_id: string;
  risk_type: string;
  category: string;
  severity: string;
  risk_score: number | null;
  title: string;
  description: string | null;
  recommended_mitigation: string | null;
  is_blocker: boolean;
  status: string;
  detected_at: string;
}

export interface ProjectRiskDashboard {
  project_id: string;
  overall_risk_score: number | null;
  risk_level: string | null;
  open_risks_count: number;
  blockers_count: number;
  risks: RiskDetectionItem[];
  history: {
    id: string;
    overall_risk_score: number;
    risk_level: string;
    factor_breakdown: Record<string, number> | null;
    recorded_at: string;
  }[];
}

export interface ChangeRequestItem {
  id: string;
  project_id: string;
  title: string;
  description: string | null;
  requester_name: string | null;
  source_type: string;
  affected_requirement_ids: string[] | null;
  scope_impact: string | null;
  schedule_impact: string | null;
  cost_impact: string | null;
  ai_impact_analysis: Record<string, unknown> | null;
  status: string;
  decision_notes: string | null;
  decided_at: string | null;
  created_at: string;
}

export interface ApprovalItem {
  id: string;
  project_id: string;
  approval_type: string;
  title: string | null;
  status: string;
  decision_notes: string | null;
  decided_at: string | null;
  created_at: string;
}

export interface AutomationConfigItem {
  id: string;
  project_id: string | null;
  name: string;
  description: string | null;
  trigger_event_type: string;
  n8n_base_url: string | null;
  webhook_url: string;
  auth_header_name: string;
  has_shared_secret: boolean;
  enabled: boolean;
  timeout_seconds: number;
  max_retries: number;
  last_tested_at: string | null;
  last_test_status: string | null;
  last_executed_at: string | null;
  last_delivery_status: string | null;
  last_error: string | null;
  created_at: string;
}

export interface AutomationEventItem {
  id: string;
  project_id: string | null;
  event_type: string;
  status: string;
  retry_count: number;
  last_error: string | null;
  payload: Record<string, unknown>;
  created_at: string;
}

export interface OutboundDeliveryItem {
  id: string;
  automation_config_id: string | null;
  automation_event_id: string | null;
  idempotency_key: string;
  request_url: string;
  status: string;
  http_status_code: number | null;
  attempt_number: number;
  error_message: string | null;
  delivered_at: string | null;
  created_at: string;
}

export interface NotificationItem {
  id: string;
  project_id: string | null;
  event_type: string;
  title: string;
  message: string;
  severity: string;
  is_read: boolean;
  email_status: string;
  created_at: string;
}

export interface NotificationPreferenceItem {
  organization_id: string;
  user_id: string;
  in_app_enabled: boolean;
  email_enabled: boolean;
  muted_event_types: string[] | null;
}

export interface GeneratedReportItem {
  id: string;
  project_id: string | null;
  report_type: string;
  title: string;
  summary_json: Record<string, unknown>;
  source_references: Record<string, unknown>[] | null;
  generated_at: string;
}
