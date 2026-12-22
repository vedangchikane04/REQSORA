import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, SlidersHorizontal, Sparkles, X } from "lucide-react";
import { toast } from "sonner";
import { EmptyState } from "@/components/common/EmptyState";
import { StatusBadge } from "@/components/common/StatusBadge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/context/AuthContext";
import { getApiErrorMessage } from "@/lib/api-client";
import { formatDateTime, formatEnumLabel } from "@/lib/utils";
import { intelligenceService } from "@/services/intelligenceService";
import { projectService } from "@/services/projectService";

export function ScopeIntelligencePage() {
  const { activeOrganization } = useAuth();
  const queryClient = useQueryClient();
  const [selectedProjectId, setSelectedProjectId] = useState("");

  const role = activeOrganization?.role ?? "VIEWER";
  const canRun = ["OWNER", "ADMIN", "PROJECT_MANAGER", "MEMBER"].includes(role);
  const canReview = ["OWNER", "ADMIN", "PROJECT_MANAGER"].includes(role);

  const projectsQuery = useQuery({
    queryKey: ["projects-scope", activeOrganization?.organization_id],
    queryFn: () => projectService.list({ page_size: 100 }),
    enabled: Boolean(activeOrganization),
  });

  const targetProjectId = selectedProjectId || projectsQuery.data?.items[0]?.id || "";

  const driftQuery = useQuery({
    queryKey: ["scope-drift", activeOrganization?.organization_id, selectedProjectId],
    queryFn: () =>
      selectedProjectId
        ? intelligenceService.listProjectScopeDrift(selectedProjectId)
        : intelligenceService.listOrgScopeDrift(),
    enabled: Boolean(activeOrganization),
  });

  const suggestionsQuery = useQuery({
    queryKey: ["ai-suggestions", targetProjectId],
    queryFn: () => intelligenceService.listSuggestions(targetProjectId),
    enabled: Boolean(targetProjectId),
  });

  const detectMutation = useMutation({
    mutationFn: () => intelligenceService.detectScopeDrift(targetProjectId),
    onSuccess: (items) => {
      queryClient.invalidateQueries({ queryKey: ["scope-drift"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      toast.success(`Scope drift scan completed (${items.length} total finding(s)).`);
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Scope drift detection failed.")),
  });

  const analyzeReqsMutation = useMutation({
    mutationFn: () => intelligenceService.analyzeRequirements(targetProjectId),
    onSuccess: (items) => {
      queryClient.invalidateQueries({ queryKey: ["ai-suggestions", targetProjectId] });
      toast.success(`Generated ${items.length} reviewable AI requirement insight(s).`);
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Requirement analysis failed.")),
  });

  const reviewDriftMutation = useMutation({
    mutationFn: ({ id, status }: { id: string; status: "CONFIRMED" | "DISMISSED" }) =>
      intelligenceService.reviewScopeDrift(id, status),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["scope-drift"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      toast.success("Scope drift finding updated.");
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Failed to update finding.")),
  });

  const reviewSuggestionMutation = useMutation({
    mutationFn: ({ id, decision }: { id: string; decision: "ACCEPTED" | "DISMISSED" }) =>
      intelligenceService.reviewSuggestion(id, decision),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["ai-suggestions", targetProjectId] });
      queryClient.invalidateQueries({ queryKey: ["requirements"] });
      toast.success("AI suggestion reviewed.");
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Failed to review suggestion.")),
  });

  const projects = projectsQuery.data?.items ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Scope &amp; Requirement Intelligence</h1>
          <p className="mt-0.5 text-sm text-muted-foreground">
            Compare approved requirements against development, Jira, Slack, and document signals.
            Human review is required before confirming scope drift or accepting AI suggestions.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div className="w-48">
            <Select
              aria-label="Select project"
              value={selectedProjectId}
              onChange={(e) => setSelectedProjectId(e.target.value)}
            >
              <option value="">All Projects (Drift)</option>
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </Select>
          </div>
          {canRun && targetProjectId && (
            <>
              <Button
                variant="outline"
                size="sm"
                className="gap-1.5"
                disabled={analyzeReqsMutation.isPending}
                onClick={() => analyzeReqsMutation.mutate()}
              >
                <Sparkles className="h-3.5 w-3.5" />
                {analyzeReqsMutation.isPending ? "Analyzing..." : "Analyze Requirements"}
              </Button>
              <Button
                size="sm"
                className="gap-1.5"
                disabled={detectMutation.isPending}
                onClick={() => detectMutation.mutate()}
              >
                <SlidersHorizontal className="h-3.5 w-3.5" />
                {detectMutation.isPending ? "Scanning..." : "Detect Scope Drift"}
              </Button>
            </>
          )}
        </div>
      </div>

      {/* Scope Drift Findings */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Scope Drift Findings</CardTitle>
          <CardDescription>
            Unmapped code/Jira work, missing evidence, and client change signals awaiting review.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {driftQuery.isLoading ? (
            <Skeleton className="h-40 w-full" />
          ) : !driftQuery.data || driftQuery.data.length === 0 ? (
            <EmptyState
              icon={SlidersHorizontal}
              title="No scope drift findings recorded"
              description="Run Detect Scope Drift on an active project to evaluate unlinked PRs, Jira issues, and requirement evidence gaps."
            />
          ) : (
            <div className="divide-y divide-border">
              {driftQuery.data.map((f) => (
                <div
                  key={f.id}
                  className="flex flex-col justify-between gap-3 py-4 first:pt-0 last:pb-0 sm:flex-row sm:items-start"
                >
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <StatusBadge value={f.severity} />
                      <StatusBadge value={f.review_status} />
                      {f.detected_source && (
                        <Badge variant="outline" className="text-[11px]">
                          {f.detected_source}
                        </Badge>
                      )}
                      {f.confidence_score !== null && (
                        <span className="font-mono text-xs text-muted-foreground">
                          {Math.round(f.confidence_score * 100)}% conf.
                        </span>
                      )}
                    </div>
                    <p className="font-medium text-foreground">{f.title}</p>
                    {f.description && (
                      <p className="text-xs text-muted-foreground">{f.description}</p>
                    )}
                    {f.recommended_action && (
                      <p className="text-xs text-blue-700 dark:text-blue-300">
                        Recommended: {f.recommended_action}
                      </p>
                    )}
                    <p className="text-[11px] text-muted-foreground">
                      Detected {formatDateTime(f.detected_at)}
                    </p>
                  </div>

                  {canReview && f.review_status === "PENDING_REVIEW" && (
                    <div className="flex shrink-0 gap-1.5">
                      <Button
                        size="sm"
                        variant="outline"
                        className="gap-1"
                        onClick={() =>
                          reviewDriftMutation.mutate({ id: f.id, status: "CONFIRMED" })
                        }
                      >
                        <Check className="h-3.5 w-3.5 text-emerald-600" />
                        Confirm
                      </Button>
                      <Button
                        size="sm"
                        variant="ghost"
                        className="gap-1 text-muted-foreground"
                        onClick={() =>
                          reviewDriftMutation.mutate({ id: f.id, status: "DISMISSED" })
                        }
                      >
                        <X className="h-3.5 w-3.5" />
                        Dismiss
                      </Button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* AI Requirement Suggestions */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">AI Requirement Intelligence &amp; Ambiguities</CardTitle>
          <CardDescription>
            Extracted and analyzed requirement insights. Approved requirements are never modified
            automatically.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {!targetProjectId ? (
            <p className="py-6 text-center text-sm text-muted-foreground">
              Create a project to view AI requirement suggestions.
            </p>
          ) : suggestionsQuery.isLoading ? (
            <Skeleton className="h-36 w-full" />
          ) : !suggestionsQuery.data || suggestionsQuery.data.length === 0 ? (
            <p className="py-6 text-center text-sm text-muted-foreground">
              No AI requirement suggestions generated for this project yet.
            </p>
          ) : (
            <div className="divide-y divide-border">
              {suggestionsQuery.data.map((s) => (
                <div
                  key={s.id}
                  className="flex flex-col justify-between gap-3 py-4 first:pt-0 last:pb-0 sm:flex-row sm:items-start"
                >
                  <div className="space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge variant="outline">{formatEnumLabel(s.requirement_type)}</Badge>
                      <StatusBadge value={s.review_status} />
                      {s.confidence_score !== null && (
                        <span className="font-mono text-xs text-muted-foreground">
                          {Math.round(s.confidence_score * 100)}% conf.
                        </span>
                      )}
                    </div>
                    <p className="font-medium text-foreground">{s.suggested_title}</p>
                    {s.intent && <p className="text-xs text-muted-foreground">Intent: {s.intent}</p>}
                    {s.acceptance_criteria && (
                      <p className="text-xs text-muted-foreground">
                        Acceptance Criteria: {s.acceptance_criteria}
                      </p>
                    )}
                    {(s.ambiguities ?? []).length > 0 && (
                      <p className="text-xs text-amber-700 dark:text-amber-300">
                        Ambiguities: {(s.ambiguities ?? []).join(" · ")}
                      </p>
                    )}
                    {(s.missing_information ?? []).length > 0 && (
                      <p className="text-xs text-rose-700 dark:text-rose-300">
                        Missing Info: {(s.missing_information ?? []).join(" · ")}
                      </p>
                    )}
                  </div>

                  {canReview && s.review_status === "PENDING_REVIEW" && (
                    <div className="flex shrink-0 gap-1.5">
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() =>
                          reviewSuggestionMutation.mutate({ id: s.id, decision: "ACCEPTED" })
                        }
                      >
                        Accept
                      </Button>
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() =>
                          reviewSuggestionMutation.mutate({ id: s.id, decision: "DISMISSED" })
                        }
                      >
                        Dismiss
                      </Button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
