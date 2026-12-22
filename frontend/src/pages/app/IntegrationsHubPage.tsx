import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  CheckCircle2,
  ExternalLink,
  FolderOpen,
  GitBranch,
  HardDrive,
  Link2,
  MessageSquare,
  RefreshCw,
  Search,
  ShieldCheck,
  Ticket,
  Trash2,
  Unplug,
} from "lucide-react";
import { toast } from "sonner";
import { EmptyState } from "@/components/common/EmptyState";
import { StatusBadge } from "@/components/common/StatusBadge";
import { ConnectionStatusPill } from "@/components/marketing/ConnectionStatusPill";
import {
  deriveDriveConnectionState,
  deriveJiraConnectionState,
  deriveSlackConnectionState,
} from "@/lib/connection-status";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Modal } from "@/components/ui/modal";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/context/AuthContext";
import { getApiErrorMessage } from "@/lib/api-client";
import { formatDateTime, formatEnumLabel } from "@/lib/utils";
import { githubService } from "@/services/githubService";
import { integrationsService } from "@/services/integrationsService";
import { projectService } from "@/services/projectService";
import type { GitHubRepository } from "@/types/api";

type ProviderTab = "github" | "jira" | "slack" | "google-drive" | "history";

export function IntegrationsHubPage() {
  const { activeOrganization } = useAuth();
  const queryClient = useQueryClient();
  const [searchParams, setSearchParams] = useSearchParams();

  const initialTab = (searchParams.get("tab") as ProviderTab) || "github";
  const [activeTab, setActiveTab] = useState<ProviderTab>(initialTab);
  const [repoSearch, setRepoSearch] = useState("");
  const [mappedFilter, setMappedFilter] = useState<"" | "mapped" | "unmapped">("");
  const [mappingRepo, setMappingRepo] = useState<GitHubRepository | null>(null);
  const [targetProjectId, setTargetProjectId] = useState("");
  const [disconnectOpen, setDisconnectOpen] = useState(false);

  const orgId = activeOrganization?.organization_id;
  const role = activeOrganization?.role ?? "VIEWER";
  const canManage = ["OWNER", "ADMIN"].includes(role);
  const canMapRepos = ["OWNER", "ADMIN", "PROJECT_MANAGER"].includes(role);

  useEffect(() => {
    const ghStatus = searchParams.get("github_status") || searchParams.get("status");
    const provider = searchParams.get("provider") || "github";
    const reason = searchParams.get("reason");
    if (ghStatus === "connected") {
      toast.success(`${formatEnumLabel(provider)} connected and synchronized.`);
      searchParams.delete("github_status");
      searchParams.delete("status");
      searchParams.delete("provider");
      searchParams.delete("installation_id");
      setSearchParams(searchParams, { replace: true });
    } else if (ghStatus === "error") {
      toast.error(reason || `${formatEnumLabel(provider)} authorization could not be completed.`);
      searchParams.delete("github_status");
      searchParams.delete("status");
      searchParams.delete("provider");
      searchParams.delete("reason");
      setSearchParams(searchParams, { replace: true });
    }
  }, [searchParams, setSearchParams]);

  const statusQuery = useQuery({
    queryKey: ["github-status", orgId],
    queryFn: () => githubService.getStatus(),
    enabled: Boolean(orgId),
  });

  const reposQuery = useQuery({
    queryKey: ["github-repositories", orgId, repoSearch, mappedFilter],
    queryFn: () =>
      githubService.listRepositories({
        search: repoSearch,
        mapped_filter: mappedFilter,
      }),
    enabled: Boolean(orgId && statusQuery.data?.installation),
  });

  const projectsQuery = useQuery({
    queryKey: ["projects-for-mapping", orgId],
    queryFn: () => projectService.list({ page_size: 100 }),
    enabled: Boolean(orgId && canMapRepos),
  });

  const jiraStatusQuery = useQuery({
    queryKey: ["jira-status", orgId],
    queryFn: () => integrationsService.getJiraStatus(),
    enabled: Boolean(orgId && activeTab === "jira"),
  });

  const slackStatusQuery = useQuery({
    queryKey: ["slack-status", orgId],
    queryFn: () => integrationsService.getSlackStatus(),
    enabled: Boolean(orgId && activeTab === "slack"),
  });

  const driveStatusQuery = useQuery({
    queryKey: ["drive-status", orgId],
    queryFn: () => integrationsService.getDriveStatus(),
    enabled: Boolean(orgId && activeTab === "google-drive"),
  });

  const syncLogsQuery = useQuery({
    queryKey: ["integration-sync-logs", orgId],
    queryFn: () => integrationsService.listSyncLogs(),
    enabled: Boolean(orgId && activeTab === "history"),
  });

  const invalidateGitHubQueries = () => {
    queryClient.invalidateQueries({ queryKey: ["github-status", orgId] });
    queryClient.invalidateQueries({ queryKey: ["github-repositories"] });
    queryClient.invalidateQueries({ queryKey: ["project-github"] });
    queryClient.invalidateQueries({ queryKey: ["project-dev-activity"] });
    queryClient.invalidateQueries({ queryKey: ["org-dev-activity"] });
    queryClient.invalidateQueries({ queryKey: ["org-activities"] });
  };

  const connectMutation = useMutation({
    mutationFn: () => githubService.getInstallUrl(),
    onSuccess: (res) => {
      window.location.assign(res.install_url);
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Unable to initiate GitHub App install.")),
  });

  const refreshMutation = useMutation({
    mutationFn: () => githubService.refreshRepositories(),
    onSuccess: (repos) => {
      invalidateGitHubQueries();
      toast.success(`Refreshed ${repos.length} accessible GitHub repository(ies).`);
    },
    onError: (err) =>
      toast.error(getApiErrorMessage(err, "Failed to refresh GitHub repositories.")),
  });

  const disconnectMutation = useMutation({
    mutationFn: () => githubService.disconnectInstallation(),
    onSuccess: () => {
      invalidateGitHubQueries();
      setDisconnectOpen(false);
      toast.success("GitHub App disconnected from organization.");
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Failed to disconnect GitHub App.")),
  });

  const mapMutation = useMutation({
    mutationFn: ({ projectId, repoId }: { projectId: string; repoId: string }) =>
      githubService.mapRepositoryToProject(projectId, {
        github_repository_id: repoId,
        trigger_initial_sync: true,
      }),
    onSuccess: (res) => {
      invalidateGitHubQueries();
      setMappingRepo(null);
      setTargetProjectId("");
      if (res.sync_result?.status === "FAILED") {
        toast.warning(
          `Mapped ${res.mapping.repository_full_name}, but initial sync failed: ${res.sync_result.error ?? "Unknown error"}`
        );
      } else {
        toast.success(`Mapped and synced ${res.mapping.repository_full_name}.`);
      }
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Failed to map repository to project.")),
  });

  const syncMappingMutation = useMutation({
    mutationFn: ({ projectId, repoId }: { projectId: string; repoId: string }) =>
      githubService.syncProjectRepositories(projectId, repoId),
    onSuccess: (res) => {
      invalidateGitHubQueries();
      const first = res.results[0];
      if (first?.status === "FAILED") {
        toast.error(`Sync failed: ${first.error ?? "Unknown error"}`);
      } else if (first) {
        toast.success(
          `Synced ${first.full_name}: ${first.pull_requests_synced} PRs, ${first.commits_synced} commits.`
        );
      }
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Failed to synchronize repository.")),
  });

  const unmapMutation = useMutation({
    mutationFn: ({ projectId, mappingId }: { projectId: string; mappingId: string }) =>
      githubService.unmapRepositoryFromProject(projectId, mappingId),
    onSuccess: () => {
      invalidateGitHubQueries();
      toast.success("Repository unmapped from project.");
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Failed to unmap repository.")),
  });

  const oauthConnectMutation = useMutation({
    mutationFn: (provider: "jira" | "slack" | "google-drive") => {
      if (provider === "jira") return integrationsService.getJiraOAuthUrl();
      if (provider === "slack") return integrationsService.getSlackOAuthUrl();
      return integrationsService.getDriveOAuthUrl();
    },
    onSuccess: (res) => window.location.assign(res.auth_url),
    onError: (err) => toast.error(getApiErrorMessage(err, "OAuth initiation failed.")),
  });

  if (statusQuery.isLoading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-8 w-64" />
        <Skeleton className="h-48 w-full" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }

  if (statusQuery.isError || !statusQuery.data) {
    return (
      <EmptyState
        icon={AlertTriangle}
        title="Unable to load integration status"
        description="Verify the FastAPI backend is running and retry."
        action={<Button onClick={() => void statusQuery.refetch()}>Retry</Button>}
      />
    );
  }

  const statusData = statusQuery.data;
  const installation = statusData.installation;
  const projects = projectsQuery.data?.items ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Integrations</h1>
          <p className="mt-0.5 text-sm text-muted-foreground">
            Connect GitHub, Jira Cloud, Slack, and Google Drive for{" "}
            {activeOrganization?.organization_name}. Map resources inside each project workspace.
          </p>
        </div>
        <Link to="/app/development-activity">
          <Button variant="outline" size="sm">
            View Development Activity
          </Button>
        </Link>
      </div>

      {/* Connector Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-border pb-2">
        <Button
          size="sm"
          variant={activeTab === "github" ? "default" : "outline"}
          className="gap-1.5"
          onClick={() => setActiveTab("github")}
        >
          <GitBranch className="h-3.5 w-3.5" />
          GitHub
        </Button>
        <Button
          size="sm"
          variant={activeTab === "jira" ? "default" : "outline"}
          className="gap-1.5"
          onClick={() => setActiveTab("jira")}
        >
          <Ticket className="h-3.5 w-3.5" />
          Jira Cloud
        </Button>
        <Button
          size="sm"
          variant={activeTab === "slack" ? "default" : "outline"}
          className="gap-1.5"
          onClick={() => setActiveTab("slack")}
        >
          <MessageSquare className="h-3.5 w-3.5" />
          Slack
        </Button>
        <Button
          size="sm"
          variant={activeTab === "google-drive" ? "default" : "outline"}
          className="gap-1.5"
          onClick={() => setActiveTab("google-drive")}
        >
          <HardDrive className="h-3.5 w-3.5" />
          Google Drive
        </Button>
        <Button
          size="sm"
          variant={activeTab === "history" ? "default" : "outline"}
          onClick={() => setActiveTab("history")}
        >
          Sync History
        </Button>
      </div>

      {/* GITHUB TAB */}
      {activeTab === "github" && (
        <div className="space-y-6">
          <Card>
            <CardHeader className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2.5">
                  <GitBranch className="h-5 w-5 text-primary" />
                  <CardTitle>GitHub App Integration</CardTitle>
                  {!statusData.app_configured ? (
                    <Badge variant="warning">App Setup Required</Badge>
                  ) : installation ? (
                    <StatusBadge value={installation.status} />
                  ) : (
                    <Badge variant="secondary">Not Connected</Badge>
                  )}
                  {statusData.webhook_configured ? (
                    <Badge variant="outline" className="gap-1 text-[11px]">
                      <ShieldCheck className="h-3 w-3 text-emerald-600" />
                      Webhook Signature Active
                    </Badge>
                  ) : (
                    <Badge variant="warning" className="text-[11px]">
                      Webhook Secret Missing
                    </Badge>
                  )}
                </div>
                <CardDescription>
                  Least-privilege GitHub App connection for pull requests, reviews, commits,
                  branches, and CI check runs without cloning repositories.
                </CardDescription>
              </div>

              <div className="flex flex-wrap gap-2">
                {canManage && !installation && (
                  <Button
                    onClick={() => connectMutation.mutate()}
                    disabled={!statusData.app_configured || connectMutation.isPending}
                    className="gap-1.5"
                  >
                    <GitBranch className="h-4 w-4" />
                    {connectMutation.isPending ? "Redirecting..." : "Connect GitHub"}
                  </Button>
                )}
                {canManage && installation && (
                  <>
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => refreshMutation.mutate()}
                      disabled={refreshMutation.isPending}
                      className="gap-1.5"
                    >
                      <RefreshCw
                        className={`h-3.5 w-3.5 ${refreshMutation.isPending ? "animate-spin" : ""}`}
                      />
                      {refreshMutation.isPending ? "Refreshing..." : "Refresh Repositories"}
                    </Button>
                    <Button
                      variant="outline"
                      size="sm"
                      className="gap-1.5 text-destructive hover:text-destructive"
                      onClick={() => setDisconnectOpen(true)}
                    >
                      <Unplug className="h-3.5 w-3.5" />
                      Disconnect
                    </Button>
                  </>
                )}
              </div>
            </CardHeader>

            <CardContent className="space-y-4">
              {!statusData.app_configured && (
                <div className="rounded-md border border-amber-200 bg-amber-50/70 p-4 text-sm text-amber-900 dark:border-amber-900 dark:bg-amber-950/30 dark:text-amber-200">
                  <p className="font-semibold">
                    GitHub App credentials are not configured on the backend.
                  </p>
                  <p className="mt-1 text-xs opacity-90">
                    Set <code>GITHUB_APP_ID</code>, <code>GITHUB_APP_SLUG</code>,{" "}
                    <code>GITHUB_APP_PRIVATE_KEY</code> (or{" "}
                    <code>GITHUB_APP_PRIVATE_KEY_PATH</code>), and{" "}
                    <code>GITHUB_WEBHOOK_SECRET</code> in <code>backend/.env</code>.
                  </p>
                </div>
              )}

              {installation?.last_error && (
                <div className="rounded-md border border-red-200 bg-red-50/70 p-3.5 text-sm text-red-900 dark:border-red-900 dark:bg-red-950/30 dark:text-red-200">
                  <p className="font-semibold">Last Integration Error</p>
                  <p className="mt-0.5 text-xs">{installation.last_error}</p>
                </div>
              )}

              {installation ? (
                <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                  <div className="rounded-md border border-border p-3.5">
                    <p className="text-xs font-medium uppercase text-muted-foreground">
                      GitHub Account
                    </p>
                    <div className="mt-1.5 flex items-center gap-2">
                      {installation.account_avatar_url && (
                        <img
                          src={installation.account_avatar_url}
                          alt={installation.account_login}
                          className="h-5 w-5 rounded-full"
                        />
                      )}
                      <span className="font-semibold">{installation.account_login}</span>
                    </div>
                    <p className="mt-1 text-xs text-muted-foreground">
                      {installation.account_type} · ID #{installation.installation_id}
                    </p>
                  </div>

                  <div className="rounded-md border border-border p-3.5">
                    <p className="text-xs font-medium uppercase text-muted-foreground">
                      Repository Access
                    </p>
                    <p className="mt-1.5 text-lg font-bold">{statusData.repository_count}</p>
                    <p className="mt-0.5 text-xs text-muted-foreground">
                      Selection: {installation.repository_selection} ·{" "}
                      {statusData.mapped_project_count} project(s) mapped
                    </p>
                  </div>

                  <div className="rounded-md border border-border p-3.5">
                    <p className="text-xs font-medium uppercase text-muted-foreground">
                      Sync Status
                    </p>
                    <div className="mt-1.5">
                      {installation.last_sync_status ? (
                        <StatusBadge value={installation.last_sync_status} />
                      ) : (
                        <Badge variant="secondary">Pending</Badge>
                      )}
                    </div>
                    <p className="mt-1 text-xs text-muted-foreground">
                      Last synced:{" "}
                      {installation.last_synced_at
                        ? formatDateTime(installation.last_synced_at)
                        : "Not yet"}
                    </p>
                  </div>

                  <div className="rounded-md border border-border p-3.5">
                    <p className="text-xs font-medium uppercase text-muted-foreground">
                      Installed
                    </p>
                    <p className="mt-1.5 text-sm font-medium">
                      {formatDateTime(installation.installed_at)}
                    </p>
                    {installation.permissions && (
                      <p className="mt-1 truncate text-xs text-muted-foreground">
                        Scopes: {Object.keys(installation.permissions).slice(0, 4).join(", ")}
                      </p>
                    )}
                  </div>
                </div>
              ) : (
                <div className="flex flex-col items-start justify-between gap-3 rounded-md border border-dashed border-border p-4 sm:flex-row sm:items-center">
                  <div className="space-y-1">
                    <p className="text-sm font-medium text-foreground">
                      No GitHub App installation connected to {activeOrganization?.organization_name}
                      .
                    </p>
                    <p className="text-xs text-muted-foreground">
                      {canManage
                        ? "Click Connect GitHub to authorize least-privilege repository access for your organization."
                        : "Ask an Organization Owner or Admin to connect the GitHub App."}
                    </p>
                  </div>
                  {statusData.app_configured && (
                    <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
                      <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                      Ready to connect ({statusData.app_slug})
                    </div>
                  )}
                </div>
              )}
            </CardContent>
          </Card>

          {installation && (
            <Card>
              <CardHeader>
                <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
                  <div>
                    <CardTitle className="text-base">Accessible Repositories</CardTitle>
                    <CardDescription>
                      Select repositories and bind them to REQSORA projects for
                      synchronization.
                    </CardDescription>
                  </div>
                  <div className="flex flex-col gap-2 sm:flex-row">
                    <div className="relative w-full sm:w-56">
                      <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
                      <Input
                        placeholder="Filter repositories..."
                        className="pl-9"
                        value={repoSearch}
                        onChange={(e) => setRepoSearch(e.target.value)}
                      />
                    </div>
                    <Select
                      aria-label="Filter by mapping status"
                      value={mappedFilter}
                      onChange={(e) =>
                        setMappedFilter(e.target.value as "" | "mapped" | "unmapped")
                      }
                    >
                      <option value="">All Repositories</option>
                      <option value="mapped">Mapped Only</option>
                      <option value="unmapped">Unmapped Only</option>
                    </Select>
                  </div>
                </div>
              </CardHeader>
              <CardContent>
                {reposQuery.isLoading ? (
                  <Skeleton className="h-40 w-full" />
                ) : !reposQuery.data || reposQuery.data.length === 0 ? (
                  <div className="rounded-md border border-dashed border-border py-10 text-center text-sm text-muted-foreground">
                    No repositories match the current filter.
                  </div>
                ) : (
                  <div className="divide-y divide-border">
                    {reposQuery.data.map((repo) => (
                      <div
                        key={repo.id}
                        className="flex flex-col justify-between gap-4 py-4 first:pt-0 last:pb-0 lg:flex-row lg:items-center"
                      >
                        <div className="min-w-0 space-y-1.5">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="font-mono text-sm font-semibold text-foreground">
                              {repo.full_name}
                            </span>
                            <Badge variant="outline" className="text-[11px]">
                              {repo.is_private ? "Private" : "Public"}
                            </Badge>
                            {repo.default_branch && (
                              <Badge variant="secondary" className="font-mono text-[11px]">
                                {repo.default_branch}
                              </Badge>
                            )}
                            {repo.language && (
                              <Badge variant="outline" className="text-[11px]">
                                {repo.language}
                              </Badge>
                            )}
                            {repo.last_sync_status && <StatusBadge value={repo.last_sync_status} />}
                          </div>

                          <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted-foreground">
                            <span>
                              Last synced:{" "}
                              {repo.last_synced_at
                                ? formatDateTime(repo.last_synced_at)
                                : "Never"}
                            </span>
                            {repo.pushed_at && (
                              <span>Last push: {formatDateTime(repo.pushed_at)}</span>
                            )}
                          </div>

                          {repo.mapped_projects.length > 0 && (
                            <div className="flex flex-wrap items-center gap-2 pt-1">
                              <span className="text-xs font-medium text-muted-foreground">
                                Mapped Projects:
                              </span>
                              {repo.mapped_projects.map((mp) => (
                                <div
                                  key={mp.mapping_id}
                                  className="inline-flex items-center gap-1.5 rounded-md border border-border bg-muted/40 px-2 py-0.5 text-xs"
                                >
                                  <Link
                                    to={`/app/projects/${mp.project_id}`}
                                    className="font-medium text-primary hover:underline"
                                  >
                                    {mp.project_name}
                                  </Link>
                                  {mp.last_sync_status && (
                                    <StatusBadge value={mp.last_sync_status} />
                                  )}
                                  {canMapRepos && (
                                    <>
                                      <button
                                        type="button"
                                        title="Sync mapped project repository"
                                        disabled={syncMappingMutation.isPending}
                                        onClick={() =>
                                          syncMappingMutation.mutate({
                                            projectId: mp.project_id,
                                            repoId: repo.id,
                                          })
                                        }
                                        className="rounded p-0.5 text-muted-foreground hover:text-foreground"
                                      >
                                        <RefreshCw className="h-3 w-3" />
                                      </button>
                                      <button
                                        type="button"
                                        title="Unmap repository from project"
                                        disabled={unmapMutation.isPending}
                                        onClick={() =>
                                          unmapMutation.mutate({
                                            projectId: mp.project_id,
                                            mappingId: mp.mapping_id,
                                          })
                                        }
                                        className="rounded p-0.5 text-muted-foreground hover:text-destructive"
                                      >
                                        <Trash2 className="h-3 w-3" />
                                      </button>
                                    </>
                                  )}
                                </div>
                              ))}
                            </div>
                          )}
                        </div>

                        <div className="flex shrink-0 items-center gap-2">
                          {repo.html_url && (
                            <a
                              href={repo.html_url}
                              target="_blank"
                              rel="noreferrer"
                              className="inline-flex items-center gap-1 rounded-md border border-border px-2.5 py-1.5 text-xs font-medium hover:bg-accent"
                            >
                              GitHub
                              <ExternalLink className="h-3 w-3" />
                            </a>
                          )}
                          {canMapRepos && (
                            <Button
                              size="sm"
                              variant="outline"
                              className="gap-1.5"
                              onClick={() => {
                                setMappingRepo(repo);
                                setTargetProjectId("");
                              }}
                            >
                              <Link2 className="h-3.5 w-3.5" />
                              Map to Project
                            </Button>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>
          )}
        </div>
      )}

      {/* JIRA TAB */}
      {activeTab === "jira" && (
        <Card>
          <CardHeader className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
            <div>
              <div className="flex items-center gap-2">
                <Ticket className="h-5 w-5 text-blue-600" />
                <CardTitle>Jira Cloud Integration (OAuth 2.0)</CardTitle>
                <ConnectionStatusPill
                  tone="light"
                  status={deriveJiraConnectionState(jiraStatusQuery.data, {
                    authenticated: true,
                    isError: jiraStatusQuery.isError,
                  }).status}
                />
              </div>
              <CardDescription>
                Sync Jira projects, epics, sprints, issues, priorities, assignees, dependencies, and
                comments. Map specific Jira projects inside each REQSORA Project&apos;s
                Integrations tab.
              </CardDescription>
            </div>
            {canManage && (
              <Button
                disabled={!jiraStatusQuery.data?.configured || oauthConnectMutation.isPending}
                onClick={() => oauthConnectMutation.mutate("jira")}
              >
                Connect Jira Cloud
              </Button>
            )}
          </CardHeader>
          <CardContent className="space-y-4">
            {jiraStatusQuery.data && !jiraStatusQuery.data.configured && (
              <div className="rounded-md border border-amber-200 bg-amber-50/70 p-3.5 text-xs text-amber-900 dark:border-amber-900 dark:bg-amber-950/30 dark:text-amber-200">
                Set <code>JIRA_CLIENT_ID</code>, <code>JIRA_CLIENT_SECRET</code>, and{" "}
                <code>JIRA_WEBHOOK_SECRET</code> in <code>backend/.env</code> (see{" "}
                <code>docs/JIRA_SETUP.md</code>).
              </div>
            )}
            {(jiraStatusQuery.data?.connections ?? []).map((conn) => (
              <div
                key={conn.id}
                className="flex flex-col justify-between gap-3 rounded-md border border-border p-4 sm:flex-row sm:items-center"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-semibold">{conn.site_name}</span>
                    <StatusBadge value={conn.status} />
                  </div>
                  <p className="text-xs text-muted-foreground">
                    {conn.site_url} · Cloud ID: <code>{conn.cloud_id}</code>
                  </p>
                </div>
                {canManage && (
                  <Button
                    size="sm"
                    variant="outline"
                    className="text-destructive"
                    onClick={() =>
                      integrationsService
                        .disconnectJira(conn.id)
                        .then(() => queryClient.invalidateQueries({ queryKey: ["jira-status"] }))
                    }
                  >
                    Disconnect
                  </Button>
                )}
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      {/* SLACK TAB */}
      {activeTab === "slack" && (
        <Card>
          <CardHeader className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
            <div>
              <div className="flex items-center gap-2">
                <MessageSquare className="h-5 w-5 text-indigo-600" />
                <CardTitle>Slack Integration (OAuth v2 &amp; Events API)</CardTitle>
                <ConnectionStatusPill
                  tone="light"
                  status={deriveSlackConnectionState(slackStatusQuery.data, {
                    authenticated: true,
                    isError: slackStatusQuery.isError,
                  }).status}
                />
              </div>
              <CardDescription>
                Ingest authorized channel messages and thread replies as supporting project context.
                Slack messages never act as formal scope approvals.
              </CardDescription>
            </div>
            {canManage && (
              <Button
                disabled={!slackStatusQuery.data?.configured || oauthConnectMutation.isPending}
                onClick={() => oauthConnectMutation.mutate("slack")}
              >
                Connect Slack Workspace
              </Button>
            )}
          </CardHeader>
          <CardContent className="space-y-4">
            {slackStatusQuery.data && !slackStatusQuery.data.configured && (
              <div className="rounded-md border border-amber-200 bg-amber-50/70 p-3.5 text-xs text-amber-900 dark:border-amber-900 dark:bg-amber-950/30 dark:text-amber-200">
                Set <code>SLACK_CLIENT_ID</code>, <code>SLACK_CLIENT_SECRET</code>, and{" "}
                <code>SLACK_SIGNING_SECRET</code> in <code>backend/.env</code> (see{" "}
                <code>docs/SLACK_SETUP.md</code>).
              </div>
            )}
            {(slackStatusQuery.data?.workspaces ?? []).map((ws) => (
              <div
                key={ws.id}
                className="flex flex-col justify-between gap-3 rounded-md border border-border p-4 sm:flex-row sm:items-center"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-semibold">{ws.team_name}</span>
                    <StatusBadge value={ws.status} />
                  </div>
                  <p className="text-xs text-muted-foreground">
                    Team ID: <code>{ws.team_id}</code> · Connected {formatDateTime(ws.connected_at)}
                  </p>
                </div>
                {canManage && (
                  <Button
                    size="sm"
                    variant="outline"
                    className="text-destructive"
                    onClick={() =>
                      integrationsService
                        .disconnectSlack(ws.id)
                        .then(() => queryClient.invalidateQueries({ queryKey: ["slack-status"] }))
                    }
                  >
                    Disconnect
                  </Button>
                )}
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      {/* GOOGLE DRIVE TAB */}
      {activeTab === "google-drive" && (
        <Card>
          <CardHeader className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
            <div>
              <div className="flex items-center gap-2">
                <FolderOpen className="h-5 w-5 text-emerald-600" />
                <CardTitle>Google Drive Integration (OAuth 2.0)</CardTitle>
                <ConnectionStatusPill
                  tone="light"
                  status={deriveDriveConnectionState(driveStatusQuery.data, {
                    authenticated: true,
                    isError: driveStatusQuery.isError,
                  }).status}
                />
              </div>
              <CardDescription>
                Discover Drive folders, sync SOW/BRD/contract PDFs, DOCX, and Google Docs into the
                Document Intelligence Pipeline with SHA-256 version deduplication.
              </CardDescription>
            </div>
            {canManage && !driveStatusQuery.data?.connected && (
              <Button
                disabled={!driveStatusQuery.data?.configured || oauthConnectMutation.isPending}
                onClick={() => oauthConnectMutation.mutate("google-drive")}
              >
                Connect Google Drive
              </Button>
            )}
          </CardHeader>
          <CardContent className="space-y-4">
            {driveStatusQuery.data && !driveStatusQuery.data.configured && (
              <div className="rounded-md border border-amber-200 bg-amber-50/70 p-3.5 text-xs text-amber-900 dark:border-amber-900 dark:bg-amber-950/30 dark:text-amber-200">
                Set <code>GOOGLE_CLIENT_ID</code> and <code>GOOGLE_CLIENT_SECRET</code> in{" "}
                <code>backend/.env</code> (see <code>docs/GOOGLE_DRIVE_SETUP.md</code>).
              </div>
            )}
            {driveStatusQuery.data?.connection && (
              <div className="flex flex-col justify-between gap-3 rounded-md border border-border p-4 sm:flex-row sm:items-center">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-semibold">
                      {driveStatusQuery.data.connection.google_account_email}
                    </span>
                    <StatusBadge value={driveStatusQuery.data.connection.status} />
                  </div>
                  <p className="text-xs text-muted-foreground">
                    {driveStatusQuery.data.mapped_folder_count} folder(s) mapped ·{" "}
                    {driveStatusQuery.data.document_count} document(s) synced
                  </p>
                </div>
                {canManage && (
                  <Button
                    size="sm"
                    variant="outline"
                    className="text-destructive"
                    onClick={() =>
                      integrationsService
                        .disconnectDrive()
                        .then(() => queryClient.invalidateQueries({ queryKey: ["drive-status"] }))
                    }
                  >
                    Disconnect
                  </Button>
                )}
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {/* SYNC HISTORY TAB */}
      {activeTab === "history" && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Unified Synchronization History</CardTitle>
            <CardDescription>
              Audit log of manual and incremental sync executions across providers.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {syncLogsQuery.isLoading ? (
              <Skeleton className="h-40 w-full" />
            ) : !syncLogsQuery.data || syncLogsQuery.data.length === 0 ? (
              <p className="py-8 text-center text-sm text-muted-foreground">
                No synchronization runs recorded yet.
              </p>
            ) : (
              <div className="divide-y divide-border">
                {syncLogsQuery.data.map((log) => (
                  <div
                    key={log.id}
                    className="flex flex-col justify-between gap-2 py-3 first:pt-0 last:pb-0 sm:flex-row sm:items-center"
                  >
                    <div>
                      <div className="flex items-center gap-2">
                        <Badge variant="outline">{log.provider}</Badge>
                        <StatusBadge value={log.status} />
                        <span className="text-xs font-medium">{log.items_synced} item(s)</span>
                      </div>
                      {log.error_message && (
                        <p className="mt-0.5 text-xs text-destructive">{log.error_message}</p>
                      )}
                    </div>
                    <span className="text-xs text-muted-foreground">
                      {formatDateTime(log.started_at)}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {/* Map Repository Modal */}
      <Modal
        open={Boolean(mappingRepo)}
        onClose={() => setMappingRepo(null)}
        title="Map Repository to Project"
        description={
          mappingRepo
            ? `Bind ${mappingRepo.full_name} to a REQSORA project and run initial synchronization.`
            : undefined
        }
      >
        <div className="space-y-4">
          <div className="space-y-1.5">
            <Label htmlFor="map_project_select">Target REQSORA Project</Label>
            <Select
              id="map_project_select"
              value={targetProjectId}
              onChange={(e) => setTargetProjectId(e.target.value)}
            >
              <option value="">Select a project...</option>
              {projects
                .filter(
                  (p) =>
                    !(mappingRepo?.mapped_projects ?? []).some((mp) => mp.project_id === p.id)
                )
                .map((project) => (
                  <option key={project.id} value={project.id}>
                    {project.name}
                  </option>
                ))}
            </Select>
          </div>
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setMappingRepo(null)}>
              Cancel
            </Button>
            <Button
              disabled={!targetProjectId || mapMutation.isPending}
              onClick={() =>
                mappingRepo &&
                targetProjectId &&
                mapMutation.mutate({ projectId: targetProjectId, repoId: mappingRepo.id })
              }
            >
              {mapMutation.isPending ? "Mapping & Syncing..." : "Map & Sync"}
            </Button>
          </div>
        </div>
      </Modal>

      {/* Disconnect GitHub Modal */}
      <Modal
        open={disconnectOpen}
        onClose={() => setDisconnectOpen(false)}
        title="Disconnect GitHub App"
        description="Remove the active GitHub installation link and repository mappings for this organization."
      >
        <div className="space-y-4">
          <p className="text-sm text-muted-foreground">
            Previously synced pull requests and development events remain in project history, but
            live webhook ingestion and synchronization will stop until reconnected.
          </p>
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setDisconnectOpen(false)}>
              Cancel
            </Button>
            <Button
              variant="destructive"
              disabled={disconnectMutation.isPending}
              onClick={() => disconnectMutation.mutate()}
            >
              {disconnectMutation.isPending ? "Disconnecting..." : "Disconnect GitHub"}
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
