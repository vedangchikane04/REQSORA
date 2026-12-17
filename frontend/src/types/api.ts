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
    total_requirements: number;
    open_delivery_risks: number | null;
    risk_intelligence_enabled: boolean;
    requirements_awaiting_verification: number;
    pending_approvals: number;
  };
  project_status_breakdown: { status: string; count: number }[];
  requirement_status_breakdown: { status: string; count: number }[];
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
