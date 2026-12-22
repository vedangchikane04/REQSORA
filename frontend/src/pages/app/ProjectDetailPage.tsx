import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowLeft,
  Calendar,
  Check,
  ClipboardList,
  Eye,
  FileBarChart2,
  Link2,
  Pencil,
  Plus,
  Search,
  SlidersHorizontal,
  Trash2,
  Users,
  X,
} from "lucide-react";
import { toast } from "sonner";
import { ActivityList } from "@/components/common/ActivityList";
import { EmptyState } from "@/components/common/EmptyState";
import { StatusBadge } from "@/components/common/StatusBadge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Modal } from "@/components/ui/modal";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/context/AuthContext";
import { ProjectDevelopmentActivitySection } from "@/features/github/ProjectDevelopmentActivitySection";
import { ProjectConnectorsTab } from "@/features/integrations/ProjectConnectorsTab";
import { ProjectFormModal } from "@/features/projects/ProjectFormModal";
import { RequirementFormModal } from "@/features/requirements/RequirementFormModal";
import { getApiErrorMessage } from "@/lib/api-client";
import { cn, formatDate, formatEnumLabel } from "@/lib/utils";
import { dashboardService } from "@/services/dashboardService";
import { documentService } from "@/services/documentService";
import { governanceService } from "@/services/governanceService";
import { intelligenceService } from "@/services/intelligenceService";
import { organizationService } from "@/services/organizationService";
import { projectService, type ProjectPayload } from "@/services/projectService";
import { requirementService, type RequirementPayload } from "@/services/requirementService";
import type { ProjectPriority, ProjectRequirement, RequirementStatus } from "@/types/api";

type TabId =
  | "overview"
  | "requirements"
  | "scope-changes"
  | "development-activity"
  | "risks"
  | "traceability"
  | "integrations"
  | "reports";

const PROJECT_TABS: { id: TabId; label: string }[] = [
  { id: "overview", label: "Overview" },
  { id: "requirements", label: "Requirements" },
  { id: "traceability", label: "Evidence & Traceability" },
  { id: "development-activity", label: "Development Activity" },
  { id: "scope-changes", label: "Scope & Change Requests" },
  { id: "risks", label: "Risks" },
  { id: "integrations", label: "Integrations" },
  { id: "reports", label: "Documents & Reports" },
];

export function ProjectDetailPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const { activeOrganization } = useAuth();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [activeTab, setActiveTab] = useState<TabId>("overview");
  const [editProjectOpen, setEditProjectOpen] = useState(false);

  const [reqSearch, setReqSearch] = useState("");
  const [reqStatus, setReqStatus] = useState<RequirementStatus | "">("");
  const [reqPriority, setReqPriority] = useState<ProjectPriority | "">("");
  const [reqFormOpen, setReqFormOpen] = useState(false);
  const [editingReq, setEditingReq] = useState<ProjectRequirement | null>(null);
  const [viewingReq, setViewingReq] = useState<ProjectRequirement | null>(null);
  const [deletingReq, setDeletingReq] = useState<ProjectRequirement | null>(null);

  const role = activeOrganization?.role ?? "VIEWER";
  const canEditProject = ["OWNER", "ADMIN", "PROJECT_MANAGER"].includes(role);
  const canManageReq = ["OWNER", "ADMIN", "PROJECT_MANAGER", "MEMBER"].includes(role);
  const canApproveReq = ["OWNER", "ADMIN", "PROJECT_MANAGER"].includes(role);
  const canDeleteReq = ["OWNER", "ADMIN", "PROJECT_MANAGER"].includes(role);

  const projectQuery = useQuery({
    queryKey: ["project", projectId],
    queryFn: () => projectService.get(projectId!),
    enabled: Boolean(projectId),
  });

  const projectDashboardQuery = useQuery({
    queryKey: ["project-dashboard", projectId],
    queryFn: () => dashboardService.getProjectDashboard(projectId!),
    enabled: Boolean(projectId && activeTab === "overview"),
  });

  const requirementsQuery = useQuery({
    queryKey: ["requirements", projectId, reqSearch, reqStatus, reqPriority],
    queryFn: () =>
      requirementService.listByProject(projectId!, {
        search: reqSearch,
        status: reqStatus,
        priority: reqPriority,
        page_size: 50,
      }),
    enabled: Boolean(projectId),
  });

  const membersQuery = useQuery({
    queryKey: ["org-members", activeOrganization?.organization_id],
    queryFn: () => organizationService.listMembers(activeOrganization!.organization_id),
    enabled: Boolean(activeOrganization),
  });

  const traceabilityQuery = useQuery({
    queryKey: ["project-traceability", projectId],
    queryFn: () => intelligenceService.getTraceability(projectId!),
    enabled: Boolean(projectId && activeTab === "traceability"),
  });

  const scopeDriftQuery = useQuery({
    queryKey: ["project-scope-drift", projectId],
    queryFn: () => intelligenceService.listProjectScopeDrift(projectId!),
    enabled: Boolean(projectId && activeTab === "scope-changes"),
  });

  const crQuery = useQuery({
    queryKey: ["project-crs", projectId],
    queryFn: () => governanceService.listChangeRequests(projectId!),
    enabled: Boolean(projectId && activeTab === "scope-changes"),
  });

  const risksQuery = useQuery({
    queryKey: ["project-risks-tab", projectId],
    queryFn: () => intelligenceService.getProjectRisks(projectId!),
    enabled: Boolean(projectId && activeTab === "risks"),
  });

  const docsQuery = useQuery({
    queryKey: ["project-docs-tab", projectId],
    queryFn: () => documentService.listByProject(projectId!),
    enabled: Boolean(projectId && activeTab === "reports"),
  });

  const reportsQuery = useQuery({
    queryKey: ["project-reports-tab", projectId],
    queryFn: () => governanceService.listReports(projectId!),
    enabled: Boolean(projectId && activeTab === "reports"),
  });

  const updateProjectMutation = useMutation({
    mutationFn: (payload: ProjectPayload) => projectService.update(projectId!, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["project", projectId] });
      queryClient.invalidateQueries({ queryKey: ["projects"] });
      queryClient.invalidateQueries({ queryKey: ["project-dashboard", projectId] });
      toast.success("Project updated.");
      setEditProjectOpen(false);
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Failed to update project.")),
  });

  const createReqMutation = useMutation({
    mutationFn: (payload: RequirementPayload) => requirementService.create(projectId!, payload),
    onSuccess: (created) => {
      queryClient.invalidateQueries({ queryKey: ["requirements", projectId] });
      queryClient.invalidateQueries({ queryKey: ["project", projectId] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      toast.success(`Requirement ${created.requirement_code} added.`);
      setReqFormOpen(false);
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Failed to add requirement.")),
  });

  const updateReqMutation = useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: RequirementPayload }) =>
      requirementService.update(id, payload),
    onSuccess: (updated) => {
      queryClient.invalidateQueries({ queryKey: ["requirements", projectId] });
      queryClient.invalidateQueries({ queryKey: ["project", projectId] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      toast.success(`Requirement ${updated.requirement_code} updated.`);
      setEditingReq(null);
      setReqFormOpen(false);
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Failed to update requirement.")),
  });

  const approveReqMutation = useMutation({
    mutationFn: ({ id, approve }: { id: string; approve: boolean }) =>
      approve ? requirementService.approve(id) : requirementService.reject(id),
    onSuccess: (updated) => {
      queryClient.invalidateQueries({ queryKey: ["requirements", projectId] });
      queryClient.invalidateQueries({ queryKey: ["project-dashboard", projectId] });
      toast.success(`Requirement ${updated.requirement_code} ${updated.approval_status?.toLowerCase()}.`);
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Failed to update approval status.")),
  });

  const deleteReqMutation = useMutation({
    mutationFn: (id: string) => requirementService.remove(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["requirements", projectId] });
      queryClient.invalidateQueries({ queryKey: ["project", projectId] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      toast.success("Requirement deleted.");
      setDeletingReq(null);
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Failed to delete requirement.")),
  });

  if (projectQuery.isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-8 w-64" />
        <Skeleton className="h-12 w-full" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }

  if (projectQuery.isError || !projectQuery.data) {
    return (
      <EmptyState
        icon={AlertTriangle}
        title="Project not found or inaccessible"
        description="You may not have access to this project within your active organization."
        action={
          <Button variant="outline" onClick={() => navigate("/app/projects")}>
            Back to Projects
          </Button>
        }
      />
    );
  }

  const project = projectQuery.data;
  const projDash = projectDashboardQuery.data;

  const handleSaveRequirement = async (payload: RequirementPayload) => {
    if (editingReq) {
      await updateReqMutation.mutateAsync({ id: editingReq.id, payload });
    } else {
      await createReqMutation.mutateAsync(payload);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <Link
          to="/app/projects"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-muted-foreground hover:text-foreground"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to Projects
        </Link>
        <div className="mt-2 flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <div className="flex flex-wrap items-center gap-2.5">
              <h1 className="text-2xl font-semibold tracking-tight">{project.name}</h1>
              <StatusBadge value={project.status} />
              <StatusBadge value={project.priority} />
            </div>
            <p className="mt-1 text-sm text-muted-foreground">
              {project.description || "No project description provided."}
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            {canManageReq && (
              <Button
                size="sm"
                onClick={() => {
                  setActiveTab("requirements");
                  setEditingReq(null);
                  setReqFormOpen(true);
                }}
                className="gap-1.5"
              >
                <Plus className="h-4 w-4" />
                Add Requirement
              </Button>
            )}
            {canEditProject && (
              <Button
                size="sm"
                variant="outline"
                onClick={() => setEditProjectOpen(true)}
                className="gap-1.5"
              >
                <Pencil className="h-4 w-4" />
                Edit Project
              </Button>
            )}
          </div>
        </div>
      </div>

      {/* Navigation Tabs */}
      <div className="overflow-x-auto border-b border-border">
        <nav className="-mb-px flex gap-5" aria-label="Project workspace tabs">
          {PROJECT_TABS.map((tab) => (
            <button
              key={tab.id}
              type="button"
              onClick={() => setActiveTab(tab.id)}
              className={cn(
                "whitespace-nowrap border-b-2 pb-3 text-sm font-medium transition-colors",
                activeTab === tab.id
                  ? "border-primary text-primary"
                  : "border-transparent text-muted-foreground hover:text-foreground"
              )}
            >
              {tab.label}
              {tab.id === "requirements" && (
                <span className="ml-1.5 rounded-full bg-secondary px-1.5 py-0.5 text-[11px] text-secondary-foreground">
                  {project.requirement_count}
                </span>
              )}
            </button>
          ))}
        </nav>
      </div>

      {/* Overview Tab (Real Project Dashboard) */}
      {activeTab === "overview" && (
        <div className="space-y-6">
          {projDash && (
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <Card>
                <CardHeader className="pb-1.5">
                  <CardDescription className="text-xs uppercase">Project Health</CardDescription>
                </CardHeader>
                <CardContent className="flex items-center justify-between">
                  <span className="text-2xl font-semibold tabular-nums">
                    {projDash.health_score !== null ? `${projDash.health_score}%` : "—"}
                  </span>
                  <StatusBadge value={projDash.health_status} />
                </CardContent>
              </Card>
              <Card>
                <CardHeader className="pb-1.5">
                  <CardDescription className="text-xs uppercase">
                    Evidence Completeness
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  <div className="text-2xl font-semibold tabular-nums">
                    {projDash.evidence_completeness_pct}%
                  </div>
                  <p className="text-xs text-muted-foreground">
                    {projDash.pull_requests_count} PRs · {projDash.jira_issues_count} Jira ·{" "}
                    {projDash.documents_count} Docs
                  </p>
                </CardContent>
              </Card>
              <Card>
                <CardHeader className="pb-1.5">
                  <CardDescription className="text-xs uppercase">
                    Scope Drift &amp; Risks
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  <div className="text-2xl font-semibold tabular-nums">
                    {projDash.scope_drift_count} / {projDash.open_risks_count}
                  </div>
                  <p className="text-xs text-muted-foreground">
                    {projDash.blockers_count} active blocker(s)
                  </p>
                </CardContent>
              </Card>
              <Card>
                <CardHeader className="pb-1.5">
                  <CardDescription className="text-xs uppercase">Pending Approvals</CardDescription>
                </CardHeader>
                <CardContent>
                  <div className="text-2xl font-semibold tabular-nums">
                    {projDash.pending_approvals_count}
                  </div>
                  <p className="text-xs text-muted-foreground">
                    {projDash.slack_messages_count} Slack context msgs
                  </p>
                </CardContent>
              </Card>
            </div>
          )}

          <div className="grid gap-6 lg:grid-cols-12">
            <div className="space-y-6 lg:col-span-8">
              <Card>
                <CardHeader>
                  <CardTitle className="text-base">Delivery Summary &amp; Timeline</CardTitle>
                  <CardDescription>
                    Verified requirement completion and scheduled delivery dates.
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-5">
                  <div>
                    <div className="mb-1.5 flex items-center justify-between text-sm">
                      <span className="font-medium">Requirement Verification Progress</span>
                      <span className="text-muted-foreground">
                        {project.verified_requirement_count} of {project.requirement_count} verified (
                        {project.progress_percentage}%)
                      </span>
                    </div>
                    <div className="h-2.5 w-full overflow-hidden rounded-full bg-secondary">
                      <div
                        className="h-full bg-primary transition-all"
                        style={{ width: `${project.progress_percentage}%` }}
                      />
                    </div>
                  </div>

                  <div className="grid gap-4 sm:grid-cols-3">
                    <div className="rounded-md border border-border p-3.5">
                      <p className="text-xs font-medium uppercase text-muted-foreground">Status</p>
                      <div className="mt-1.5">
                        <StatusBadge value={project.status} />
                      </div>
                    </div>
                    <div className="rounded-md border border-border p-3.5">
                      <p className="text-xs font-medium uppercase text-muted-foreground">
                        Start Date
                      </p>
                      <p className="mt-1.5 flex items-center gap-1.5 text-sm font-medium">
                        <Calendar className="h-3.5 w-3.5 text-muted-foreground" />
                        {formatDate(project.start_date)}
                      </p>
                    </div>
                    <div className="rounded-md border border-border p-3.5">
                      <p className="text-xs font-medium uppercase text-muted-foreground">
                        Target Date
                      </p>
                      <p className="mt-1.5 flex items-center gap-1.5 text-sm font-medium">
                        <Calendar className="h-3.5 w-3.5 text-muted-foreground" />
                        {formatDate(project.target_date)}
                      </p>
                    </div>
                  </div>
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle className="text-base">Project Activity</CardTitle>
                  <CardDescription>Audit log events scoped to this project.</CardDescription>
                </CardHeader>
                <CardContent>
                  <ActivityList
                    activities={projDash?.recent_activities ?? []}
                    emptyMessage="No project activity logged yet."
                  />
                </CardContent>
              </Card>
            </div>

            <div className="space-y-6 lg:col-span-4">
              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2 text-base">
                    <Users className="h-4 w-4 text-muted-foreground" />
                    Organization Team
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <ul className="space-y-2.5">
                    {(membersQuery.data ?? []).map((member) => (
                      <li
                        key={member.id}
                        className="flex items-center justify-between gap-2 text-sm"
                      >
                        <div className="min-w-0">
                          <p className="truncate font-medium">{member.full_name}</p>
                          <p className="truncate text-xs text-muted-foreground">{member.email}</p>
                        </div>
                        <Badge variant="outline" className="shrink-0 text-[10px]">
                          {formatEnumLabel(member.role)}
                        </Badge>
                      </li>
                    ))}
                  </ul>
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle className="text-base">Quick Actions</CardTitle>
                </CardHeader>
                <CardContent className="space-y-2">
                  <Button
                    variant="outline"
                    className="w-full justify-start gap-2"
                    onClick={() => setActiveTab("traceability")}
                  >
                    <Link2 className="h-4 w-4" />
                    Inspect Evidence Traceability
                  </Button>
                  <Button
                    variant="outline"
                    className="w-full justify-start gap-2"
                    onClick={() => setActiveTab("integrations")}
                  >
                    <SlidersHorizontal className="h-4 w-4" />
                    Configure Connectors
                  </Button>
                  <Link to="/app/documents" className="block">
                    <Button variant="outline" className="w-full justify-start gap-2">
                      <FileBarChart2 className="h-4 w-4" />
                      Upload SOW / PRD Documents
                    </Button>
                  </Link>
                </CardContent>
              </Card>
            </div>
          </div>
        </div>
      )}

      {/* Requirements Tab */}
      {activeTab === "requirements" && (
        <div className="space-y-4">
          <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
            <div className="grid flex-1 gap-3 sm:grid-cols-3">
              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
                <Input
                  placeholder="Search code or title..."
                  className="pl-9"
                  value={reqSearch}
                  onChange={(e) => setReqSearch(e.target.value)}
                />
              </div>
              <Select
                aria-label="Filter requirements by status"
                value={reqStatus}
                onChange={(e) => setReqStatus(e.target.value as RequirementStatus | "")}
              >
                <option value="">All Verification Statuses</option>
                <option value="NOT_STARTED">Not Started</option>
                <option value="IN_PROGRESS">In Progress</option>
                <option value="EVIDENCE_FOUND">Evidence Found</option>
                <option value="NEEDS_VERIFICATION">Needs Verification</option>
                <option value="VERIFIED">Verified</option>
                <option value="BLOCKED">Blocked</option>
                <option value="INCOMPLETE">Incomplete</option>
                <option value="UNCERTAIN">Uncertain</option>
              </Select>
              <Select
                aria-label="Filter requirements by priority"
                value={reqPriority}
                onChange={(e) => setReqPriority(e.target.value as ProjectPriority | "")}
              >
                <option value="">All Priorities</option>
                <option value="LOW">Low</option>
                <option value="MEDIUM">Medium</option>
                <option value="HIGH">High</option>
                <option value="CRITICAL">Critical</option>
              </Select>
            </div>
            {canManageReq && (
              <Button
                onClick={() => {
                  setEditingReq(null);
                  setReqFormOpen(true);
                }}
                className="gap-1.5"
              >
                <Plus className="h-4 w-4" />
                Add Requirement
              </Button>
            )}
          </div>

          {requirementsQuery.isLoading ? (
            <Skeleton className="h-48 w-full" />
          ) : !requirementsQuery.data || requirementsQuery.data.items.length === 0 ? (
            <EmptyState
              icon={ClipboardList}
              title="No requirements recorded yet"
              description="Add structured requirements manually or extract candidates from uploaded SOW/PRD documents."
              action={
                canManageReq ? (
                  <Button
                    onClick={() => {
                      setEditingReq(null);
                      setReqFormOpen(true);
                    }}
                  >
                    Add First Requirement
                  </Button>
                ) : undefined
              }
            />
          ) : (
            <Card>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead>
                    <tr className="border-b border-border bg-muted/40 text-xs uppercase text-muted-foreground">
                      <th className="px-4 py-3 font-medium">Code</th>
                      <th className="px-4 py-3 font-medium">Requirement</th>
                      <th className="px-4 py-3 font-medium">Priority</th>
                      <th className="px-4 py-3 font-medium">Status</th>
                      <th className="px-4 py-3 font-medium">Approval</th>
                      <th className="px-4 py-3 text-right font-medium">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {requirementsQuery.data.items.map((req) => (
                      <tr key={req.id} className="hover:bg-muted/30">
                        <td className="px-4 py-3 font-mono text-xs font-semibold text-primary">
                          {req.requirement_code}
                        </td>
                        <td className="px-4 py-3">
                          <p className="font-medium text-foreground">{req.title}</p>
                          {req.acceptance_criteria && (
                            <p className="mt-0.5 line-clamp-1 max-w-md text-xs text-muted-foreground">
                              AC: {req.acceptance_criteria}
                            </p>
                          )}
                        </td>
                        <td className="px-4 py-3">
                          <StatusBadge value={req.priority} />
                        </td>
                        <td className="px-4 py-3">
                          <StatusBadge value={req.current_status} />
                        </td>
                        <td className="px-4 py-3">
                          <StatusBadge value={req.approval_status || "DRAFT"} />
                        </td>
                        <td className="px-4 py-3 text-right">
                          <div className="inline-flex items-center gap-1">
                            {canApproveReq && req.approval_status !== "APPROVED" && (
                              <Button
                                variant="ghost"
                                size="icon"
                                title="Approve requirement"
                                onClick={() =>
                                  approveReqMutation.mutate({ id: req.id, approve: true })
                                }
                              >
                                <Check className="h-4 w-4 text-emerald-600" />
                              </Button>
                            )}
                            {canApproveReq && req.approval_status !== "REJECTED" && (
                              <Button
                                variant="ghost"
                                size="icon"
                                title="Reject requirement"
                                onClick={() =>
                                  approveReqMutation.mutate({ id: req.id, approve: false })
                                }
                              >
                                <X className="h-4 w-4 text-amber-600" />
                              </Button>
                            )}
                            <Button
                              variant="ghost"
                              size="icon"
                              title="View requirement details"
                              onClick={() => setViewingReq(req)}
                            >
                              <Eye className="h-4 w-4" />
                            </Button>
                            {canManageReq && (
                              <Button
                                variant="ghost"
                                size="icon"
                                title="Edit requirement"
                                onClick={() => {
                                  setEditingReq(req);
                                  setReqFormOpen(true);
                                }}
                              >
                                <Pencil className="h-4 w-4" />
                              </Button>
                            )}
                            {canDeleteReq && (
                              <Button
                                variant="ghost"
                                size="icon"
                                title="Delete requirement"
                                className="text-destructive hover:text-destructive"
                                onClick={() => setDeletingReq(req)}
                              >
                                <Trash2 className="h-4 w-4" />
                              </Button>
                            )}
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          )}
        </div>
      )}

      {/* Traceability Tab */}
      {activeTab === "traceability" && (
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle className="text-base">Requirement Traceability Summary</CardTitle>
              <CardDescription>
                {traceabilityQuery.data
                  ? `${traceabilityQuery.data.fully_supported_count} fully supported · ${traceabilityQuery.data.partially_supported_count} partial · ${traceabilityQuery.data.no_evidence_count} no evidence`
                  : "Inspect requirement-to-code and document traceability."}
              </CardDescription>
            </div>
            <Link to="/app/evidence">
              <Button size="sm">Open Full Traceability Matrix</Button>
            </Link>
          </CardHeader>
          <CardContent>
            <div className="divide-y divide-border">
              {(traceabilityQuery.data?.rows ?? []).map((row) => (
                <div key={row.requirement_id} className="flex items-center justify-between py-2.5">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs font-semibold text-primary">
                      {row.requirement_code}
                    </span>
                    <span className="text-sm font-medium">{row.title}</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-xs text-muted-foreground">
                      {row.evidence_count} evidence link(s)
                    </span>
                    <StatusBadge value={row.traceability_state} />
                  </div>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      {/* Development Activity Tab */}
      {activeTab === "development-activity" && (
        <ProjectDevelopmentActivitySection
          projectId={project.id}
          onOpenIntegrations={() => setActiveTab("integrations")}
        />
      )}

      {/* Scope & Change Requests Tab */}
      {activeTab === "scope-changes" && (
        <div className="grid gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between">
              <CardTitle className="text-base">
                Scope Drift Findings ({scopeDriftQuery.data?.length ?? 0})
              </CardTitle>
              <Link to="/app/scope-changes">
                <Button size="sm" variant="outline">
                  Manage Scope Intelligence
                </Button>
              </Link>
            </CardHeader>
            <CardContent>
              <div className="divide-y divide-border">
                {(scopeDriftQuery.data ?? []).slice(0, 8).map((f) => (
                  <div key={f.id} className="py-2.5">
                    <div className="flex items-center gap-2">
                      <StatusBadge value={f.severity} />
                      <StatusBadge value={f.review_status} />
                    </div>
                    <p className="mt-1 text-sm font-medium">{f.title}</p>
                  </div>
                ))}
                {(scopeDriftQuery.data ?? []).length === 0 && (
                  <p className="py-6 text-center text-sm text-muted-foreground">
                    No scope drift findings yet.
                  </p>
                )}
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between">
              <CardTitle className="text-base">
                Change Requests ({crQuery.data?.length ?? 0})
              </CardTitle>
              <Link to="/app/change-requests">
                <Button size="sm" variant="outline">
                  Manage Change Requests
                </Button>
              </Link>
            </CardHeader>
            <CardContent>
              <div className="divide-y divide-border">
                {(crQuery.data ?? []).slice(0, 8).map((cr) => (
                  <div key={cr.id} className="py-2.5">
                    <div className="flex items-center gap-2">
                      <StatusBadge value={cr.status} />
                      <span className="text-xs text-muted-foreground">{cr.requester_name}</span>
                    </div>
                    <p className="mt-1 text-sm font-medium">{cr.title}</p>
                  </div>
                ))}
                {(crQuery.data ?? []).length === 0 && (
                  <p className="py-6 text-center text-sm text-muted-foreground">
                    No change requests submitted yet.
                  </p>
                )}
              </div>
            </CardContent>
          </Card>
        </div>
      )}

      {/* Risks Tab */}
      {activeTab === "risks" && (
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle className="text-base">
                Project Risks ({risksQuery.data?.open_risks_count ?? 0} open)
              </CardTitle>
              <CardDescription>
                Score: {risksQuery.data?.overall_risk_score ?? "Unassessed"}{" "}
                {risksQuery.data?.risk_level ? `(${risksQuery.data.risk_level})` : ""}
              </CardDescription>
            </div>
            <Link to="/app/risks">
              <Button size="sm">Open Risk Intelligence</Button>
            </Link>
          </CardHeader>
          <CardContent>
            <div className="divide-y divide-border">
              {(risksQuery.data?.risks ?? []).map((r) => (
                <div key={r.id} className="py-3">
                  <div className="flex items-center gap-2">
                    <StatusBadge value={r.severity} />
                    <StatusBadge value={r.status} />
                  </div>
                  <p className="mt-1 text-sm font-medium">{r.title}</p>
                  {r.recommended_mitigation && (
                    <p className="text-xs text-muted-foreground">{r.recommended_mitigation}</p>
                  )}
                </div>
              ))}
              {(risksQuery.data?.risks ?? []).length === 0 && (
                <p className="py-6 text-center text-sm text-muted-foreground">
                  No risks recorded for this project yet.
                </p>
              )}
            </div>
          </CardContent>
        </Card>
      )}

      {/* Integrations Tab */}
      {activeTab === "integrations" && <ProjectConnectorsTab projectId={project.id} />}

      {/* Documents & Reports Tab */}
      {activeTab === "reports" && (
        <div className="grid gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between">
              <CardTitle className="text-base">
                Project Documents ({docsQuery.data?.length ?? 0})
              </CardTitle>
              <Link to="/app/documents">
                <Button size="sm" variant="outline">
                  Open Document Library
                </Button>
              </Link>
            </CardHeader>
            <CardContent>
              <div className="divide-y divide-border">
                {(docsQuery.data ?? []).map((d) => (
                  <div key={d.id} className="flex items-center justify-between py-2.5">
                    <div>
                      <p className="text-sm font-medium">{d.title}</p>
                      <p className="text-xs text-muted-foreground">
                        {formatEnumLabel(d.document_type)} · v{d.current_version_number}
                      </p>
                    </div>
                    <StatusBadge value={d.processing_status} />
                  </div>
                ))}
                {(docsQuery.data ?? []).length === 0 && (
                  <p className="py-6 text-center text-sm text-muted-foreground">
                    No documents uploaded or synced for this project.
                  </p>
                )}
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between">
              <CardTitle className="text-base">
                Generated Reports ({reportsQuery.data?.length ?? 0})
              </CardTitle>
              <Link to="/app/reports">
                <Button size="sm" variant="outline">
                  Generate Report
                </Button>
              </Link>
            </CardHeader>
            <CardContent>
              <div className="divide-y divide-border">
                {(reportsQuery.data ?? []).map((r) => (
                  <div key={r.id} className="flex items-center justify-between py-2.5">
                    <div>
                      <p className="text-sm font-medium">{r.title}</p>
                      <p className="text-xs text-muted-foreground">
                        {formatEnumLabel(r.report_type)}
                      </p>
                    </div>
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() =>
                        void governanceService.downloadReportPdf(
                          r.id,
                          `report_${r.report_type.toLowerCase()}.pdf`
                        )
                      }
                    >
                      PDF
                    </Button>
                  </div>
                ))}
                {(reportsQuery.data ?? []).length === 0 && (
                  <p className="py-6 text-center text-sm text-muted-foreground">
                    No reports generated for this project yet.
                  </p>
                )}
              </div>
            </CardContent>
          </Card>
        </div>
      )}

      {/* Modals */}
      <ProjectFormModal
        open={editProjectOpen}
        onClose={() => setEditProjectOpen(false)}
        initialProject={project}
        onSubmit={async (payload) => {
          await updateProjectMutation.mutateAsync(payload);
        }}
        isSubmitting={updateProjectMutation.isPending}
      />

      <RequirementFormModal
        open={reqFormOpen}
        onClose={() => {
          setReqFormOpen(false);
          setEditingReq(null);
        }}
        initialRequirement={editingReq}
        onSubmit={handleSaveRequirement}
        isSubmitting={createReqMutation.isPending || updateReqMutation.isPending}
      />

      <Modal
        open={Boolean(viewingReq)}
        onClose={() => setViewingReq(null)}
        title={
          viewingReq
            ? `${viewingReq.requirement_code} — ${viewingReq.title}`
            : "Requirement Details"
        }
        maxWidthClass="max-w-xl"
      >
        {viewingReq && (
          <div className="space-y-4 text-sm">
            <div className="flex flex-wrap gap-2">
              <StatusBadge value={viewingReq.current_status} />
              <StatusBadge value={viewingReq.approval_status || "DRAFT"} />
              <StatusBadge value={viewingReq.priority} />
              {viewingReq.category && <Badge variant="outline">{viewingReq.category}</Badge>}
            </div>
            <div>
              <p className="text-xs font-semibold uppercase text-muted-foreground">Description</p>
              <p className="mt-1 whitespace-pre-wrap text-foreground">
                {viewingReq.description || "No description provided."}
              </p>
            </div>
            <div>
              <p className="text-xs font-semibold uppercase text-muted-foreground">
                Acceptance Criteria
              </p>
              <div className="mt-1 rounded-md border border-border bg-muted/40 p-3 whitespace-pre-wrap text-foreground">
                {viewingReq.acceptance_criteria || "No acceptance criteria defined."}
              </div>
            </div>
            <div className="flex justify-end">
              <Button variant="outline" onClick={() => setViewingReq(null)}>
                Close
              </Button>
            </div>
          </div>
        )}
      </Modal>

      <Modal
        open={Boolean(deletingReq)}
        onClose={() => setDeletingReq(null)}
        title="Delete Requirement"
        description="Remove this requirement permanently from the project."
      >
        <div className="space-y-4">
          <p className="text-sm">
            Delete requirement{" "}
            <span className="font-mono font-semibold">{deletingReq?.requirement_code}</span> (
            {deletingReq?.title})?
          </p>
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setDeletingReq(null)}>
              Cancel
            </Button>
            <Button
              variant="destructive"
              disabled={deleteReqMutation.isPending}
              onClick={() => deletingReq && deleteReqMutation.mutate(deletingReq.id)}
            >
              {deleteReqMutation.isPending ? "Deleting..." : "Delete Requirement"}
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
