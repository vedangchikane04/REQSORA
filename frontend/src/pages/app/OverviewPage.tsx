import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  ClipboardCheck,
  FileWarning,
  FolderKanban,
  GitBranch,
  ShieldAlert,
  SlidersHorizontal,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ActivityList } from "@/components/common/ActivityList";
import { EmptyState } from "@/components/common/EmptyState";
import { StatusBadge } from "@/components/common/StatusBadge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/context/AuthContext";
import { formatDate, formatDateTime, formatEnumLabel } from "@/lib/utils";
import { dashboardService } from "@/services/dashboardService";

export function OverviewPage() {
  const { activeOrganization } = useAuth();

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ["dashboard", "overview", activeOrganization?.organization_id],
    queryFn: () => dashboardService.getOverview(),
    enabled: Boolean(activeOrganization),
  });

  if (isLoading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-8 w-64" />
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {Array.from({ length: 8 }).map((_, i) => (
            <Skeleton key={i} className="h-24 w-full" />
          ))}
        </div>
        <div className="grid gap-6 lg:grid-cols-2">
          <Skeleton className="h-64 w-full" />
          <Skeleton className="h-64 w-full" />
        </div>
      </div>
    );
  }

  if (isError || !data) {
    return (
      <EmptyState
        icon={ShieldAlert}
        title="Unable to load dashboard overview"
        description="Verify that the FastAPI backend and PostgreSQL database are reachable, then retry."
        action={<Button onClick={() => void refetch()}>Retry</Button>}
      />
    );
  }

  const { metrics } = data;
  const projChartData = data.project_status_breakdown.map((d) => ({
    name: formatEnumLabel(d.status),
    count: d.count,
  }));
  const reqChartData = data.requirement_status_breakdown.map((d) => ({
    name: formatEnumLabel(d.status),
    count: d.count,
  }));

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-foreground">
            Delivery Overview
          </h1>
          <p className="mt-0.5 text-sm text-muted-foreground">
            Live project, requirement, evidence, scope, and risk intelligence for{" "}
            {data.organization_name}.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link to="/app/integrations">
            <Button size="sm" variant="outline" className="gap-1.5">
              <GitBranch className="h-3.5 w-3.5" />
              Integrations
            </Button>
          </Link>
          <Link to="/app/projects">
            <Button size="sm" className="gap-1.5">
              Manage Projects
              <ArrowRight className="h-3.5 w-3.5" />
            </Button>
          </Link>
        </div>
      </div>

      {/* KPI Grid */}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-1.5">
            <CardDescription className="text-xs font-medium uppercase">Total Projects</CardDescription>
            <FolderKanban className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-semibold tabular-nums">{metrics.total_projects}</div>
            <p className="mt-0.5 text-xs text-muted-foreground">
              {metrics.active_projects} active in execution
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-1.5">
            <CardDescription className="text-xs font-medium uppercase">At-Risk Projects</CardDescription>
            <AlertTriangle className="h-4 w-4 text-amber-600" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-semibold tabular-nums">{metrics.at_risk_projects ?? 0}</div>
            <p className="mt-0.5 text-xs text-muted-foreground">
              {metrics.open_delivery_risks ?? 0} open risk detection(s)
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-1.5">
            <CardDescription className="text-xs font-medium uppercase">
              Open Scope Drift
            </CardDescription>
            <SlidersHorizontal className="h-4 w-4 text-blue-600" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-semibold tabular-nums">
              {metrics.open_scope_drift_findings ?? 0}
            </div>
            <p className="mt-0.5 text-xs text-muted-foreground">
              Pending or confirmed findings
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-1.5">
            <CardDescription className="text-xs font-medium uppercase">
              Pending Approvals
            </CardDescription>
            <CheckCircle2 className="h-4 w-4 text-emerald-600" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-semibold tabular-nums">{metrics.pending_approvals}</div>
            <p className="mt-0.5 text-xs text-muted-foreground">
              Change requests &amp; actions awaiting sign-off
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-1.5">
            <CardDescription className="text-xs font-medium uppercase">
              Total Requirements
            </CardDescription>
            <ClipboardCheck className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-semibold tabular-nums">{metrics.total_requirements}</div>
            <p className="mt-0.5 text-xs text-muted-foreground">
              {metrics.requirements_awaiting_verification} awaiting verification
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-1.5">
            <CardDescription className="text-xs font-medium uppercase">
              Missing Evidence
            </CardDescription>
            <FileWarning className="h-4 w-4 text-rose-600" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-semibold tabular-nums">
              {metrics.requirements_without_evidence ?? 0}
            </div>
            <p className="mt-0.5 text-xs text-muted-foreground">
              Requirements with zero linked evidence
            </p>
          </CardContent>
        </Card>

        {/* Integration Health Summary Span */}
        <Card className="sm:col-span-2">
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <div>
              <CardTitle className="text-xs font-medium uppercase text-muted-foreground">
                Integration Health
              </CardTitle>
            </div>
            <Link to="/app/integrations" className="text-xs font-medium text-primary hover:underline">
              Configure
            </Link>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
              {(data.integration_health ?? []).map((item) => (
                <div key={item.provider} className="rounded-md border border-border p-2">
                  <div className="flex items-center justify-between gap-1">
                    <span className="text-xs font-medium">{formatEnumLabel(item.provider)}</span>
                    <StatusBadge value={item.status} />
                  </div>
                  <p className="mt-1 text-[11px] text-muted-foreground">
                    {item.mapped_count} mapped ·{" "}
                    {item.last_synced_at ? formatDateTime(item.last_synced_at) : "Never synced"}
                  </p>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Charts */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Project Status Distribution</CardTitle>
            <CardDescription>Live counts grouped by current project lifecycle status.</CardDescription>
          </CardHeader>
          <CardContent>
            {projChartData.length === 0 ? (
              <div className="flex h-52 items-center justify-center rounded-md border border-dashed border-border text-sm text-muted-foreground">
                Create your first project to view status distribution.
              </div>
            ) : (
              <div className="h-52 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={projChartData} margin={{ top: 8, right: 12, left: -16, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
                    <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                    <Tooltip />
                    <Bar dataKey="count" fill="#2563eb" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-base">Requirement Verification Breakdown</CardTitle>
            <CardDescription>Live distribution across requirement verification states.</CardDescription>
          </CardHeader>
          <CardContent>
            {reqChartData.length === 0 ? (
              <div className="flex h-52 items-center justify-center rounded-md border border-dashed border-border text-sm text-muted-foreground">
                Add requirements inside a project to view verification progress.
              </div>
            ) : (
              <div className="h-52 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={reqChartData} margin={{ top: 8, right: 12, left: -16, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
                    <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                    <Tooltip />
                    <Bar dataKey="count" fill="#0f766e" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Project Overview Table & Recent Activity */}
      <div className="grid gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-7">
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle className="text-base">Active Workspace Projects</CardTitle>
              <CardDescription>Recently updated projects in {data.organization_name}.</CardDescription>
            </div>
            <Link to="/app/projects" className="text-xs font-medium text-primary hover:underline">
              View all
            </Link>
          </CardHeader>
          <CardContent>
            {data.projects.length === 0 ? (
              <div className="rounded-md border border-dashed border-border py-10 text-center">
                <p className="text-sm text-muted-foreground">No projects created yet.</p>
                <Link to="/app/projects" className="mt-3 inline-block">
                  <Button size="sm" variant="outline">
                    Create First Project
                  </Button>
                </Link>
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead>
                    <tr className="border-b border-border text-xs uppercase text-muted-foreground">
                      <th className="pb-2.5 font-medium">Project</th>
                      <th className="pb-2.5 font-medium">Status</th>
                      <th className="pb-2.5 font-medium">Priority</th>
                      <th className="pb-2.5 font-medium">Verified</th>
                      <th className="pb-2.5 font-medium">Target</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {data.projects.map((p) => (
                      <tr key={p.id} className="hover:bg-muted/40">
                        <td className="py-2.5 pr-3 font-medium">
                          <Link
                            to={`/app/projects/${p.id}`}
                            className="text-foreground hover:text-primary hover:underline"
                          >
                            {p.name}
                          </Link>
                        </td>
                        <td className="py-2.5 pr-3">
                          <StatusBadge value={p.status} />
                        </td>
                        <td className="py-2.5 pr-3">
                          <StatusBadge value={p.priority} />
                        </td>
                        <td className="py-2.5 pr-3">
                          <Badge variant="outline" className="tabular-nums text-[11px]">
                            {p.verified_requirement_count}/{p.requirement_count} ({p.progress_percentage}%)
                          </Badge>
                        </td>
                        <td className="py-2.5 text-xs text-muted-foreground">
                          {formatDate(p.target_date)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </CardContent>
        </Card>

        <Card className="lg:col-span-5">
          <CardHeader>
            <CardTitle className="text-base">Recent Audit Activity</CardTitle>
            <CardDescription>Server-recorded governance events across this organization.</CardDescription>
          </CardHeader>
          <CardContent>
            <ActivityList activities={data.recent_activities} />
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
