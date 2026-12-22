import { useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertCircle,
  ExternalLink,
  GitBranch,
  Link2,
  RefreshCw,
  Trash2,
} from "lucide-react";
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
import { formatDateTime } from "@/lib/utils";
import { githubService } from "@/services/githubService";

export function ProjectGitHubTab({ projectId }: { projectId: string }) {
  const { activeOrganization } = useAuth();
  const queryClient = useQueryClient();
  const [selectedRepoId, setSelectedRepoId] = useState("");

  const role = activeOrganization?.role ?? "VIEWER";
  const canSync = ["OWNER", "ADMIN", "PROJECT_MANAGER"].includes(role);

  const overviewQuery = useQuery({
    queryKey: ["project-github", projectId],
    queryFn: () => githubService.getProjectOverview(projectId),
    enabled: Boolean(projectId),
  });

  const reposQuery = useQuery({
    queryKey: ["github-repositories", activeOrganization?.organization_id],
    queryFn: () => githubService.listRepositories(),
    enabled: Boolean(activeOrganization && overviewQuery.data?.connected),
  });

  const invalidateAll = () => {
    queryClient.invalidateQueries({ queryKey: ["project-github", projectId] });
    queryClient.invalidateQueries({ queryKey: ["project-dev-activity", projectId] });
    queryClient.invalidateQueries({ queryKey: ["project-activities", projectId] });
    queryClient.invalidateQueries({ queryKey: ["github-repositories"] });
    queryClient.invalidateQueries({ queryKey: ["github-status"] });
    queryClient.invalidateQueries({ queryKey: ["org-dev-activity"] });
  };

  const mapMutation = useMutation({
    mutationFn: (githubRepositoryId: string) =>
      githubService.mapRepositoryToProject(projectId, {
        github_repository_id: githubRepositoryId,
        trigger_initial_sync: true,
      }),
    onSuccess: (res) => {
      invalidateAll();
      setSelectedRepoId("");
      if (res.sync_result?.status === "FAILED") {
        toast.warning(
          `Mapped ${res.mapping.repository_full_name}, but initial sync failed: ${res.sync_result.error ?? "Unknown error"}`
        );
      } else {
        toast.success(
          `Mapped and synced ${res.mapping.repository_full_name}${
            res.sync_result
              ? ` (${res.sync_result.pull_requests_synced} PRs, ${res.sync_result.commits_synced} commits)`
              : ""
          }.`
        );
      }
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Failed to map repository.")),
  });

  const syncMutation = useMutation({
    mutationFn: (githubRepositoryId?: string) =>
      githubService.syncProjectRepositories(projectId, githubRepositoryId),
    onSuccess: (res) => {
      invalidateAll();
      const failed = res.results.filter((r) => r.status === "FAILED");
      if (failed.length > 0) {
        toast.error(
          `Sync completed with ${failed.length} failure(s): ${failed[0].error ?? "Error"}`
        );
      } else {
        const totals = res.results.reduce(
          (acc, r) => ({
            prs: acc.prs + r.pull_requests_synced,
            commits: acc.commits + r.commits_synced,
            checks: acc.checks + r.check_runs_synced,
          }),
          { prs: 0, commits: 0, checks: 0 }
        );
        toast.success(
          `Synced ${res.results.length} repo(s): ${totals.prs} PRs, ${totals.commits} commits, ${totals.checks} CI checks.`
        );
      }
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Failed to synchronize repositories.")),
  });

  const unmapMutation = useMutation({
    mutationFn: (mappingId: string) =>
      githubService.unmapRepositoryFromProject(projectId, mappingId),
    onSuccess: () => {
      invalidateAll();
      toast.success("Repository unmapped from project.");
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Failed to unmap repository.")),
  });

  if (overviewQuery.isLoading) {
    return <Skeleton className="h-56 w-full" />;
  }

  const overview = overviewQuery.data;
  if (!overview) {
    return (
      <EmptyState
        icon={AlertCircle}
        title="Unable to load GitHub bindings"
        description="Check backend connectivity and try again."
      />
    );
  }

  if (!overview.connected) {
    return (
      <EmptyState
        icon={GitBranch}
        badge={overview.installation_status ? `Status: ${overview.installation_status}` : "Not Connected"}
        title="GitHub App Not Connected"
        description="Connect a GitHub App installation at the organization level before mapping repositories to this project."
        action={
          <Link to="/app/integrations">
            <Button>Go to Organization Integrations</Button>
          </Link>
        }
      />
    );
  }

  const mappedIds = new Set(overview.mappings.map((m) => m.github_repository_id));
  const availableRepos = (reposQuery.data ?? []).filter((r) => !mappedIds.has(r.id));

  return (
    <div className="space-y-6">
      {canSync && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Link2 className="h-4 w-4 text-primary" />
              Map GitHub Repository to Project
            </CardTitle>
            <CardDescription>
              Associate an organization repository with this project to collect pull requests,
              reviews, commits, branches, and CI check runs.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {availableRepos.length === 0 ? (
              <div className="flex flex-col justify-between gap-3 rounded-md border border-dashed border-border p-4 sm:flex-row sm:items-center">
                <p className="text-sm text-muted-foreground">
                  {(reposQuery.data ?? []).length === 0
                    ? "No repositories found on the active GitHub installation yet."
                    : "All accessible organization repositories are already mapped to this project."}
                </p>
                <Link to="/app/integrations">
                  <Button variant="outline" size="sm">
                    Manage Repositories
                  </Button>
                </Link>
              </div>
            ) : (
              <div className="flex flex-col gap-3 sm:flex-row">
                <div className="flex-1">
                  <Select
                    aria-label="Select repository to map"
                    value={selectedRepoId}
                    onChange={(e) => setSelectedRepoId(e.target.value)}
                  >
                    <option value="">Select a GitHub repository...</option>
                    {availableRepos.map((repo) => (
                      <option key={repo.id} value={repo.id}>
                        {repo.full_name} ({repo.is_private ? "Private" : "Public"})
                      </option>
                    ))}
                  </Select>
                </div>
                <Button
                  disabled={!selectedRepoId || mapMutation.isPending}
                  onClick={() => selectedRepoId && mapMutation.mutate(selectedRepoId)}
                  className="gap-1.5"
                >
                  <Link2 className="h-4 w-4" />
                  {mapMutation.isPending ? "Mapping & Syncing..." : "Map & Sync Repository"}
                </Button>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
          <div>
            <CardTitle className="text-base">Mapped GitHub Repositories</CardTitle>
            <CardDescription>
              Repositories actively tracked for this project ({overview.mappings.length}).
            </CardDescription>
          </div>
          {canSync && overview.mappings.length > 0 && (
            <Button
              variant="outline"
              size="sm"
              className="gap-1.5"
              disabled={syncMutation.isPending}
              onClick={() => syncMutation.mutate(undefined)}
            >
              <RefreshCw className={`h-3.5 w-3.5 ${syncMutation.isPending ? "animate-spin" : ""}`} />
              {syncMutation.isPending ? "Syncing All..." : "Sync All Mapped"}
            </Button>
          )}
        </CardHeader>
        <CardContent>
          {overview.mappings.length === 0 ? (
            <div className="rounded-md border border-dashed border-border py-10 text-center text-sm text-muted-foreground">
              No repositories mapped to this project yet.
            </div>
          ) : (
            <div className="divide-y divide-border">
              {overview.mappings.map((mapping) => (
                <div
                  key={mapping.id}
                  className="flex flex-col justify-between gap-4 py-4 first:pt-0 last:pb-0 sm:flex-row sm:items-center"
                >
                  <div className="min-w-0 space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-sm font-semibold text-foreground">
                        {mapping.repository_full_name}
                      </span>
                      <Badge variant="outline" className="text-[11px]">
                        {mapping.is_private ? "Private" : "Public"}
                      </Badge>
                      {mapping.default_branch && (
                        <Badge variant="secondary" className="font-mono text-[11px]">
                          {mapping.default_branch}
                        </Badge>
                      )}
                      {mapping.last_sync_status && <StatusBadge value={mapping.last_sync_status} />}
                    </div>
                    <p className="text-xs text-muted-foreground">
                      Last synchronized:{" "}
                      {mapping.last_synced_at
                        ? formatDateTime(mapping.last_synced_at)
                        : "Never synchronized"}
                    </p>
                    {mapping.last_sync_error && (
                      <p className="text-xs text-red-600 dark:text-red-400">
                        Sync error: {mapping.last_sync_error}
                      </p>
                    )}
                  </div>

                  <div className="flex shrink-0 items-center gap-2">
                    {mapping.repository_html_url && (
                      <a
                        href={mapping.repository_html_url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 rounded-md border border-border px-2.5 py-1.5 text-xs font-medium hover:bg-accent"
                      >
                        GitHub
                        <ExternalLink className="h-3 w-3" />
                      </a>
                    )}
                    {canSync && (
                      <>
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={syncMutation.isPending}
                          onClick={() => syncMutation.mutate(mapping.github_repository_id)}
                          className="gap-1"
                        >
                          <RefreshCw className="h-3.5 w-3.5" />
                          Sync
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          className="text-destructive hover:text-destructive"
                          disabled={unmapMutation.isPending}
                          onClick={() => unmapMutation.mutate(mapping.id)}
                          title="Unmap repository"
                        >
                          <Trash2 className="h-4 w-4" />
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
    </div>
  );
}
