import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell, CheckCheck } from "lucide-react";
import { toast } from "sonner";
import { EmptyState } from "@/components/common/EmptyState";
import { StatusBadge } from "@/components/common/StatusBadge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/context/AuthContext";
import { getApiErrorMessage } from "@/lib/api-client";
import { formatDateTime, formatEnumLabel } from "@/lib/utils";
import { governanceService } from "@/services/governanceService";

export function NotificationsPage() {
  const { activeOrganization } = useAuth();
  const queryClient = useQueryClient();
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [inAppEnabled, setInAppEnabled] = useState(true);
  const [emailEnabled, setEmailEnabled] = useState(true);

  const notificationsQuery = useQuery({
    queryKey: ["notifications", activeOrganization?.organization_id, unreadOnly],
    queryFn: () => governanceService.listNotifications(unreadOnly),
    enabled: Boolean(activeOrganization),
  });

  const prefsQuery = useQuery({
    queryKey: ["notification-prefs", activeOrganization?.organization_id],
    queryFn: () => governanceService.getNotificationPreferences(),
    enabled: Boolean(activeOrganization),
  });

  useEffect(() => {
    if (prefsQuery.data) {
      setInAppEnabled(prefsQuery.data.in_app_enabled);
      setEmailEnabled(prefsQuery.data.email_enabled);
    }
  }, [prefsQuery.data]);

  const markReadMutation = useMutation({
    mutationFn: (id: string) => governanceService.markNotificationRead(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["notifications"] });
      queryClient.invalidateQueries({ queryKey: ["notifications-badge"] });
    },
  });

  const markAllMutation = useMutation({
    mutationFn: () => governanceService.markAllNotificationsRead(),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["notifications"] });
      queryClient.invalidateQueries({ queryKey: ["notifications-badge"] });
      toast.success("All notifications marked as read.");
    },
  });

  const savePrefsMutation = useMutation({
    mutationFn: () =>
      governanceService.updateNotificationPreferences({
        in_app_enabled: inAppEnabled,
        email_enabled: emailEnabled,
        muted_event_types: prefsQuery.data?.muted_event_types ?? [],
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["notification-prefs"] });
      toast.success("Notification preferences saved.");
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Failed to update preferences.")),
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Notifications</h1>
          <p className="mt-0.5 text-sm text-muted-foreground">
            Delivery risk alerts, approval requests, and integration health updates.
          </p>
        </div>
        <div className="flex gap-2">
          <Button
            size="sm"
            variant={unreadOnly ? "default" : "outline"}
            onClick={() => setUnreadOnly((v) => !v)}
          >
            {unreadOnly ? "Showing Unread" : "Filter Unread"}
          </Button>
          <Button
            size="sm"
            variant="outline"
            className="gap-1.5"
            disabled={markAllMutation.isPending}
            onClick={() => markAllMutation.mutate()}
          >
            <CheckCheck className="h-3.5 w-3.5" />
            Mark All Read
          </Button>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-8">
          <CardHeader>
            <CardTitle className="text-base">
              Inbox ({notificationsQuery.data?.unread_count ?? 0} unread)
            </CardTitle>
          </CardHeader>
          <CardContent>
            {notificationsQuery.isLoading ? (
              <Skeleton className="h-48 w-full" />
            ) : !notificationsQuery.data || notificationsQuery.data.items.length === 0 ? (
              <EmptyState
                icon={Bell}
                title="No notifications"
                description="Notifications will appear here when high risks, change approvals, or sync alerts occur."
              />
            ) : (
              <div className="divide-y divide-border">
                {notificationsQuery.data.items.map((n) => (
                  <div
                    key={n.id}
                    className={`flex items-start justify-between gap-3 py-3 first:pt-0 last:pb-0 ${
                      n.is_read ? "opacity-75" : ""
                    }`}
                  >
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <StatusBadge value={n.severity} />
                        <Badge variant="outline" className="text-[11px]">
                          {formatEnumLabel(n.event_type)}
                        </Badge>
                        {!n.is_read && <Badge variant="info">Unread</Badge>}
                      </div>
                      <p className="text-sm font-medium">{n.title}</p>
                      <p className="text-xs text-muted-foreground">{n.message}</p>
                      <p className="text-[11px] text-muted-foreground">
                        {formatDateTime(n.created_at)} · Email: {n.email_status}
                      </p>
                    </div>
                    {!n.is_read && (
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => markReadMutation.mutate(n.id)}
                      >
                        Mark read
                      </Button>
                    )}
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        <Card className="lg:col-span-4">
          <CardHeader>
            <CardTitle className="text-base">Channel Preferences</CardTitle>
            <CardDescription>Control how REQSORA notifies your account.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <label className="flex items-center justify-between rounded border border-border p-3 text-sm">
              <span>In-app notifications</span>
              <input
                type="checkbox"
                checked={inAppEnabled}
                onChange={(e) => setInAppEnabled(e.target.checked)}
              />
            </label>
            <label className="flex items-center justify-between rounded border border-border p-3 text-sm">
              <span>Email notifications</span>
              <input
                type="checkbox"
                checked={emailEnabled}
                onChange={(e) => setEmailEnabled(e.target.checked)}
              />
            </label>
            <Button
              className="w-full"
              disabled={savePrefsMutation.isPending}
              onClick={() => savePrefsMutation.mutate()}
            >
              {savePrefsMutation.isPending ? "Saving..." : "Save Preferences"}
            </Button>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
