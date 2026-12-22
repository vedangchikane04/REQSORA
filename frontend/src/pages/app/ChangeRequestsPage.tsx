import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, GitPullRequestDraft, Plus, Sparkles, X } from "lucide-react";
import { toast } from "sonner";
import { EmptyState } from "@/components/common/EmptyState";
import { StatusBadge } from "@/components/common/StatusBadge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Modal } from "@/components/ui/modal";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { useAuth } from "@/context/AuthContext";
import { getApiErrorMessage } from "@/lib/api-client";
import { formatDateTime, formatEnumLabel } from "@/lib/utils";
import { governanceService } from "@/services/governanceService";
import { projectService } from "@/services/projectService";

export function ChangeRequestsPage() {
  const { activeOrganization } = useAuth();
  const queryClient = useQueryClient();

  const [tab, setTab] = useState<"crs" | "approvals">("crs");
  const [projectFilter, setProjectFilter] = useState("");
  const [createOpen, setCreateOpen] = useState(false);
  const [crProjectId, setCrProjectId] = useState("");
  const [crTitle, setCrTitle] = useState("");
  const [crDesc, setCrDesc] = useState("");
  const [crScopeImpact, setCrScopeImpact] = useState("");
  const [crScheduleImpact, setCrScheduleImpact] = useState("");
  const [crCostImpact, setCrCostImpact] = useState("");
  const [submitNow, setSubmitNow] = useState(true);

  const role = activeOrganization?.role ?? "VIEWER";
  const canCreate = ["OWNER", "ADMIN", "PROJECT_MANAGER", "MEMBER"].includes(role);
  const canDecide = ["OWNER", "ADMIN", "PROJECT_MANAGER"].includes(role);

  const projectsQuery = useQuery({
    queryKey: ["projects-cr", activeOrganization?.organization_id],
    queryFn: () => projectService.list({ page_size: 100 }),
    enabled: Boolean(activeOrganization),
  });

  const crsQuery = useQuery({
    queryKey: ["change-requests", activeOrganization?.organization_id, projectFilter],
    queryFn: () => governanceService.listChangeRequests(projectFilter || undefined),
    enabled: Boolean(activeOrganization),
  });

  const approvalsQuery = useQuery({
    queryKey: ["approvals", activeOrganization?.organization_id, projectFilter],
    queryFn: () => governanceService.listApprovals(projectFilter || undefined),
    enabled: Boolean(activeOrganization),
  });

  const createMutation = useMutation({
    mutationFn: () =>
      governanceService.createChangeRequest(crProjectId, {
        title: crTitle,
        description: crDesc || undefined,
        scope_impact: crScopeImpact || undefined,
        schedule_impact: crScheduleImpact || undefined,
        cost_impact: crCostImpact || undefined,
        submit_immediately: submitNow,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["change-requests"] });
      queryClient.invalidateQueries({ queryKey: ["approvals"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      setCreateOpen(false);
      setCrTitle("");
      setCrDesc("");
      setCrScopeImpact("");
      setCrScheduleImpact("");
      setCrCostImpact("");
      toast.success("Change request created.");
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Failed to create change request.")),
  });

  const impactMutation = useMutation({
    mutationFn: (crId: string) => governanceService.runCrAiImpact(crId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["change-requests"] });
      toast.success("Advisory AI impact assessment generated.");
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "AI impact analysis failed.")),
  });

  const decideCrMutation = useMutation({
    mutationFn: ({ id, decision }: { id: string; decision: "APPROVED" | "REJECTED" }) =>
      governanceService.decideChangeRequest(id, decision),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["change-requests"] });
      queryClient.invalidateQueries({ queryKey: ["approvals"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      toast.success("Change request decision recorded.");
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Decision failed.")),
  });

  const decideApprovalMutation = useMutation({
    mutationFn: ({ id, decision }: { id: string; decision: "APPROVED" | "REJECTED" }) =>
      governanceService.decideApproval(id, decision),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["approvals"] });
      queryClient.invalidateQueries({ queryKey: ["change-requests"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      toast.success("Approval decision recorded.");
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Approval failed.")),
  });

  const projects = projectsQuery.data?.items ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Change Requests &amp; Approvals</h1>
          <p className="mt-0.5 text-sm text-muted-foreground">
            Manage formal scope/schedule/cost change requests and human-in-the-loop approval gates.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div className="w-48">
            <Select
              aria-label="Filter by project"
              value={projectFilter}
              onChange={(e) => setProjectFilter(e.target.value)}
            >
              <option value="">All Projects</option>
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </Select>
          </div>
          {canCreate && (
            <Button
              size="sm"
              className="gap-1.5"
              onClick={() => {
                setCrProjectId(projectFilter || projects[0]?.id || "");
                setCreateOpen(true);
              }}
            >
              <Plus className="h-3.5 w-3.5" />
              New Change Request
            </Button>
          )}
        </div>
      </div>

      <div className="flex gap-2 border-b border-border pb-2">
        <Button
          size="sm"
          variant={tab === "crs" ? "default" : "outline"}
          onClick={() => setTab("crs")}
        >
          Change Requests ({crsQuery.data?.length ?? 0})
        </Button>
        <Button
          size="sm"
          variant={tab === "approvals" ? "default" : "outline"}
          onClick={() => setTab("approvals")}
        >
          Approval Queue ({approvalsQuery.data?.length ?? 0})
        </Button>
      </div>

      {tab === "crs" && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Change Requests</CardTitle>
            <CardDescription>
              AI can recommend impact assessments, but only authorized humans can approve or reject.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {crsQuery.isLoading ? (
              <Skeleton className="h-48 w-full" />
            ) : !crsQuery.data || crsQuery.data.length === 0 ? (
              <EmptyState
                icon={GitPullRequestDraft}
                title="No change requests yet"
                description="Create a change request to route scope, schedule, or cost changes for formal approval."
              />
            ) : (
              <div className="divide-y divide-border">
                {crsQuery.data.map((cr) => (
                  <div
                    key={cr.id}
                    className="flex flex-col justify-between gap-4 py-4 first:pt-0 last:pb-0 sm:flex-row sm:items-start"
                  >
                    <div className="space-y-1.5">
                      <div className="flex flex-wrap items-center gap-2">
                        <StatusBadge value={cr.status} />
                        <Badge variant="outline" className="text-[11px]">
                          {formatEnumLabel(cr.source_type)}
                        </Badge>
                        {cr.requester_name && (
                          <span className="text-xs text-muted-foreground">
                            by {cr.requester_name}
                          </span>
                        )}
                      </div>
                      <p className="font-medium text-foreground">{cr.title}</p>
                      {cr.description && (
                        <p className="text-xs text-muted-foreground">{cr.description}</p>
                      )}
                      <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground">
                        {cr.scope_impact && <span>Scope: {cr.scope_impact}</span>}
                        {cr.schedule_impact && <span>Schedule: {cr.schedule_impact}</span>}
                        {cr.cost_impact && <span>Cost: {cr.cost_impact}</span>}
                      </div>
                      {cr.ai_impact_analysis && (
                        <div className="rounded border border-blue-200 bg-blue-50/50 p-2.5 text-xs dark:border-blue-900 dark:bg-blue-950/20">
                          <span className="font-semibold">AI Impact Advisory: </span>
                          {String(
                            cr.ai_impact_analysis.recommended_scope_impact ||
                              cr.ai_impact_analysis.notes ||
                              ""
                          )}
                        </div>
                      )}
                    </div>

                    <div className="flex shrink-0 flex-wrap gap-1.5">
                      <Button
                        size="sm"
                        variant="outline"
                        className="gap-1"
                        disabled={impactMutation.isPending}
                        onClick={() => impactMutation.mutate(cr.id)}
                      >
                        <Sparkles className="h-3.5 w-3.5" />
                        AI Impact
                      </Button>
                      {canDecide &&
                        ["DRAFT", "SUBMITTED", "UNDER_REVIEW"].includes(cr.status) && (
                          <>
                            <Button
                              size="sm"
                              variant="outline"
                              className="gap-1"
                              onClick={() =>
                                decideCrMutation.mutate({ id: cr.id, decision: "APPROVED" })
                              }
                            >
                              <Check className="h-3.5 w-3.5 text-emerald-600" />
                              Approve
                            </Button>
                            <Button
                              size="sm"
                              variant="ghost"
                              className="gap-1 text-destructive"
                              onClick={() =>
                                decideCrMutation.mutate({ id: cr.id, decision: "REJECTED" })
                              }
                            >
                              <X className="h-3.5 w-3.5" />
                              Reject
                            </Button>
                          </>
                        )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {tab === "approvals" && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Human Approval Queue</CardTitle>
            <CardDescription>
              Audit-tracked sign-offs across change requests, requirements, and corrective actions.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {approvalsQuery.isLoading ? (
              <Skeleton className="h-40 w-full" />
            ) : !approvalsQuery.data || approvalsQuery.data.length === 0 ? (
              <p className="py-8 text-center text-sm text-muted-foreground">
                No approval records found.
              </p>
            ) : (
              <div className="divide-y divide-border">
                {approvalsQuery.data.map((a) => (
                  <div
                    key={a.id}
                    className="flex flex-col justify-between gap-3 py-3.5 first:pt-0 last:pb-0 sm:flex-row sm:items-center"
                  >
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge variant="outline">{formatEnumLabel(a.approval_type)}</Badge>
                        <StatusBadge value={a.status} />
                      </div>
                      <p className="text-sm font-medium">{a.title || "Approval Request"}</p>
                      <p className="text-xs text-muted-foreground">
                        Created {formatDateTime(a.created_at)}
                        {a.decided_at ? ` · Decided ${formatDateTime(a.decided_at)}` : ""}
                      </p>
                    </div>
                    {canDecide && a.status === "PENDING" && (
                      <div className="flex gap-1.5">
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() =>
                            decideApprovalMutation.mutate({ id: a.id, decision: "APPROVED" })
                          }
                        >
                          Approve
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          className="text-destructive"
                          onClick={() =>
                            decideApprovalMutation.mutate({ id: a.id, decision: "REJECTED" })
                          }
                        >
                          Reject
                        </Button>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {/* Create CR Modal */}
      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="New Change Request"
        description="Document proposed scope, schedule, or cost changes for formal review."
      >
        <form
          onSubmit={(e) => {
            e.preventDefault();
            createMutation.mutate();
          }}
          className="space-y-4"
        >
          <div className="space-y-1.5">
            <Label>Project</Label>
            <Select value={crProjectId} onChange={(e) => setCrProjectId(e.target.value)} required>
              <option value="">Select project...</option>
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label>Title</Label>
            <Input
              placeholder="Add SSO SAML support for enterprise tenant"
              value={crTitle}
              onChange={(e) => setCrTitle(e.target.value)}
              required
            />
          </div>
          <div className="space-y-1.5">
            <Label>Description</Label>
            <Textarea
              rows={3}
              value={crDesc}
              onChange={(e) => setCrDesc(e.target.value)}
              placeholder="Reason and context for the change..."
            />
          </div>
          <div className="grid gap-3 sm:grid-cols-3">
            <div className="space-y-1.5">
              <Label>Scope Impact</Label>
              <Input
                value={crScopeImpact}
                onChange={(e) => setCrScopeImpact(e.target.value)}
                placeholder="+2 endpoints"
              />
            </div>
            <div className="space-y-1.5">
              <Label>Schedule Impact</Label>
              <Input
                value={crScheduleImpact}
                onChange={(e) => setCrScheduleImpact(e.target.value)}
                placeholder="+4 days"
              />
            </div>
            <div className="space-y-1.5">
              <Label>Cost Impact</Label>
              <Input
                value={crCostImpact}
                onChange={(e) => setCrCostImpact(e.target.value)}
                placeholder="Within retainer"
              />
            </div>
          </div>
          <label className="flex items-center gap-2 text-xs">
            <input
              type="checkbox"
              checked={submitNow}
              onChange={(e) => setSubmitNow(e.target.checked)}
            />
            Submit immediately into approval queue
          </label>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setCreateOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={createMutation.isPending || !crProjectId}>
              {createMutation.isPending ? "Saving..." : "Create Change Request"}
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
