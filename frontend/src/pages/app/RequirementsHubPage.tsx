import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, CheckCircle2, ClipboardList, Search, XCircle } from "lucide-react";
import { toast } from "sonner";
import { EmptyState } from "@/components/common/EmptyState";
import { StatusBadge } from "@/components/common/StatusBadge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/context/AuthContext";
import { getApiErrorMessage } from "@/lib/api-client";
import { projectService } from "@/services/projectService";
import { requirementService } from "@/services/requirementService";
import type { RequirementStatus } from "@/types/api";

export function RequirementsHubPage() {
  const { activeOrganization } = useAuth();
  const queryClient = useQueryClient();
  const [selectedProjectId, setSelectedProjectId] = useState<string>("");
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<RequirementStatus | "">("");

  const role = activeOrganization?.role ?? "VIEWER";
  const canApprove = ["OWNER", "ADMIN", "PROJECT_MANAGER"].includes(role);

  const projectsQuery = useQuery({
    queryKey: ["projects", "selector", activeOrganization?.organization_id],
    queryFn: () => projectService.list({ page_size: 50, sort_by: "updated_at", sort_order: "desc" }),
    enabled: Boolean(activeOrganization),
  });

  useEffect(() => {
    const items = projectsQuery.data?.items ?? [];
    if (items.length > 0 && !items.some((p) => p.id === selectedProjectId)) {
      setSelectedProjectId(items[0].id);
    } else if (items.length === 0) {
      setSelectedProjectId("");
    }
  }, [projectsQuery.data, selectedProjectId]);

  const requirementsQuery = useQuery({
    queryKey: ["requirements", "hub", selectedProjectId, search, statusFilter],
    queryFn: () =>
      requirementService.listByProject(selectedProjectId, {
        search: search || undefined,
        status: statusFilter,
        page_size: 100,
      }),
    enabled: Boolean(selectedProjectId),
  });

  const approveMutation = useMutation({
    mutationFn: ({ id, decision }: { id: string; decision: "approve" | "reject" }) =>
      decision === "approve" ? requirementService.approve(id) : requirementService.reject(id),
    onSuccess: (updated) => {
      queryClient.invalidateQueries({ queryKey: ["requirements"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      toast.success(
        `Requirement ${updated.requirement_code} marked ${updated.approval_status?.toLowerCase() ?? "updated"}.`
      );
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Failed to update requirement approval.")),
  });

  if (projectsQuery.isLoading) {
    return <Skeleton className="h-64 w-full" />;
  }

  if (projectsQuery.isError) {
    return (
      <EmptyState
        icon={ClipboardList}
        title="Could not load projects"
        description="Unable to retrieve projects for requirement tracking."
        action={<Button onClick={() => void projectsQuery.refetch()}>Retry</Button>}
      />
    );
  }

  const projects = projectsQuery.data?.items ?? [];

  if (projects.length === 0) {
    return (
      <EmptyState
        icon={ClipboardList}
        title="No projects available yet"
        description="Requirements belong to projects. Create your first project to start capturing requirements and acceptance criteria."
        action={
          <Link to="/app/projects">
            <Button>Go to Projects</Button>
          </Link>
        }
      />
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Requirements</h1>
          <p className="mt-0.5 text-sm text-muted-foreground">
            Manage requirement baselines, formal approval states, and delivery verification across projects.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Select
            aria-label="Select project"
            value={selectedProjectId}
            onChange={(e) => setSelectedProjectId(e.target.value)}
            className="w-60"
          >
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </Select>
          {selectedProjectId && (
            <Link to={`/app/projects/${selectedProjectId}`}>
              <Button size="sm" variant="outline" className="gap-1.5">
                Open Project
                <ArrowRight className="h-4 w-4" />
              </Button>
            </Link>
          )}
        </div>
      </div>

      <Card>
        <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <CardTitle>Project Requirements</CardTitle>
            <CardDescription>
              Approve or review requirement baselines, then inspect traceability in Evidence or Scope Intelligence.
            </CardDescription>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <div className="relative w-56">
              <Search className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
              <Input
                placeholder="Search code or title..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                className="pl-8"
              />
            </div>
            <Select
              aria-label="Filter requirement status"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value as RequirementStatus | "")}
              className="w-44"
            >
              <option value="">All Statuses</option>
              <option value="NOT_STARTED">Not Started</option>
              <option value="IN_PROGRESS">In Progress</option>
              <option value="EVIDENCE_FOUND">Evidence Found</option>
              <option value="NEEDS_VERIFICATION">Needs Verification</option>
              <option value="VERIFIED">Verified</option>
              <option value="BLOCKED">Blocked</option>
              <option value="INCOMPLETE">Incomplete</option>
              <option value="UNCERTAIN">Uncertain</option>
            </Select>
          </div>
        </CardHeader>
        <CardContent>
          {requirementsQuery.isLoading ? (
            <Skeleton className="h-40 w-full" />
          ) : requirementsQuery.isError ? (
            <EmptyState
              icon={ClipboardList}
              title="Failed to load requirements"
              description="There was a problem loading requirements for this project."
              action={<Button onClick={() => void requirementsQuery.refetch()}>Retry</Button>}
            />
          ) : !requirementsQuery.data || requirementsQuery.data.items.length === 0 ? (
            <div className="rounded-md border border-dashed border-border py-10 text-center">
              <p className="text-sm text-muted-foreground">
                {search || statusFilter
                  ? "No requirements match the selected filter."
                  : "No requirements added to this project yet."}
              </p>
              {selectedProjectId && !search && !statusFilter && (
                <Link to={`/app/projects/${selectedProjectId}`} className="mt-3 inline-block">
                  <Button size="sm" variant="outline">
                    Open Project to Add Requirements
                  </Button>
                </Link>
              )}
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-border text-xs uppercase text-muted-foreground">
                    <th className="pb-2.5 pr-4 font-medium">Code</th>
                    <th className="pb-2.5 pr-4 font-medium">Title</th>
                    <th className="pb-2.5 pr-4 font-medium">Category</th>
                    <th className="pb-2.5 pr-4 font-medium">Priority</th>
                    <th className="pb-2.5 pr-4 font-medium">Delivery Status</th>
                    <th className="pb-2.5 pr-4 font-medium">Approval</th>
                    {canApprove && <th className="pb-2.5 text-right font-medium">Review</th>}
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {requirementsQuery.data.items.map((req) => (
                    <tr key={req.id} className="hover:bg-muted/30">
                      <td className="py-3 pr-4 font-mono text-xs font-semibold text-primary">
                        {req.requirement_code}
                      </td>
                      <td className="py-3 pr-4">
                        <p className="font-medium text-foreground">{req.title}</p>
                        {req.description && (
                          <p className="line-clamp-1 max-w-md text-xs text-muted-foreground">
                            {req.description}
                          </p>
                        )}
                      </td>
                      <td className="py-3 pr-4 text-xs text-muted-foreground">
                        {req.category || "—"}
                      </td>
                      <td className="py-3 pr-4">
                        <StatusBadge value={req.priority} />
                      </td>
                      <td className="py-3 pr-4">
                        <StatusBadge value={req.current_status} />
                      </td>
                      <td className="py-3 pr-4">
                        <StatusBadge value={req.approval_status || "PENDING"} />
                      </td>
                      {canApprove && (
                        <td className="py-3 text-right">
                          <div className="inline-flex items-center gap-1">
                            <Button
                              size="sm"
                              variant="ghost"
                              title="Approve baseline requirement"
                              disabled={
                                approveMutation.isPending || req.approval_status === "APPROVED"
                              }
                              onClick={() =>
                                approveMutation.mutate({ id: req.id, decision: "approve" })
                              }
                              className="h-7 gap-1 px-2 text-xs text-emerald-700 hover:bg-emerald-50 hover:text-emerald-800"
                            >
                              <CheckCircle2 className="h-3.5 w-3.5" />
                              Approve
                            </Button>
                            <Button
                              size="sm"
                              variant="ghost"
                              title="Reject requirement"
                              disabled={
                                approveMutation.isPending || req.approval_status === "REJECTED"
                              }
                              onClick={() =>
                                approveMutation.mutate({ id: req.id, decision: "reject" })
                              }
                              className="h-7 gap-1 px-2 text-xs text-red-700 hover:bg-red-50 hover:text-red-800"
                            >
                              <XCircle className="h-3.5 w-3.5" />
                              Reject
                            </Button>
                          </div>
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
