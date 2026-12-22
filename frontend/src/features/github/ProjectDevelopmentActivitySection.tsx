import { useState } from "react";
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
import { formatDateTime, formatEnumLabel } from "@/lib/utils";
import { githubService } from "@/services/githubService";

export function ProjectDevelopmentActivitySection({
  projectId,
  onOpenIntegrations,
}: {
  projectId: string;
  onOpenIntegrations?: () => void;
}) {
  const [subTab, setSubTab] = useState<"prs" | "events" | "branches" | "checks">("prs");
  const [eventTypeFilter, setEventTypeFilter] = useState("");
  const [page, setPage] = useState(1);

  const activityQuery = useQuery({
    queryKey: ["project-dev-activity", projectId, eventTypeFilter, page],
    queryFn: () =>
      githubService.getProjectDevelopmentActivity(projectId, {
        event_type: eventTypeFilter || undefined,
        page,
        page_size: 20,
      }),
    enabled: Boolean(projectId),
  });

  if (activityQuery.isLoading) {
    return <Skeleton className="h-64 w-full" />;
  }

  const data = activityQuery.data;
  if (!data) {
    return (
      <EmptyState
        icon={Activity}
        title="Unable to load development activity"
        description="Could not fetch GitHub activity for this project."
      />
    );
  }

  const { summary } = data;
  const hasAnyEvidence =
    summary.pull_request_count > 0 ||
    summary.commit_count > 0 ||
    summary.branch_count > 0 ||
    summary.check_run_count > 0 ||
    data.events.total > 0;

  if (!hasAnyEvidence) {
    return (
      <EmptyState
        icon={Activity}
        title="No GitHub Development Evidence Synced Yet"
        description="Map a GitHub repository to this project and trigger an initial sync to inspect pull requests, reviews, commits, branches, and CI checks."
        action={
          onOpenIntegrations ? (
            <Button onClick={onOpenIntegrations}>Configure Project GitHub Binding</Button>
          ) : undefined
        }
      />
    );
  }

  return (
    <div className="space-y-6">
      {/* Real DB Counts */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardDescription className="text-xs font-medium uppercase">Pull Requests</CardDescription>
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
            <p className="mt-1 text-xs text-muted-foreground">Synced commit records</p>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardDescription className="text-xs font-medium uppercase">PR Reviews</CardDescription>
            <MessageSquare className="h-4 w-4 text-indigo-600" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{summary.review_count}</div>
            <p className="mt-1 text-xs text-muted-foreground">Submitted code reviews</p>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardDescription className="text-xs font-medium uppercase">CI Check Runs</CardDescription>
            <CheckCircle2 className="h-4 w-4 text-teal-600" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{summary.check_run_count}</div>
            <p className="mt-1 text-xs text-muted-foreground">Checks &amp; workflow statuses</p>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardDescription className="text-xs font-medium uppercase">Branches</CardDescription>
            <GitBranch className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{summary.branch_count}</div>
            <p className="mt-1 text-xs text-muted-foreground">
              {summary.last_synced_at
                ? `Synced ${formatDateTime(summary.last_synced_at)}`
                : "Tracked branches"}
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Sub-navigation */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-2">
          <Button
            size="sm"
            variant={subTab === "prs" ? "default" : "outline"}
            onClick={() => setSubTab("prs")}
          >
            Pull Requests ({data.pull_requests.length})
          </Button>
          <Button
            size="sm"
            variant={subTab === "events" ? "default" : "outline"}
            onClick={() => setSubTab("events")}
          >
            Activity Timeline ({data.events.total})
          </Button>
          <Button
            size="sm"
            variant={subTab === "checks" ? "default" : "outline"}
            onClick={() => setSubTab("checks")}
          >
            CI Checks ({data.check_runs.length})
          </Button>
          <Button
            size="sm"
            variant={subTab === "branches" ? "default" : "outline"}
            onClick={() => setSubTab("branches")}
          >
            Branches ({data.branches.length})
          </Button>
        </div>

        {subTab === "events" && (
          <div className="w-48">
            <Select
              aria-label="Filter events by type"
              value={eventTypeFilter}
              onChange={(e) => {
                setEventTypeFilter(e.target.value);
                setPage(1);
              }}
            >
              <option value="">All Event Types</option>
              <option value="COMMIT">Commits</option>
              <option value="PULL_REQUEST">Pull Requests</option>
              <option value="PULL_REQUEST_REVIEW">PR Reviews</option>
              <option value="CHECK_RUN">CI Check Runs</option>
            </Select>
          </div>
        )}
      </div>

      {subTab === "prs" && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Pull Requests</CardTitle>
            <CardDescription>Normalized pull request metadata, review states, and CI outcomes.</CardDescription>
          </CardHeader>
          <CardContent>
            {data.pull_requests.length === 0 ? (
              <p className="py-8 text-center text-sm text-muted-foreground">
                No pull requests found for mapped repositories.
              </p>
            ) : (
              <div className="divide-y divide-border">
                {data.pull_requests.map((pr) => (
                  <div
                    key={pr.id}
                    className="flex flex-col justify-between gap-3 py-3.5 first:pt-0 last:pb-0 sm:flex-row sm:items-center"
                  >
                    <div className="min-w-0 space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-mono text-xs text-muted-foreground">
                          {pr.repository_name}#{pr.external_pr_number}
                        </span>
                        <StatusBadge value={pr.status} />
                        {pr.draft && <Badge variant="secondary">Draft</Badge>}
                        {pr.latest_review_state && (
                          <StatusBadge value={pr.latest_review_state} />
                        )}
                        {pr.ci_status && <StatusBadge value={pr.ci_status} />}
                      </div>
                      <p className="font-medium text-foreground">{pr.title}</p>
                      <p className="text-xs text-muted-foreground">
                        Author: {pr.author_handle || "unknown"} ·{" "}
                        <span className="font-mono">
                          {pr.head_branch || "?"} → {pr.base_branch || "?"}
                        </span>{" "}
                        · {pr.review_count} review(s)
                        {pr.merged_at ? ` · Merged ${formatDateTime(pr.merged_at)}` : ""}
                      </p>
                    </div>
                    {pr.url && (
                      <a
                        href={pr.url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex shrink-0 items-center gap-1 rounded-md border border-border px-2.5 py-1.5 text-xs font-medium hover:bg-accent"
                      >
                        View PR
                        <ExternalLink className="h-3 w-3" />
                      </a>
                    )}
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {subTab === "events" && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Development Activity Timeline</CardTitle>
            <CardDescription>
              Commits, PR transitions, reviews, and CI check runs recorded in `development_events`.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {data.events.items.length === 0 ? (
              <p className="py-8 text-center text-sm text-muted-foreground">
                No matching development events recorded.
              </p>
            ) : (
              <div className="space-y-4">
                <ul className="divide-y divide-border">
                  {data.events.items.map((ev) => (
                    <li
                      key={ev.id}
                      className="flex flex-col justify-between gap-2 py-3 first:pt-0 last:pb-0 sm:flex-row sm:items-center"
                    >
                      <div className="min-w-0 space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <Badge variant="outline" className="text-[11px]">
                            {formatEnumLabel(ev.event_type)}
                          </Badge>
                          {ev.branch_name && (
                            <span className="font-mono text-xs text-muted-foreground">
                              {ev.branch_name}
                            </span>
                          )}
                        </div>
                        <p className="truncate text-sm font-medium text-foreground">{ev.title}</p>
                        <p className="text-xs text-muted-foreground">
                          {ev.author_identifier || "GitHub"} · {formatDateTime(ev.occurred_at)}
                        </p>
                      </div>
                      {ev.html_url && (
                        <a
                          href={ev.html_url}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex shrink-0 items-center gap-1 text-xs font-medium text-primary hover:underline"
                        >
                          Open
                          <ExternalLink className="h-3 w-3" />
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
      )}

      {subTab === "checks" && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">CI &amp; GitHub Check Runs</CardTitle>
            <CardDescription>Normalized check run and commit status results.</CardDescription>
          </CardHeader>
          <CardContent>
            {data.check_runs.length === 0 ? (
              <p className="py-8 text-center text-sm text-muted-foreground">
                No CI check runs recorded for mapped repositories.
              </p>
            ) : (
              <div className="divide-y divide-border">
                {data.check_runs.map((chk) => (
                  <div
                    key={chk.id}
                    className="flex flex-col justify-between gap-2 py-3 first:pt-0 last:pb-0 sm:flex-row sm:items-center"
                  >
                    <div className="min-w-0 space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-medium text-foreground">{chk.name}</span>
                        <StatusBadge value={chk.conclusion || chk.status} />
                        <Badge variant="outline" className="text-[11px]">
                          {formatEnumLabel(chk.source_type)}
                        </Badge>
                      </div>
                      <p className="text-xs text-muted-foreground">
                        Commit <span className="font-mono">{chk.head_sha.slice(0, 7)}</span>
                        {chk.head_branch ? ` · Branch ${chk.head_branch}` : ""}
                        {chk.completed_at
                          ? ` · Completed ${formatDateTime(chk.completed_at)}`
                          : chk.started_at
                            ? ` · Started ${formatDateTime(chk.started_at)}`
                            : ""}
                      </p>
                    </div>
                    {chk.details_url && (
                      <a
                        href={chk.details_url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex shrink-0 items-center gap-1 text-xs font-medium text-primary hover:underline"
                      >
                        Details
                        <ExternalLink className="h-3 w-3" />
                      </a>
                    )}
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {subTab === "branches" && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Repository Branches</CardTitle>
            <CardDescription>Tracked branch heads and protection metadata.</CardDescription>
          </CardHeader>
          <CardContent>
            {data.branches.length === 0 ? (
              <p className="py-8 text-center text-sm text-muted-foreground">
                No branches recorded yet.
              </p>
            ) : (
              <div className="divide-y divide-border">
                {data.branches.map((br) => (
                  <div
                    key={br.id}
                    className="flex items-center justify-between gap-3 py-2.5 first:pt-0 last:pb-0"
                  >
                    <div className="flex flex-wrap items-center gap-2">
                      <GitBranch className="h-4 w-4 text-muted-foreground" />
                      <span className="font-mono text-sm font-medium">{br.name}</span>
                      {br.is_default && <Badge variant="info">Default</Badge>}
                      {br.is_protected && <Badge variant="outline">Protected</Badge>}
                    </div>
                    <span className="font-mono text-xs text-muted-foreground">
                      {br.head_sha ? br.head_sha.slice(0, 7) : "—"}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
