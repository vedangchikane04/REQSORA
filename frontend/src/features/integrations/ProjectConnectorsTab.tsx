import { useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FolderOpen, MessageSquare, RefreshCw, Ticket, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { ProjectGitHubTab } from "@/features/github/ProjectGitHubTab";
import { StatusBadge } from "@/components/common/StatusBadge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Select } from "@/components/ui/select";
import { useAuth } from "@/context/AuthContext";
import { getApiErrorMessage } from "@/lib/api-client";
import { formatDateTime } from "@/lib/utils";
import { integrationsService } from "@/services/integrationsService";

export function ProjectConnectorsTab({ projectId }: { projectId: string }) {
  const { activeOrganization } = useAuth();
  const queryClient = useQueryClient();
  const role = activeOrganization?.role ?? "VIEWER";
  const canSync = ["OWNER", "ADMIN", "PROJECT_MANAGER"].includes(role);

  const [selectedJiraConn, setSelectedJiraConn] = useState("");
  const [selectedJiraProjKey, setSelectedJiraProjKey] = useState("");
  const [selectedSlackWs, setSelectedSlackWs] = useState("");
  const [selectedSlackChan, setSelectedSlackChan] = useState("");
  const [selectedDriveFolder, setSelectedDriveFolder] = useState("");

  const jiraOverview = useQuery({
    queryKey: ["project-jira", projectId],
    queryFn: () => integrationsService.getProjectJiraOverview(projectId),
  });
  const jiraConnId = selectedJiraConn || jiraOverview.data?.connections[0]?.id || "";
  const jiraProjectsQuery = useQuery({
    queryKey: ["jira-remote-projects", jiraConnId],
    queryFn: () => integrationsService.discoverJiraProjects(jiraConnId),
    enabled: Boolean(jiraConnId && jiraOverview.data?.connected),
  });

  const slackOverview = useQuery({
    queryKey: ["project-slack", projectId],
    queryFn: () => integrationsService.getProjectSlackOverview(projectId),
  });
  const slackWsId = selectedSlackWs || slackOverview.data?.workspaces[0]?.id || "";
  const slackChannelsQuery = useQuery({
    queryKey: ["slack-remote-channels", slackWsId],
    queryFn: () => integrationsService.discoverSlackChannels(slackWsId),
    enabled: Boolean(slackWsId && slackOverview.data?.connected),
  });

  const driveOverview = useQuery({
    queryKey: ["project-drive", projectId],
    queryFn: () => integrationsService.getProjectDriveOverview(projectId),
  });
  const driveFoldersQuery = useQuery({
    queryKey: ["drive-remote-folders", activeOrganization?.organization_id],
    queryFn: () => integrationsService.listDriveFolders(),
    enabled: Boolean(driveOverview.data?.connected),
  });

  const mapJiraMut = useMutation({
    mutationFn: () => {
      const proj = (jiraProjectsQuery.data ?? []).find((p) => p.key === selectedJiraProjKey);
      if (!proj || !jiraConnId) throw new Error("Select a Jira project.");
      return integrationsService.mapJiraProject(projectId, {
        jira_connection_id: jiraConnId,
        jira_project_key: proj.key,
        jira_project_name: proj.name,
        jira_project_id: proj.id,
      });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["project-jira", projectId] });
      setSelectedJiraProjKey("");
      toast.success("Jira project mapped & synced.");
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Failed to map Jira project.")),
  });

  const mapSlackMut = useMutation({
    mutationFn: () => {
      const ch = (slackChannelsQuery.data ?? []).find((c) => c.id === selectedSlackChan);
      if (!ch || !slackWsId) throw new Error("Select a Slack channel.");
      return integrationsService.mapSlackChannel(projectId, {
        slack_workspace_id: slackWsId,
        channel_id: ch.id,
        channel_name: ch.name,
        is_private: ch.is_private,
      });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["project-slack", projectId] });
      setSelectedSlackChan("");
      toast.success("Slack channel mapped & synced.");
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Failed to map Slack channel.")),
  });

  const mapDriveMut = useMutation({
    mutationFn: () => {
      const folder = (driveFoldersQuery.data ?? []).find((f) => f.id === selectedDriveFolder);
      if (!folder) throw new Error("Select a Drive folder.");
      return integrationsService.mapDriveFolder(projectId, {
        drive_folder_id: folder.id,
        folder_name: folder.name,
      });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["project-drive", projectId] });
      queryClient.invalidateQueries({ queryKey: ["documents"] });
      setSelectedDriveFolder("");
      toast.success("Google Drive folder mapped & synced.");
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Failed to map Drive folder.")),
  });

  return (
    <div className="space-y-8">
      {/* GitHub */}
      <ProjectGitHubTab projectId={projectId} />

      {/* Jira */}
      <Card>
        <CardHeader className="flex flex-col justify-between gap-2 sm:flex-row sm:items-center">
          <div>
            <CardTitle className="flex items-center gap-2 text-base">
              <Ticket className="h-4 w-4 text-blue-600" />
              Jira Project Bindings
            </CardTitle>
            <CardDescription>
              {jiraOverview.data?.issue_count ?? 0} issue(s) synced to this project.
            </CardDescription>
          </div>
          {!jiraOverview.data?.connected && (
            <Link to="/app/integrations?tab=jira">
              <Button size="sm" variant="outline">
                Connect Jira
              </Button>
            </Link>
          )}
        </CardHeader>
        <CardContent className="space-y-4">
          {jiraOverview.data?.connected && canSync && (
            <div className="flex flex-col gap-2 sm:flex-row">
              {jiraOverview.data.connections.length > 1 && (
                <Select
                  value={jiraConnId}
                  onChange={(e) => setSelectedJiraConn(e.target.value)}
                  className="sm:w-48"
                >
                  {jiraOverview.data.connections.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.site_name}
                    </option>
                  ))}
                </Select>
              )}
              <Select
                value={selectedJiraProjKey}
                onChange={(e) => setSelectedJiraProjKey(e.target.value)}
                className="flex-1"
              >
                <option value="">Select Jira project to map...</option>
                {(jiraProjectsQuery.data ?? []).map((p) => (
                  <option key={p.key} value={p.key}>
                    [{p.key}] {p.name}
                  </option>
                ))}
              </Select>
              <Button
                size="sm"
                disabled={!selectedJiraProjKey || mapJiraMut.isPending}
                onClick={() => mapJiraMut.mutate()}
              >
                Map &amp; Sync Jira
              </Button>
            </div>
          )}

          {(jiraOverview.data?.mappings ?? []).map((m) => (
            <div
              key={m.id}
              className="flex items-center justify-between gap-3 rounded-md border border-border p-3"
            >
              <div>
                <div className="flex items-center gap-2">
                  <Badge variant="outline" className="font-mono">
                    {m.jira_project_key}
                  </Badge>
                  <span className="text-sm font-medium">{m.jira_project_name}</span>
                  {m.last_sync_status && <StatusBadge value={m.last_sync_status} />}
                </div>
                <p className="mt-0.5 text-xs text-muted-foreground">
                  Last synced: {m.last_synced_at ? formatDateTime(m.last_synced_at) : "Never"}
                </p>
              </div>
              {canSync && (
                <div className="flex gap-1.5">
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() =>
                      integrationsService.syncJiraProject(projectId, m.id).then(() => {
                        queryClient.invalidateQueries({ queryKey: ["project-jira", projectId] });
                        toast.success("Jira sync completed.");
                      })
                    }
                  >
                    <RefreshCw className="h-3.5 w-3.5" />
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    className="text-destructive"
                    onClick={() =>
                      integrationsService.unmapJiraProject(projectId, m.id).then(() => {
                        queryClient.invalidateQueries({ queryKey: ["project-jira", projectId] });
                      })
                    }
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </Button>
                </div>
              )}
            </div>
          ))}
        </CardContent>
      </Card>

      {/* Slack */}
      <Card>
        <CardHeader className="flex flex-col justify-between gap-2 sm:flex-row sm:items-center">
          <div>
            <CardTitle className="flex items-center gap-2 text-base">
              <MessageSquare className="h-4 w-4 text-indigo-600" />
              Slack Channel Bindings
            </CardTitle>
            <CardDescription>
              {slackOverview.data?.message_count ?? 0} message(s) ingested as supporting context.
            </CardDescription>
          </div>
          {!slackOverview.data?.connected && (
            <Link to="/app/integrations?tab=slack">
              <Button size="sm" variant="outline">
                Connect Slack
              </Button>
            </Link>
          )}
        </CardHeader>
        <CardContent className="space-y-4">
          {slackOverview.data?.connected && canSync && (
            <div className="flex flex-col gap-2 sm:flex-row">
              {slackOverview.data.workspaces.length > 1 && (
                <Select
                  value={slackWsId}
                  onChange={(e) => setSelectedSlackWs(e.target.value)}
                  className="sm:w-48"
                >
                  {slackOverview.data.workspaces.map((w) => (
                    <option key={w.id} value={w.id}>
                      {w.team_name}
                    </option>
                  ))}
                </Select>
              )}
              <Select
                value={selectedSlackChan}
                onChange={(e) => setSelectedSlackChan(e.target.value)}
                className="flex-1"
              >
                <option value="">Select authorized Slack channel...</option>
                {(slackChannelsQuery.data ?? []).map((c) => (
                  <option key={c.id} value={c.id}>
                    #{c.name} {c.is_private ? "(Private)" : ""}
                  </option>
                ))}
              </Select>
              <Button
                size="sm"
                disabled={!selectedSlackChan || mapSlackMut.isPending}
                onClick={() => mapSlackMut.mutate()}
              >
                Map &amp; Sync Channel
              </Button>
            </div>
          )}

          {(slackOverview.data?.mappings ?? []).map((m) => (
            <div
              key={m.id}
              className="flex items-center justify-between gap-3 rounded-md border border-border p-3"
            >
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-mono text-sm font-medium">#{m.channel_name}</span>
                  {m.last_sync_status && <StatusBadge value={m.last_sync_status} />}
                </div>
                <p className="mt-0.5 text-xs text-muted-foreground">
                  Last synced: {m.last_synced_at ? formatDateTime(m.last_synced_at) : "Never"}
                </p>
              </div>
              {canSync && (
                <div className="flex gap-1.5">
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() =>
                      integrationsService.syncSlackProject(projectId, m.id).then(() => {
                        queryClient.invalidateQueries({ queryKey: ["project-slack", projectId] });
                        toast.success("Slack channel synced.");
                      })
                    }
                  >
                    <RefreshCw className="h-3.5 w-3.5" />
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    className="text-destructive"
                    onClick={() =>
                      integrationsService.unmapSlackChannel(projectId, m.id).then(() => {
                        queryClient.invalidateQueries({ queryKey: ["project-slack", projectId] });
                      })
                    }
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </Button>
                </div>
              )}
            </div>
          ))}
        </CardContent>
      </Card>

      {/* Google Drive */}
      <Card>
        <CardHeader className="flex flex-col justify-between gap-2 sm:flex-row sm:items-center">
          <div>
            <CardTitle className="flex items-center gap-2 text-base">
              <FolderOpen className="h-4 w-4 text-emerald-600" />
              Google Drive Folder Bindings
            </CardTitle>
            <CardDescription>
              {driveOverview.data?.document_count ?? 0} Drive document(s) synced to this project.
            </CardDescription>
          </div>
          {!driveOverview.data?.connected && (
            <Link to="/app/integrations?tab=google-drive">
              <Button size="sm" variant="outline">
                Connect Google Drive
              </Button>
            </Link>
          )}
        </CardHeader>
        <CardContent className="space-y-4">
          {driveOverview.data?.connected && canSync && (
            <div className="flex flex-col gap-2 sm:flex-row">
              <Select
                value={selectedDriveFolder}
                onChange={(e) => setSelectedDriveFolder(e.target.value)}
                className="flex-1"
              >
                <option value="">Select Google Drive folder...</option>
                {(driveFoldersQuery.data ?? []).map((f) => (
                  <option key={f.id} value={f.id}>
                    {f.name}
                  </option>
                ))}
              </Select>
              <Button
                size="sm"
                disabled={!selectedDriveFolder || mapDriveMut.isPending}
                onClick={() => mapDriveMut.mutate()}
              >
                Map &amp; Sync Folder
              </Button>
            </div>
          )}

          {(driveOverview.data?.mappings ?? []).map((m) => (
            <div
              key={m.id}
              className="flex items-center justify-between gap-3 rounded-md border border-border p-3"
            >
              <div>
                <div className="flex items-center gap-2">
                  <span className="text-sm font-medium">{m.folder_name}</span>
                  {m.last_sync_status && <StatusBadge value={m.last_sync_status} />}
                </div>
                <p className="mt-0.5 text-xs text-muted-foreground">
                  Last synced: {m.last_synced_at ? formatDateTime(m.last_synced_at) : "Never"}
                </p>
              </div>
              {canSync && (
                <div className="flex gap-1.5">
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() =>
                      integrationsService.syncDriveProject(projectId, m.id).then(() => {
                        queryClient.invalidateQueries({ queryKey: ["project-drive", projectId] });
                        queryClient.invalidateQueries({ queryKey: ["documents"] });
                        toast.success("Google Drive folder synced.");
                      })
                    }
                  >
                    <RefreshCw className="h-3.5 w-3.5" />
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    className="text-destructive"
                    onClick={() =>
                      integrationsService.unmapDriveFolder(projectId, m.id).then(() => {
                        queryClient.invalidateQueries({ queryKey: ["project-drive", projectId] });
                      })
                    }
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </Button>
                </div>
              )}
            </div>
          ))}
        </CardContent>
      </Card>
    </div>
  );
}
