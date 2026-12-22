import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Link2, Plus, Sparkles, X } from "lucide-react";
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
import { intelligenceService } from "@/services/intelligenceService";
import { projectService } from "@/services/projectService";

export function EvidenceTraceabilityPage() {
  const { activeOrganization } = useAuth();
  const queryClient = useQueryClient();
  const [selectedProjectId, setSelectedProjectId] = useState("");
  const [linkOpen, setLinkOpen] = useState(false);
  const [reqId, setReqId] = useState("");
  const [sourceType, setSourceType] = useState("GITHUB_PR");
  const [sourceIdentifier, setSourceIdentifier] = useState("");
  const [sourceUrl, setSourceUrl] = useState("");
  const [relevantText, setRelevantText] = useState("");
  const [evidenceStatus, setEvidenceStatus] = useState("SUPPORTING");

  const role = activeOrganization?.role ?? "VIEWER";
  const canRun = ["OWNER", "ADMIN", "PROJECT_MANAGER", "MEMBER"].includes(role);
  const canReview = ["OWNER", "ADMIN", "PROJECT_MANAGER"].includes(role);

  const projectsQuery = useQuery({
    queryKey: ["projects-traceability", activeOrganization?.organization_id],
    queryFn: () => projectService.list({ page_size: 100 }),
    enabled: Boolean(activeOrganization),
  });

  const projects = projectsQuery.data?.items ?? [];
  const activeProjectId = selectedProjectId || projects[0]?.id || "";

  const matrixQuery = useQuery({
    queryKey: ["traceability-matrix", activeProjectId],
    queryFn: () => intelligenceService.getTraceability(activeProjectId),
    enabled: Boolean(activeProjectId),
  });

  const correlateMutation = useMutation({
    mutationFn: () => intelligenceService.correlateEvidence(activeProjectId),
    onSuccess: (items) => {
      queryClient.invalidateQueries({ queryKey: ["traceability-matrix", activeProjectId] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      toast.success(`Correlation complete: ${items.length} new candidate evidence link(s) found.`);
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Evidence correlation failed.")),
  });

  const createEvidenceMutation = useMutation({
    mutationFn: () =>
      intelligenceService.createManualEvidence(activeProjectId, {
        requirement_id: reqId,
        source_type: sourceType,
        source_identifier: sourceIdentifier,
        source_url: sourceUrl || undefined,
        relevant_text: relevantText || undefined,
        evidence_status: evidenceStatus,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["traceability-matrix", activeProjectId] });
      setLinkOpen(false);
      setSourceIdentifier("");
      setSourceUrl("");
      setRelevantText("");
      toast.success("Evidence linked to requirement.");
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Failed to link evidence.")),
  });

  const reviewMutation = useMutation({
    mutationFn: ({ id, review_status }: { id: string; review_status: "APPROVED" | "REJECTED" }) =>
      intelligenceService.reviewEvidence(id, { review_status }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["traceability-matrix", activeProjectId] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      toast.success("Evidence review recorded.");
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Failed to review evidence.")),
  });

  const matrix = matrixQuery.data;

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Evidence &amp; Traceability Matrix</h1>
          <p className="mt-0.5 text-sm text-muted-foreground">
            End-to-end requirement traceability across documents, Jira issues, GitHub code/CI, Slack
            context, change requests, and formal approvals.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div className="w-52">
            <Select
              aria-label="Select project for traceability"
              value={activeProjectId}
              onChange={(e) => setSelectedProjectId(e.target.value)}
            >
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </Select>
          </div>
          {canRun && activeProjectId && (
            <>
              <Button
                variant="outline"
                size="sm"
                className="gap-1.5"
                onClick={() => {
                  setReqId(matrix?.rows[0]?.requirement_id ?? "");
                  setLinkOpen(true);
                }}
              >
                <Plus className="h-3.5 w-3.5" />
                Link Evidence
              </Button>
              <Button
                size="sm"
                className="gap-1.5"
                disabled={correlateMutation.isPending}
                onClick={() => correlateMutation.mutate()}
              >
                <Sparkles className="h-3.5 w-3.5" />
                {correlateMutation.isPending ? "Correlating..." : "Correlate Evidence"}
              </Button>
            </>
          )}
        </div>
      </div>

      {!activeProjectId ? (
        <EmptyState
          icon={Link2}
          title="No projects available"
          description="Create a project and requirements to inspect traceability."
        />
      ) : matrixQuery.isLoading ? (
        <Skeleton className="h-64 w-full" />
      ) : !matrix || matrix.rows.length === 0 ? (
        <EmptyState
          icon={Link2}
          title="No requirements in this project yet"
          description="Add requirements to build the traceability matrix across documents, Jira, GitHub, and Slack."
        />
      ) : (
        <>
          {/* Summary Strip */}
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            <Card>
              <CardHeader className="pb-1">
                <CardDescription className="text-xs uppercase">Fully Supported</CardDescription>
              </CardHeader>
              <CardContent className="text-2xl font-semibold text-emerald-600 tabular-nums">
                {matrix.fully_supported_count}
              </CardContent>
            </Card>
            <Card>
              <CardHeader className="pb-1">
                <CardDescription className="text-xs uppercase">Partially Supported</CardDescription>
              </CardHeader>
              <CardContent className="text-2xl font-semibold text-blue-600 tabular-nums">
                {matrix.partially_supported_count}
              </CardContent>
            </Card>
            <Card>
              <CardHeader className="pb-1">
                <CardDescription className="text-xs uppercase">Awaiting Review</CardDescription>
              </CardHeader>
              <CardContent className="text-2xl font-semibold text-amber-600 tabular-nums">
                {matrix.awaiting_review_count}
              </CardContent>
            </Card>
            <Card>
              <CardHeader className="pb-1">
                <CardDescription className="text-xs uppercase">Conflicting</CardDescription>
              </CardHeader>
              <CardContent className="text-2xl font-semibold text-rose-600 tabular-nums">
                {matrix.conflicting_evidence_count}
              </CardContent>
            </Card>
            <Card>
              <CardHeader className="pb-1">
                <CardDescription className="text-xs uppercase">No Evidence</CardDescription>
              </CardHeader>
              <CardContent className="text-2xl font-semibold text-muted-foreground tabular-nums">
                {matrix.no_evidence_count}
              </CardContent>
            </Card>
          </div>

          {/* Traceability Matrix Cards */}
          <div className="space-y-4">
            {matrix.rows.map((row) => (
              <Card key={row.requirement_id}>
                <CardHeader className="pb-3">
                  <div className="flex flex-col justify-between gap-2 sm:flex-row sm:items-center">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs font-semibold text-primary">
                        {row.requirement_code}
                      </span>
                      <CardTitle className="text-base">{row.title}</CardTitle>
                      <StatusBadge value={row.traceability_state} />
                      <StatusBadge value={row.approval_status} />
                    </div>
                    <div className="flex flex-wrap gap-1.5 text-xs">
                      <Badge variant="outline">Docs: {row.documents_count}</Badge>
                      <Badge variant="outline">Jira: {row.jira_issues_count}</Badge>
                      <Badge variant="outline">GitHub: {row.github_links_count}</Badge>
                      <Badge variant="outline">Slack: {row.slack_links_count}</Badge>
                      <Badge variant="outline">Approvals: {row.approvals_count}</Badge>
                    </div>
                  </div>
                </CardHeader>
                <CardContent>
                  {row.evidence_items.length === 0 ? (
                    <p className="text-xs text-muted-foreground">
                      No evidence links recorded for this requirement yet.
                    </p>
                  ) : (
                    <div className="divide-y divide-border rounded-md border border-border">
                      {row.evidence_items.map((ev) => (
                        <div
                          key={ev.id}
                          className="flex flex-col justify-between gap-3 p-3 sm:flex-row sm:items-center"
                        >
                          <div className="min-w-0 space-y-1">
                            <div className="flex flex-wrap items-center gap-2">
                              <Badge variant="secondary" className="text-[11px]">
                                {ev.source_type || ev.evidence_type}
                              </Badge>
                              <span className="font-mono text-xs font-medium">
                                {ev.source_identifier}
                              </span>
                              <StatusBadge value={ev.evidence_status} />
                              <StatusBadge value={ev.review_status} />
                              {ev.confidence_score !== null && (
                                <span className="font-mono text-[11px] text-muted-foreground">
                                  {Math.round(ev.confidence_score * 100)}%
                                </span>
                              )}
                            </div>
                            {ev.ai_explanation && (
                              <p className="text-xs text-muted-foreground">{ev.ai_explanation}</p>
                            )}
                            {ev.relevant_text && (
                              <p className="line-clamp-2 text-xs text-foreground/80">
                                {ev.relevant_text}
                              </p>
                            )}
                          </div>
                          {canReview && ev.review_status === "PENDING_REVIEW" && (
                            <div className="flex shrink-0 gap-1.5">
                              <Button
                                size="sm"
                                variant="outline"
                                className="gap-1"
                                onClick={() =>
                                  reviewMutation.mutate({ id: ev.id, review_status: "APPROVED" })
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
                                  reviewMutation.mutate({ id: ev.id, review_status: "REJECTED" })
                                }
                              >
                                <X className="h-3.5 w-3.5" />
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
            ))}
          </div>
        </>
      )}

      {/* Manual Evidence Modal */}
      <Modal
        open={linkOpen}
        onClose={() => setLinkOpen(false)}
        title="Link Requirement Evidence"
        description="Manually attach code, Jira, Slack, document, or approval evidence to a requirement."
      >
        <form
          onSubmit={(e) => {
            e.preventDefault();
            createEvidenceMutation.mutate();
          }}
          className="space-y-4"
        >
          <div className="space-y-1.5">
            <Label>Requirement</Label>
            <Select value={reqId} onChange={(e) => setReqId(e.target.value)} required>
              <option value="">Select requirement...</option>
              {(matrix?.rows ?? []).map((r) => (
                <option key={r.requirement_id} value={r.requirement_id}>
                  {r.requirement_code} — {r.title}
                </option>
              ))}
            </Select>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label>Source Type</Label>
              <Select value={sourceType} onChange={(e) => setSourceType(e.target.value)}>
                <option value="GITHUB_PR">GitHub Pull Request</option>
                <option value="GITHUB_COMMIT">GitHub Commit</option>
                <option value="GITHUB_CHECK">GitHub CI Check</option>
                <option value="JIRA_ISSUE">Jira Issue</option>
                <option value="SLACK_MESSAGE">Slack Discussion</option>
                <option value="DOCUMENT_CHUNK">Document Reference</option>
                <option value="CHANGE_REQUEST">Change Request</option>
                <option value="APPROVAL">Approval Record</option>
              </Select>
            </div>
            <div className="space-y-1.5">
              <Label>Evidence Status</Label>
              <Select value={evidenceStatus} onChange={(e) => setEvidenceStatus(e.target.value)}>
                <option value="SUPPORTING">Supporting</option>
                <option value="PARTIAL">Partial</option>
                <option value="CONFLICTING">Conflicting</option>
              </Select>
            </div>
          </div>
          <div className="space-y-1.5">
            <Label>Source Identifier</Label>
            <Input
              placeholder="e.g. acme/api#42 or PROJ-104"
              value={sourceIdentifier}
              onChange={(e) => setSourceIdentifier(e.target.value)}
              required
            />
          </div>
          <div className="space-y-1.5">
            <Label>Source URL (optional)</Label>
            <Input
              placeholder="https://..."
              value={sourceUrl}
              onChange={(e) => setSourceUrl(e.target.value)}
            />
          </div>
          <div className="space-y-1.5">
            <Label>Relevant Notes / Excerpt</Label>
            <Textarea
              rows={3}
              value={relevantText}
              onChange={(e) => setRelevantText(e.target.value)}
              placeholder="Describe how this artifact satisfies or conflicts with the requirement..."
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setLinkOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={createEvidenceMutation.isPending || !reqId}>
              Save Evidence Link
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
