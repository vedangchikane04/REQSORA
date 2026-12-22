import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Info, Play, Plus, RefreshCw, Trash2, Workflow } from "lucide-react";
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
import { useAuth } from "@/context/AuthContext";
import { getApiErrorMessage } from "@/lib/api-client";
import { formatDateTime } from "@/lib/utils";
import { governanceService } from "@/services/governanceService";
import { projectService } from "@/services/projectService";

export function AutomationsPage() {
  const { activeOrganization } = useAuth();
  const queryClient = useQueryClient();

  const [createOpen, setCreateOpen] = useState(false);
  const [name, setName] = useState("");
  const [triggerEvent, setTriggerEvent] = useState("HIGH_RISK_DETECTED");
  const [projectId, setProjectId] = useState("");
  const [n8nBaseUrl, setN8nBaseUrl] = useState("");
  const [webhookUrl, setWebhookUrl] = useState("");
  const [sharedSecret, setSharedSecret] = useState("");

  const role = activeOrganization?.role ?? "VIEWER";
  const canManage = ["OWNER", "ADMIN", "PROJECT_MANAGER"].includes(role);

  const configsQuery = useQuery({
    queryKey: ["automation-configs", activeOrganization?.organization_id],
    queryFn: () => governanceService.listAutomationConfigs(),
    enabled: Boolean(activeOrganization),
  });

  const eventTypesQuery = useQuery({
    queryKey: ["automation-event-types"],
    queryFn: () => governanceService.listEventTypes(),
    enabled: Boolean(activeOrganization),
  });

  const eventsQuery = useQuery({
    queryKey: ["automation-events", activeOrganization?.organization_id],
    queryFn: () => governanceService.listAutomationEvents(),
    enabled: Boolean(activeOrganization),
  });

  const deliveriesQuery = useQuery({
    queryKey: ["automation-deliveries", activeOrganization?.organization_id],
    queryFn: () => governanceService.listOutboundDeliveries(),
    enabled: Boolean(activeOrganization),
  });

  const projectsQuery = useQuery({
    queryKey: ["projects-auto", activeOrganization?.organization_id],
    queryFn: () => projectService.list({ page_size: 100 }),
    enabled: Boolean(activeOrganization),
  });

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ["automation-configs"] });
    queryClient.invalidateQueries({ queryKey: ["automation-events"] });
    queryClient.invalidateQueries({ queryKey: ["automation-deliveries"] });
  };

  const createMutation = useMutation({
    mutationFn: () =>
      governanceService.createAutomationConfig({
        project_id: projectId || null,
        name,
        trigger_event_type: triggerEvent,
        n8n_base_url: n8nBaseUrl || undefined,
        webhook_url: webhookUrl,
        shared_secret: sharedSecret || undefined,
        enabled: true,
      }),
    onSuccess: () => {
      invalidate();
      setCreateOpen(false);
      setName("");
      setWebhookUrl("");
      setSharedSecret("");
      toast.success("Automation webhook endpoint registered.");
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Failed to save automation.")),
  });

  const toggleMutation = useMutation({
    mutationFn: ({ id, enabled }: { id: string; enabled: boolean }) =>
      governanceService.updateAutomationConfig(id, { enabled }),
    onSuccess: () => {
      invalidate();
      toast.success("Automation state updated.");
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Update failed.")),
  });

  const testMutation = useMutation({
    mutationFn: (id: string) => governanceService.testAutomationConfig(id),
    onSuccess: (res) => {
      invalidate();
      if (res.success) {
        toast.success(`Webhook verified (HTTP ${res.http_status_code}).`);
      } else {
        toast.error(`Webhook test failed: ${res.message}`);
      }
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Test failed.")),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => governanceService.deleteAutomationConfig(id),
    onSuccess: () => {
      invalidate();
      toast.success("Automation configuration deleted.");
    },
  });

  const retryEventMutation = useMutation({
    mutationFn: (id: string) => governanceService.retryAutomationEvent(id),
    onSuccess: (ev) => {
      invalidate();
      toast.success(`Event retry status: ${ev.status}`);
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Retry failed.")),
  });

  const projects = projectsQuery.data?.items ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Automation Management (n8n)</h1>
          <p className="mt-0.5 text-sm text-muted-foreground">
            Configure outbound event webhooks, shared secrets, outbox retries, and delivery logs for
            your manually constructed n8n Cloud workflows.
          </p>
        </div>
        {canManage && (
          <Button size="sm" className="gap-1.5" onClick={() => setCreateOpen(true)}>
            <Plus className="h-3.5 w-3.5" />
            Add Webhook Mapping
          </Button>
        )}
      </div>

      <Card className="border-blue-200/80 bg-blue-50/40 dark:border-blue-900 dark:bg-blue-950/20">
        <CardContent className="flex items-start gap-3 p-4 text-xs text-muted-foreground">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-blue-600" />
          <div>
            <span className="font-semibold text-foreground">External n8n Cloud Ready: </span>
            REQSORA emits signed outbox events with idempotency keys (`X-Reqsora-Idempotency-Key`,
            `X-Reqsora-Signature`) and accepts callback updates at{" "}
            <code>POST /api/webhooks/n8n/callback</code>. Workflows are not marked verified until a
            live webhook test succeeds (`VERIFIED`).
          </div>
        </CardContent>
      </Card>

      {/* Configured Webhooks */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Configured n8n Webhook Endpoints</CardTitle>
          <CardDescription>
            Event-to-webhook mappings scoped to this organization or individual projects.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {configsQuery.isLoading ? (
            <Skeleton className="h-40 w-full" />
          ) : !configsQuery.data || configsQuery.data.length === 0 ? (
            <EmptyState
              icon={Workflow}
              title="No n8n webhook mappings configured"
              description="Register an n8n webhook URL and trigger event type to connect your manually built n8n Cloud workflows."
            />
          ) : (
            <div className="divide-y divide-border">
              {configsQuery.data.map((cfg) => (
                <div
                  key={cfg.id}
                  className="flex flex-col justify-between gap-4 py-4 first:pt-0 last:pb-0 lg:flex-row lg:items-center"
                >
                  <div className="min-w-0 space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-medium text-foreground">{cfg.name}</span>
                      <Badge variant="outline" className="font-mono text-[11px]">
                        {cfg.trigger_event_type}
                      </Badge>
                      <Badge variant={cfg.enabled ? "success" : "secondary"}>
                        {cfg.enabled ? "Enabled" : "Disabled"}
                      </Badge>
                      {cfg.last_test_status && <StatusBadge value={cfg.last_test_status} />}
                      {cfg.last_delivery_status && (
                        <StatusBadge value={cfg.last_delivery_status} />
                      )}
                    </div>
                    <p className="truncate font-mono text-xs text-muted-foreground">
                      {cfg.webhook_url}
                    </p>
                    <p className="text-xs text-muted-foreground">
                      Last executed:{" "}
                      {cfg.last_executed_at ? formatDateTime(cfg.last_executed_at) : "Never"}
                      {cfg.last_tested_at
                        ? ` · Last tested: ${formatDateTime(cfg.last_tested_at)}`
                        : ""}
                    </p>
                    {cfg.last_error && (
                      <p className="text-xs text-destructive">Failure: {cfg.last_error}</p>
                    )}
                  </div>

                  {canManage && (
                    <div className="flex shrink-0 items-center gap-2">
                      <Button
                        size="sm"
                        variant="outline"
                        className="gap-1"
                        disabled={testMutation.isPending}
                        onClick={() => testMutation.mutate(cfg.id)}
                      >
                        <Play className="h-3.5 w-3.5" />
                        Test
                      </Button>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() =>
                          toggleMutation.mutate({ id: cfg.id, enabled: !cfg.enabled })
                        }
                      >
                        {cfg.enabled ? "Disable" : "Enable"}
                      </Button>
                      <Button
                        size="icon"
                        variant="ghost"
                        className="text-destructive"
                        onClick={() => deleteMutation.mutate(cfg.id)}
                      >
                        <Trash2 className="h-4 w-4" />
                      </Button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Outbox Events & Delivery Logs */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Outbox Event Queue</CardTitle>
            <CardDescription>Events emitted by governance &amp; risk engines.</CardDescription>
          </CardHeader>
          <CardContent>
            {!eventsQuery.data || eventsQuery.data.length === 0 ? (
              <p className="py-6 text-center text-sm text-muted-foreground">
                No automation outbox events emitted yet.
              </p>
            ) : (
              <div className="divide-y divide-border">
                {eventsQuery.data.slice(0, 15).map((ev) => (
                  <div
                    key={ev.id}
                    className="flex items-center justify-between gap-3 py-2.5 first:pt-0 last:pb-0"
                  >
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-xs font-medium">{ev.event_type}</span>
                        <StatusBadge value={ev.status} />
                      </div>
                      <p className="text-xs text-muted-foreground">
                        {formatDateTime(ev.created_at)} · Retries: {ev.retry_count}
                      </p>
                      {ev.last_error && (
                        <p className="truncate text-xs text-destructive">{ev.last_error}</p>
                      )}
                    </div>
                    {canManage && ["FAILED", "RETRYING", "DEAD_LETTER"].includes(ev.status) && (
                      <Button
                        size="sm"
                        variant="outline"
                        className="gap-1"
                        onClick={() => retryEventMutation.mutate(ev.id)}
                      >
                        <RefreshCw className="h-3 w-3" />
                        Retry
                      </Button>
                    )}
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-base">Outbound Webhook Delivery History</CardTitle>
            <CardDescription>Per-attempt HTTP delivery audit log.</CardDescription>
          </CardHeader>
          <CardContent>
            {!deliveriesQuery.data || deliveriesQuery.data.length === 0 ? (
              <p className="py-6 text-center text-sm text-muted-foreground">
                No outbound webhook deliveries recorded yet.
              </p>
            ) : (
              <div className="divide-y divide-border">
                {deliveriesQuery.data.slice(0, 15).map((d) => (
                  <div
                    key={d.id}
                    className="flex items-center justify-between gap-3 py-2.5 first:pt-0 last:pb-0"
                  >
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <StatusBadge value={d.status} />
                        {d.http_status_code && (
                          <span className="font-mono text-xs">HTTP {d.http_status_code}</span>
                        )}
                      </div>
                      <p className="truncate font-mono text-xs text-muted-foreground">
                        {d.request_url}
                      </p>
                      {d.error_message && (
                        <p className="truncate text-xs text-destructive">{d.error_message}</p>
                      )}
                    </div>
                    <span className="shrink-0 text-xs text-muted-foreground">
                      {formatDateTime(d.created_at)}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Add Webhook Modal */}
      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Register n8n Webhook Endpoint"
        description="Connect a manually built n8n Cloud webhook URL to a REQSORA trigger event."
      >
        <form
          onSubmit={(e) => {
            e.preventDefault();
            createMutation.mutate();
          }}
          className="space-y-4"
        >
          <div className="space-y-1.5">
            <Label>Automation Name</Label>
            <Input
              placeholder="High Risk Slack Escalation"
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
            />
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label>Trigger Event</Label>
              <Select value={triggerEvent} onChange={(e) => setTriggerEvent(e.target.value)}>
                {(eventTypesQuery.data ?? ["HIGH_RISK_DETECTED", "SCOPE_DRIFT_DETECTED", "*"]).map(
                  (et) => (
                    <option key={et} value={et}>
                      {et}
                    </option>
                  )
                )}
              </Select>
            </div>
            <div className="space-y-1.5">
              <Label>Project Scope (optional)</Label>
              <Select value={projectId} onChange={(e) => setProjectId(e.target.value)}>
                <option value="">All Projects in Organization</option>
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </Select>
            </div>
          </div>
          <div className="space-y-1.5">
            <Label>n8n Instance Base URL (optional)</Label>
            <Input
              placeholder="https://your-workspace.app.n8n.cloud"
              value={n8nBaseUrl}
              onChange={(e) => setN8nBaseUrl(e.target.value)}
            />
          </div>
          <div className="space-y-1.5">
            <Label>Target Webhook URL</Label>
            <Input
              placeholder="https://your-workspace.app.n8n.cloud/webhook/reqsora-risk"
              value={webhookUrl}
              onChange={(e) => setWebhookUrl(e.target.value)}
              required
            />
          </div>
          <div className="space-y-1.5">
            <Label>Shared Signing Secret (optional, encrypted at rest)</Label>
            <Input
              type="password"
              placeholder="Used to sign X-Reqsora-Signature"
              value={sharedSecret}
              onChange={(e) => setSharedSecret(e.target.value)}
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setCreateOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={createMutation.isPending}>
              {createMutation.isPending ? "Saving..." : "Save Webhook Mapping"}
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
