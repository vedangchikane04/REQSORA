import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  CheckCircle2,
  ExternalLink,
  GitBranch,
  GitCommit,
  GitPullRequest,
  MessageSquare,
} from "lucide-react";
import { EmptyState } from "@/components/common/EmptyState";
import { StatusBadge } from "@/components/common/StatusBadge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/context/AuthContext";
import { formatDateTime, formatEnumLabel } from "@/lib/utils";
import { githubService } from "@/services/githubService";

export function DevelopmentActivityPage() {
  const { activeOrganization } = useAuth();
  const [eventTypeFilter, setEventTypeFilter] = useState("");
  const [page, setPage] = useState(1);

  const activityQuery = useQuery({
    queryKey: ["org-dev-activity", activeOrganization?.organization_id, eventTypeFilter, page],
    queryFn: () =>
      githubService.getOrganizationActivity({
        event_type: eventTypeFilter || undefined,
        page,
        page_size: 20,
      }),
    enabled: Boolean(activeOrganization),
  });

  if (activityQuery.isLoading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-8 w-64" />
        <Skeleton className="h-32 w-full" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }

  const data = activityQuery.data;
  if (!data) {
    return (
      <EmptyState
        icon={Activity}
        title="Unable to load development activity"
        description="Verify backend connectivity and retry."
      />
    );
  }

  const { summary } = data;
  const hasEvidence =
    summary.pull_request_count > 0 ||
    summary.commit_count > 0 ||
    summary.check_run_count > 0 ||
    data.events.total > 0;

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Development Activity</h1>
          <p className="mt-0.5 text-sm text-muted-foreground">
            Synced GitHub pull requests, reviews, commits, and CI check runs across{" "}
            {activeOrganization?.organization_name}.
          </p>
        </div>
        <Link to="/app/integrations">
          <Button variant="outline" size="sm" className="gap-1.5">
            <GitBranch className="h-4 w-4" />
            Manage GitHub Integration
          </Button>
        </Link>
      </div>

      {!hasEvidence ? (
        <EmptyState
          icon={Activity}
          title="No GitHub Development Activity Collected Yet"
          description="Connect a GitHub App installation, map repositories to projects, and run initial sync or receive GitHub webhooks to view live development evidence."
          action={
            <Link to="/app/integrations">
              <Button>Configure GitHub Integration</Button>
            </Link>
          }
        />
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Card>
              <CardHeader className="flex flex-row items-center justify-between pb-2">
                <CardDescription className="text-xs font-medium uppercase">
                  Pull Requests
                </CardDescription>
                <GitPullRequest className="h-4 w-4 text-blue-600" />
              </CardHeader>
              <CardContent>
                <div className="text-2xl font-bold">{summary.pull_request_count}</div>
                <p className="mt-1 text-xs text-muted-foreground">
                  {summary.open_pr_count} open · {summary.merged_pr_count} merged
                </p>
              </CardContent>
            </Card>
            <Card>
              <CardHeader className="flex flex-row items-center justify-between pb-2">
                <CardDescription className="text-xs font-medium uppercase">Commits</CardDescription>
                <GitCommit className="h-4 w-4 text-emerald-600" />
              </CardHeader>
              <CardContent>
                <div className="text-2xl font-bold">{summary.commit_count}</div>
                <p className="mt-1 text-xs text-muted-foreground">Normalized commit events</p>
              </CardContent>
            </Card>
            <Card>
              <CardHeader className="flex flex-row items-center justify-between pb-2">
                <CardDescription className="text-xs font-medium uppercase">
                  PR Reviews
                </CardDescription>
                <MessageSquare className="h-4 w-4 text-indigo-600" />
              </CardHeader>
              <CardContent>
                <div className="text-2xl font-bold">{summary.review_count}</div>
                <p className="mt-1 text-xs text-muted-foreground">Code reviews recorded</p>
              </CardContent>
            </Card>
            <Card>
              <CardHeader className="flex flex-row items-center justify-between pb-2">
                <CardDescription className="text-xs font-medium uppercase">
                  CI Check Runs
                </CardDescription>
                <CheckCircle2 className="h-4 w-4 text-teal-600" />
              </CardHeader>
              <CardContent>
                <div className="text-2xl font-bold">{summary.check_run_count}</div>
                <p className="mt-1 text-xs text-muted-foreground">
                  {summary.last_synced_at
                    ? `Last sync ${formatDateTime(summary.last_synced_at)}`
                    : "Normalized CI checks"}
                </p>
              </CardContent>
            </Card>
          </div>

          <div className="grid gap-6 lg:grid-cols-12">
            <Card className="lg:col-span-6">
              <CardHeader>
                <CardTitle className="text-base">Recent Pull Requests</CardTitle>
                <CardDescription>Synced pull requests across mapped repositories.</CardDescription>
              </CardHeader>
              <CardContent>
                {data.pull_requests.length === 0 ? (
                  <p className="py-6 text-center text-sm text-muted-foreground">
                    No pull requests synced yet.
                  </p>
                ) : (
                  <div className="divide-y divide-border">
                    {data.pull_requests.slice(0, 10).map((pr) => (
                      <div
                        key={pr.id}
                        className="flex items-start justify-between gap-3 py-3 first:pt-0 last:pb-0"
                      >
                        <div className="min-w-0 space-y-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="font-mono text-xs text-muted-foreground">
                              {pr.repository_name}#{pr.external_pr_number}
                            </span>
                            <StatusBadge value={pr.status} />
                            {pr.ci_status && <StatusBadge value={pr.ci_status} />}
                          </div>
                          <p className="truncate text-sm font-medium">{pr.title}</p>
                          <p className="text-xs text-muted-foreground">
                            {pr.author_handle || "unknown"} · {pr.review_count} review(s)
                          </p>
                        </div>
                        <Link
                          to={`/app/projects/${pr.project_id}`}
                          className="shrink-0 text-xs font-medium text-primary hover:underline"
                        >
                          Project
                        </Link>
                      </div>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>

            <Card className="lg:col-span-6">
              <CardHeader className="flex flex-row items-center justify-between gap-3">
                <div>
                  <CardTitle className="text-base">Event Stream</CardTitle>
                  <CardDescription>Commits, PR events, reviews, and CI checks.</CardDescription>
                </div>
                <div className="w-40">
                  <Select
                    aria-label="Filter organization events"
                    value={eventTypeFilter}
                    onChange={(e) => {
                      setEventTypeFilter(e.target.value);
                      setPage(1);
                    }}
                  >
                    <option value="">All Events</option>
                    <option value="COMMIT">Commits</option>
                    <option value="PULL_REQUEST">Pull Requests</option>
                    <option value="PULL_REQUEST_REVIEW">PR Reviews</option>
                    <option value="CHECK_RUN">CI Checks</option>
                  </Select>
                </div>
              </CardHeader>
              <CardContent>
                {data.events.items.length === 0 ? (
                  <p className="py-6 text-center text-sm text-muted-foreground">
                    No matching events found.
                  </p>
                ) : (
                  <div className="space-y-4">
                    <ul className="divide-y divide-border">
                      {data.events.items.map((ev) => (
                        <li
                          key={ev.id}
                          className="flex items-start justify-between gap-3 py-3 first:pt-0 last:pb-0"
                        >
                          <div className="min-w-0 space-y-1">
                            <div className="flex items-center gap-2">
                              <Badge variant="outline" className="text-[11px]">
                                {formatEnumLabel(ev.event_type)}
                              </Badge>
                              {ev.branch_name && (
                                <span className="font-mono text-xs text-muted-foreground">
                                  {ev.branch_name}
                                </span>
                              )}
                            </div>
                            <p className="truncate text-sm font-medium">{ev.title}</p>
                            <p className="text-xs text-muted-foreground">
                              {ev.author_identifier || "GitHub"} · {formatDateTime(ev.occurred_at)}
                            </p>
                          </div>
                          {ev.html_url && (
                            <a
                              href={ev.html_url}
                              target="_blank"
                              rel="noreferrer"
                              className="shrink-0 text-primary"
                              title="Open on GitHub"
                            >
                              <ExternalLink className="h-4 w-4" />
                            </a>
                          )}
                        </li>
                      ))}
                    </ul>

                    {data.events.total_pages > 1 && (
                      <div className="flex items-center justify-between border-t border-border pt-3 text-xs text-muted-foreground">
                        <span>
                          Page {data.events.page} of {data.events.total_pages}
                        </span>
                        <div className="flex gap-2">
                          <Button
                            size="sm"
                            variant="outline"
                            disabled={page <= 1}
                            onClick={() => setPage((p) => Math.max(1, p - 1))}
                          >
                            Previous
                          </Button>
                          <Button
                            size="sm"
                            variant="outline"
                            disabled={page >= data.events.total_pages}
                            onClick={() => setPage((p) => p + 1)}
                          >
                            Next
                          </Button>
                        </div>
                      </div>
                    )}
                  </div>
                )}
              </CardContent>
            </Card>
          </div>
        </>
      )}
    </div>
  );
}
