import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  ClipboardCheck,
  FolderKanban,
  Info,
  ShieldAlert,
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
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/context/AuthContext";
import { formatDate, formatEnumLabel } from "@/lib/utils";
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
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          {Array.from({ length: 5 }).map((_, i) => (
            <Skeleton key={i} className="h-28 w-full" />
          ))}
        </div>
        <div className="grid gap-6 lg:grid-cols-2">
          <Skeleton className="h-72 w-full" />
          <Skeleton className="h-72 w-full" />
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
      {/* Header */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground">
            Delivery Overview
          </h1>
          <p className="mt-0.5 text-sm text-muted-foreground">
            Live project, requirement, and audit metrics for {data.organization_name}.
          </p>
        </div>
        <Link to="/app/projects">
          <Button size="sm" className="gap-1.5">
            Manage Projects
            <ArrowRight className="h-4 w-4" />
          </Button>
        </Link>
      </div>

      {/* KPI Strip */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardDescription className="text-xs font-medium uppercase">
              Total Projects
            </CardDescription>
            <FolderKanban className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{metrics.total_projects}</div>
            <p className="mt-1 text-xs text-muted-foreground">Persisted in workspace</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardDescription className="text-xs font-medium uppercase">
              Active Projects
            </CardDescription>
            <CheckCircle2 className="h-4 w-4 text-blue-600" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{metrics.active_projects}</div>
            <p className="mt-1 text-xs text-muted-foreground">Currently in execution</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardDescription className="text-xs font-medium uppercase">
              Awaiting Verification
            </CardDescription>
            <ClipboardCheck className="h-4 w-4 text-amber-600" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{metrics.requirements_awaiting_verification}</div>
            <p className="mt-1 text-xs text-muted-foreground">
              Out of {metrics.total_requirements} requirements
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardDescription className="text-xs font-medium uppercase">
              Open Delivery Risks
            </CardDescription>
            <AlertTriangle className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            {metrics.risk_intelligence_enabled ? (
              <div className="text-2xl font-bold">{metrics.open_delivery_risks ?? 0}</div>
            ) : (
              <div className="text-sm font-semibold text-muted-foreground">Not Active</div>
            )}
            <p className="mt-1 text-xs text-muted-foreground">
              {metrics.risk_intelligence_enabled
                ? "Detected by risk engine"
                : "Risk engine scheduled for Phase 2"}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardDescription className="text-xs font-medium uppercase">
              Pending Approvals
            </CardDescription>
            <Info className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{metrics.pending_approvals}</div>
            <p className="mt-1 text-xs text-muted-foreground">
              Corrective actions awaiting sign-off
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Real Data Charts + Honest Delivery Health */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Project Status Distribution</CardTitle>
            <CardDescription>
              Live counts grouped by current project lifecycle status.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {projChartData.length === 0 ? (
              <div className="flex h-56 items-center justify-center rounded-md border border-dashed border-border text-sm text-muted-foreground">
                Create your first project to view status distribution.
              </div>
            ) : (
              <div className="h-56 w-full">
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
            <CardTitle>Requirement Verification Breakdown</CardTitle>
            <CardDescription>
              Live distribution across requirement verification states.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {reqChartData.length === 0 ? (
              <div className="flex h-56 items-center justify-center rounded-md border border-dashed border-border text-sm text-muted-foreground">
                Add requirements inside a project to view verification progress.
              </div>
            ) : (
              <div className="h-56 w-full">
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

      {/* Delivery Health Notice */}
      <Card className="border-blue-200/80 bg-blue-50/40 dark:border-blue-900 dark:bg-blue-950/20">
        <CardContent className="flex items-start gap-3 p-4">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-blue-600" />
          <div className="text-sm">
            <span className="font-semibold text-foreground">Delivery Health &amp; Intelligence Status: </span>
            <span className="text-muted-foreground">
              Currently displaying live PostgreSQL project and requirement metrics (
              {metrics.total_projects} projects, {metrics.total_requirements} requirements).
              Automated risk detections, scope drift alerts, and GitHub/Jira/Slack correlations
              are unavailable until Phase 2 integrations are enabled—DeliveryGuard never
              substitutes zero-risk placeholders for uncollected intelligence data.
            </span>
          </div>
        </CardContent>
      </Card>

      {/* Project Overview Table & Recent Activity */}
      <div className="grid gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-7">
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle>Project Overview</CardTitle>
              <CardDescription>Recently updated projects in your organization.</CardDescription>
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
                      <th className="pb-2.5 font-medium">Progress</th>
                      <th className="pb-2.5 font-medium">Target Date</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {data.projects.map((p) => (
                      <tr key={p.id} className="hover:bg-muted/40">
                        <td className="py-3 pr-3 font-medium">
                          <Link
                            to={`/app/projects/${p.id}`}
                            className="text-foreground hover:text-primary hover:underline"
                          >
                            {p.name}
                          </Link>
                        </td>
                        <td className="py-3 pr-3">
                          <StatusBadge value={p.status} />
                        </td>
                        <td className="py-3 pr-3">
                          <StatusBadge value={p.priority} />
                        </td>
                        <td className="py-3 pr-3">
                          <div className="flex items-center gap-2">
                            <div className="h-1.5 w-16 overflow-hidden rounded-full bg-secondary">
                              <div
                                className="h-full bg-primary"
                                style={{ width: `${p.progress_percentage}%` }}
                              />
                            </div>
                            <span className="text-xs text-muted-foreground">
                              {p.progress_percentage}%
                            </span>
                          </div>
                        </td>
                        <td className="py-3 text-xs text-muted-foreground">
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
            <CardTitle>Recent Activity</CardTitle>
            <CardDescription>Server-recorded audit events for this organization.</CardDescription>
          </CardHeader>
          <CardContent>
            <ActivityList activities={data.recent_activities} />
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
