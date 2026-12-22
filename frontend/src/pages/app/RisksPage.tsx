import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, ShieldAlert } from "lucide-react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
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

export function RisksPage() {
  const { activeOrganization } = useAuth();
  const queryClient = useQueryClient();
  const [selectedProjectId, setSelectedProjectId] = useState("");

  const role = activeOrganization?.role ?? "VIEWER";
  const canRun = ["OWNER", "ADMIN", "PROJECT_MANAGER", "MEMBER"].includes(role);
  const canReview = ["OWNER", "ADMIN", "PROJECT_MANAGER"].includes(role);

  const projectsQuery = useQuery({
    queryKey: ["projects-risks", activeOrganization?.organization_id],
    queryFn: () => projectService.list({ page_size: 100 }),
    enabled: Boolean(activeOrganization),
  });

  const projects = projectsQuery.data?.items ?? [];
  const activeProjectId = selectedProjectId || projects[0]?.id || "";

  const riskDashboardQuery = useQuery({
    queryKey: ["project-risks", activeProjectId],
    queryFn: () => intelligenceService.getProjectRisks(activeProjectId),
    enabled: Boolean(activeProjectId),
  });

  const analyzeMutation = useMutation({
    mutationFn: () => intelligenceService.analyzeProjectRisks(activeProjectId),
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ["project-risks", activeProjectId] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      toast.success(
        `Risk assessment complete: ${res.overall_risk_score ?? 0}/100 (${res.risk_level ?? "LOW"})`
      );
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Risk analysis failed.")),
  });

  const updateStatusMutation = useMutation({
    mutationFn: ({
      riskId,
      status,
    }: {
      riskId: string;
      status: "OPEN" | "MITIGATING" | "RESOLVED" | "DISMISSED";
    }) => intelligenceService.updateRiskStatus(riskId, status),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["project-risks", activeProjectId] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      toast.success("Risk status updated.");
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Failed to update risk status.")),
  });

  const data = riskDashboardQuery.data;
  const chartData = (data?.history ?? []).map((h) => ({
    time: new Date(h.recorded_at).toLocaleDateString(),
    score: h.overall_risk_score,
  }));

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Delivery Risk Intelligence</h1>
          <p className="mt-0.5 text-sm text-muted-foreground">
            Transparent multi-factor risk scoring across evidence gaps, scope drift, blockers,
            approvals, and CI health.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div className="w-52">
            <Select
              aria-label="Select project for risk dashboard"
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
            <Button
              size="sm"
              className="gap-1.5"
              disabled={analyzeMutation.isPending}
              onClick={() => analyzeMutation.mutate()}
            >
              <ShieldAlert className="h-3.5 w-3.5" />
              {analyzeMutation.isPending ? "Scoring..." : "Run Risk Analysis"}
            </Button>
          )}
        </div>
      </div>

      {!activeProjectId ? (
        <EmptyState
          icon={AlertTriangle}
          title="No projects available"
          description="Create a project first to evaluate delivery risks."
        />
      ) : riskDashboardQuery.isLoading ? (
        <Skeleton className="h-64 w-full" />
      ) : !data ? (
        <EmptyState
          icon={AlertTriangle}
          title="Unable to load risk intelligence"
          description="Retry loading project risks."
        />
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Card>
              <CardHeader className="pb-1.5">
                <CardDescription className="text-xs uppercase">Overall Risk Score</CardDescription>
              </CardHeader>
              <CardContent>
                <div className="text-2xl font-semibold tabular-nums">
                  {data.overall_risk_score !== null ? `${data.overall_risk_score}/100` : "Not Assessed"}
                </div>
              </CardContent>
            </Card>
            <Card>
              <CardHeader className="pb-1.5">
                <CardDescription className="text-xs uppercase">Risk Level</CardDescription>
              </CardHeader>
              <CardContent>
                {data.risk_level ? (
                  <StatusBadge value={data.risk_level} />
                ) : (
                  <Badge variant="secondary">Unassessed</Badge>
                )}
              </CardContent>
            </Card>
            <Card>
              <CardHeader className="pb-1.5">
                <CardDescription className="text-xs uppercase">Open Risks</CardDescription>
              </CardHeader>
              <CardContent>
                <div className="text-2xl font-semibold tabular-nums">{data.open_risks_count}</div>
              </CardContent>
            </Card>
            <Card>
              <CardHeader className="pb-1.5">
                <CardDescription className="text-xs uppercase">Active Blockers</CardDescription>
              </CardHeader>
              <CardContent>
                <div className="text-2xl font-semibold tabular-nums text-rose-600">
                  {data.blockers_count}
                </div>
              </CardContent>
            </Card>
          </div>

          {chartData.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle className="text-base">Historical Risk Trend</CardTitle>
                <CardDescription>Recorded risk score snapshots over time.</CardDescription>
              </CardHeader>
              <CardContent>
                <div className="h-52 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={chartData} margin={{ top: 8, right: 16, left: -12, bottom: 0 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
                      <XAxis dataKey="time" tick={{ fontSize: 11 }} />
                      <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Line
                        type="monotone"
                        dataKey="score"
                        stroke="#dc2626"
                        strokeWidth={2}
                        dot={{ r: 3 }}
                      />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </CardContent>
            </Card>
          )}

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Detected Risks &amp; Mitigations</CardTitle>
              <CardDescription>
                Actionable risks derived from real requirement, evidence, blocker, and CI records.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {data.risks.length === 0 ? (
                <p className="py-8 text-center text-sm text-muted-foreground">
                  No risks detected yet. Run Risk Analysis to evaluate this project.
                </p>
              ) : (
                <div className="divide-y divide-border">
                  {data.risks.map((r) => (
                    <div
                      key={r.id}
                      className="flex flex-col justify-between gap-3 py-4 first:pt-0 last:pb-0 sm:flex-row sm:items-start"
                    >
                      <div className="space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <StatusBadge value={r.severity} />
                          <StatusBadge value={r.status} />
                          <Badge variant="outline" className="text-[11px]">
                            {formatEnumLabel(r.category)}
                          </Badge>
                          {r.is_blocker && <Badge variant="danger">Blocker</Badge>}
                        </div>
                        <p className="font-medium text-foreground">{r.title}</p>
                        {r.description && (
                          <p className="text-xs text-muted-foreground">{r.description}</p>
                        )}
                        {r.recommended_mitigation && (
                          <p className="text-xs text-blue-700 dark:text-blue-300">
                            Mitigation: {r.recommended_mitigation}
                          </p>
                        )}
                        <p className="text-[11px] text-muted-foreground">
                          Detected {formatDateTime(r.detected_at)}
                        </p>
                      </div>
                      {canReview && (
                        <div className="w-40 shrink-0">
                          <Select
                            aria-label="Update risk status"
                            value={r.status}
                            onChange={(e) =>
                              updateStatusMutation.mutate({
                                riskId: r.id,
                                status: e.target.value as
                                  | "OPEN"
                                  | "MITIGATING"
                                  | "RESOLVED"
                                  | "DISMISSED",
                              })
                            }
                          >
                            <option value="OPEN">Open</option>
                            <option value="MITIGATING">Mitigating</option>
                            <option value="RESOLVED">Resolved</option>
                            <option value="DISMISSED">Dismissed</option>
                          </Select>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
}
