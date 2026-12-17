import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  AlertTriangle,
  ArrowLeft,
  Calendar,
  CheckSquare,
  ClipboardList,
  Eye,
  FileBarChart2,
  GitBranch,
  Pencil,
  Plus,
  Search,
  SlidersHorizontal,
  Trash2,
  Users,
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
import { ProjectFormModal } from "@/features/projects/ProjectFormModal";
import { RequirementFormModal } from "@/features/requirements/RequirementFormModal";
import { getApiErrorMessage } from "@/lib/api-client";
import { cn, formatDate, formatEnumLabel } from "@/lib/utils";
import { activityService } from "@/services/dashboardService";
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
  | "corrective-actions"
  | "integrations"
  | "reports";

const PROJECT_TABS: { id: TabId; label: string }[] = [
  { id: "overview", label: "Overview" },
  { id: "requirements", label: "Requirements" },
  { id: "scope-changes", label: "Scope Changes" },
  { id: "development-activity", label: "Development Activity" },
  { id: "risks", label: "Risks" },
  { id: "corrective-actions", label: "Corrective Actions" },
  { id: "integrations", label: "Integrations" },
  { id: "reports", label: "Reports" },
];

export function ProjectDetailPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const { activeOrganization } = useAuth();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [activeTab, setActiveTab] = useState<TabId>("overview");
  const [editProjectOpen, setEditProjectOpen] = useState(false);

  // Requirements filters & modals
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
  const canDeleteReq = ["OWNER", "ADMIN", "PROJECT_MANAGER"].includes(role);

  const projectQuery = useQuery({
    queryKey: ["project", projectId],
    queryFn: () => projectService.get(projectId!),
    enabled: Boolean(projectId),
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

  const activitiesQuery = useQuery({
    queryKey: ["project-activities", projectId],
    queryFn: () => activityService.listByProject(projectId!, 1, 20),
    enabled: Boolean(projectId),
  });

  const membersQuery = useQuery({
    queryKey: ["org-members", activeOrganization?.organization_id],
    queryFn: () => organizationService.listMembers(activeOrganization!.organization_id),
    enabled: Boolean(activeOrganization),
  });

  const updateProjectMutation = useMutation({
    mutationFn: (payload: ProjectPayload) => projectService.update(projectId!, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["project", projectId] });
      queryClient.invalidateQueries({ queryKey: ["projects"] });
      queryClient.invalidateQueries({ queryKey: ["project-activities", projectId] });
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
      queryClient.invalidateQueries({ queryKey: ["project-activities", projectId] });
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
      queryClient.invalidateQueries({ queryKey: ["project-activities", projectId] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      toast.success(`Requirement ${updated.requirement_code} updated.`);
      setEditingReq(null);
      setReqFormOpen(false);
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Failed to update requirement.")),
  });

  const deleteReqMutation = useMutation({
    mutationFn: (id: string) => requirementService.remove(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["requirements", projectId] });
      queryClient.invalidateQueries({ queryKey: ["project", projectId] });
      queryClient.invalidateQueries({ queryKey: ["project-activities", projectId] });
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

  const handleSaveRequirement = async (payload: RequirementPayload) => {
    if (editingReq) {
      await updateReqMutation.mutateAsync({ id: editingReq.id, payload });
    } else {
      await createReqMutation.mutateAsync(payload);
    }
  };

  return (
    <div className="space-y-6">
      {/* Breadcrumb & Header */}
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
              <h1 className="text-2xl font-bold tracking-tight">{project.name}</h1>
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

      {/* 8-Tab Navigation */}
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

      {/* Tab 1: Overview */}
      {activeTab === "overview" && (
        <div className="grid gap-6 lg:grid-cols-12">
          <div className="space-y-6 lg:col-span-8">
            <Card>
              <CardHeader>
                <CardTitle>Delivery Summary &amp; Timeline</CardTitle>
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
                <CardTitle>Project Activity</CardTitle>
                <CardDescription>Audit log events scoped to this project.</CardDescription>
              </CardHeader>
              <CardContent>
                <ActivityList
                  activities={activitiesQuery.data?.items ?? []}
                  emptyMessage="No project activity logged yet."
                />
              </CardContent>
            </Card>
          </div>

          <div className="space-y-6 lg:col-span-4">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Users className="h-4 w-4 text-muted-foreground" />
                  Organization Team
                </CardTitle>
                <CardDescription>Authorized members in {activeOrganization?.organization_name}.</CardDescription>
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
                <CardTitle>Quick Actions</CardTitle>
                <CardDescription>Available Phase 1 actions for this project.</CardDescription>
              </CardHeader>
              <CardContent className="space-y-2">
                <Button
                  variant="outline"
                  className="w-full justify-start gap-2"
                  onClick={() => setActiveTab("requirements")}
                >
                  <ClipboardList className="h-4 w-4" />
                  Browse Project Requirements
                </Button>
                {canManageReq && (
                  <Button
                    variant="outline"
                    className="w-full justify-start gap-2"
                    onClick={() => {
                      setActiveTab("requirements");
                      setEditingReq(null);
                      setReqFormOpen(true);
                    }}
                  >
                    <Plus className="h-4 w-4" />
                    Add Manual Requirement
                  </Button>
                )}
                {canEditProject && (
                  <Button
                    variant="outline"
                    className="w-full justify-start gap-2"
                    onClick={() => setEditProjectOpen(true)}
                  >
                    <Pencil className="h-4 w-4" />
                    Update Status or Timeline
                  </Button>
                )}
              </CardContent>
            </Card>
          </div>
        </div>
      )}

      {/* Tab 2: Requirements */}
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
              description="Add structured requirements manually with acceptance criteria. Automated SOW/PRD document extraction will plug into this module in Phase 2."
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
                      <th className="px-4 py-3 font-medium">Category</th>
                      <th className="px-4 py-3 font-medium">Priority</th>
                      <th className="px-4 py-3 font-medium">Status</th>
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
                        <td className="px-4 py-3 text-xs text-muted-foreground">
                          {req.category || "—"}
                        </td>
                        <td className="px-4 py-3">
                          <StatusBadge value={req.priority} />
                        </td>
                        <td className="px-4 py-3">
                          <StatusBadge value={req.current_status} />
                        </td>
                        <td className="px-4 py-3 text-right">
                          <div className="inline-flex items-center gap-1">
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

      {/* Future Phase 2+ Tabs */}
      {activeTab === "scope-changes" && (
        <EmptyState
          icon={SlidersHorizontal}
          badge="Planned · Phase 2"
          title="Scope Change Detection Engine"
          description="Tracks baseline scope versions and detects unapproved scope expansions from Jira, Slack, and pull requests. Database tables (`scope_versions`, `scope_changes`) are provisioned and ready for Phase 2."
        />
      )}

      {activeTab === "development-activity" && (
        <EmptyState
          icon={Activity}
          badge="Planned · Phase 2"
          title="Development Activity Correlation"
          description="Ingests commits, pull requests, and issue transitions from GitHub and Jira to correlate engineering activity with project requirements."
        />
      )}

      {activeTab === "risks" && (
        <EmptyState
          icon={AlertTriangle}
          badge="Planned · Phase 2"
          title="Delivery Risk Intelligence"
          description="Continuously evaluates missing implementation evidence, stalled requirements, and deadline risks. No risk records exist because automated analysis is scheduled for Phase 2."
        />
      )}

      {activeTab === "corrective-actions" && (
        <EmptyState
          icon={CheckSquare}
          badge="Planned · Phase 2"
          title="Controlled Corrective Actions & Approvals"
          description="Generates recommended remediation steps and routes them through human approval before n8n automation executes notifications or ticket updates."
        />
      )}

      {activeTab === "integrations" && (
        <EmptyState
          icon={GitBranch}
          badge="Planned · Phase 2"
          title="Project Connector Bindings"
          description="Bind specific GitHub repositories, Jira projects, Slack channels, and Google Drive folders to this project in Phase 2."
        />
      )}

      {activeTab === "reports" && (
        <EmptyState
          icon={FileBarChart2}
          badge="Planned · Phase 2"
          title="Executive Delivery Reports"
          description="Automated weekly scope, verification coverage, and delivery health digests will be generated here in Phase 2."
        />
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

      {/* View Requirement Details Modal */}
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

      {/* Delete Requirement Modal */}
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
