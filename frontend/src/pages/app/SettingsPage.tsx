import React, { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Building2, UserPlus } from "lucide-react";
import { toast } from "sonner";
import { ActivityList } from "@/components/common/ActivityList";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/context/AuthContext";
import { getApiErrorMessage } from "@/lib/api-client";
import { formatDate, formatEnumLabel } from "@/lib/utils";
import { activityService } from "@/services/dashboardService";
import { organizationService } from "@/services/organizationService";
import type { OrgRole } from "@/types/api";

export function SettingsPage() {
  const { activeOrganization, refreshUser } = useAuth();
  const queryClient = useQueryClient();

  const orgId = activeOrganization?.organization_id;
  const canManageOrg = ["OWNER", "ADMIN"].includes(activeOrganization?.role ?? "");

  const [orgName, setOrgName] = useState("");
  const [memberEmail, setMemberEmail] = useState("");
  const [memberRole, setMemberRole] = useState<OrgRole>("MEMBER");

  const orgQuery = useQuery({
    queryKey: ["organization", orgId],
    queryFn: () => organizationService.get(orgId!),
    enabled: Boolean(orgId),
  });

  const membersQuery = useQuery({
    queryKey: ["org-members", orgId],
    queryFn: () => organizationService.listMembers(orgId!),
    enabled: Boolean(orgId),
  });

  const activitiesQuery = useQuery({
    queryKey: ["org-activities", orgId],
    queryFn: () => activityService.listByOrganization(orgId!, 1, 20),
    enabled: Boolean(orgId),
  });

  useEffect(() => {
    if (orgQuery.data) {
      setOrgName(orgQuery.data.name);
    }
  }, [orgQuery.data]);

  const updateOrgMutation = useMutation({
    mutationFn: (name: string) => organizationService.update(orgId!, { name }),
    onSuccess: async () => {
      await refreshUser();
      queryClient.invalidateQueries({ queryKey: ["organization", orgId] });
      queryClient.invalidateQueries({ queryKey: ["org-activities", orgId] });
      toast.success("Organization settings updated.");
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Failed to update organization.")),
  });

  const addMemberMutation = useMutation({
    mutationFn: (payload: { email: string; role: OrgRole }) =>
      organizationService.addMember(orgId!, payload),
    onSuccess: (member) => {
      queryClient.invalidateQueries({ queryKey: ["org-members", orgId] });
      queryClient.invalidateQueries({ queryKey: ["organization", orgId] });
      queryClient.invalidateQueries({ queryKey: ["org-activities", orgId] });
      toast.success(`Added ${member.full_name} (${formatEnumLabel(member.role)}).`);
      setMemberEmail("");
      setMemberRole("MEMBER");
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Unable to add member.")),
  });

  const handleUpdateOrg = (e: React.FormEvent) => {
    e.preventDefault();
    if (orgName.trim().length < 2) {
      toast.error("Organization name must be at least 2 characters.");
      return;
    }
    updateOrgMutation.mutate(orgName.trim());
  };

  const handleAddMember = (e: React.FormEvent) => {
    e.preventDefault();
    if (!memberEmail.trim()) {
      toast.error("Enter a registered user email.");
      return;
    }
    addMemberMutation.mutate({ email: memberEmail.trim(), role: memberRole });
  };

  if (orgQuery.isLoading) {
    return <Skeleton className="h-64 w-full" />;
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Organization Settings</h1>
        <p className="mt-0.5 text-sm text-muted-foreground">
          Manage workspace profile, member permissions, and organization audit logs.
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Org Details */}
        <Card className="lg:col-span-5">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Building2 className="h-4 w-4 text-muted-foreground" />
              Organization Profile
            </CardTitle>
            <CardDescription>
              Slug: <span className="font-mono">{orgQuery.data?.slug}</span> · Created{" "}
              {formatDate(orgQuery.data?.created_at)}
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleUpdateOrg} className="space-y-4">
              <div className="space-y-1.5">
                <Label htmlFor="settings_org_name">Organization Name</Label>
                <Input
                  id="settings_org_name"
                  value={orgName}
                  onChange={(e) => setOrgName(e.target.value)}
                  disabled={!canManageOrg}
                />
              </div>
              {canManageOrg ? (
                <Button type="submit" disabled={updateOrgMutation.isPending}>
                  {updateOrgMutation.isPending ? "Saving..." : "Save Changes"}
                </Button>
              ) : (
                <p className="text-xs text-muted-foreground">
                  Only organization Owners or Admins can modify organization settings.
                </p>
              )}
            </form>
          </CardContent>
        </Card>

        {/* Members */}
        <Card className="lg:col-span-7">
          <CardHeader>
            <CardTitle>Organization Members</CardTitle>
            <CardDescription>
              Role-based access control across projects and requirements.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-5">
            {canManageOrg && (
              <form
                onSubmit={handleAddMember}
                className="grid gap-3 rounded-md border border-border bg-muted/30 p-3 sm:grid-cols-12"
              >
                <div className="sm:col-span-6">
                  <Input
                    type="email"
                    placeholder="Registered user email..."
                    value={memberEmail}
                    onChange={(e) => setMemberEmail(e.target.value)}
                    required
                  />
                </div>
                <div className="sm:col-span-3">
                  <Select
                    aria-label="Member role"
                    value={memberRole}
                    onChange={(e) => setMemberRole(e.target.value as OrgRole)}
                  >
                    <option value="ADMIN">Admin</option>
                    <option value="PROJECT_MANAGER">Project Manager</option>
                    <option value="MEMBER">Member</option>
                    <option value="VIEWER">Viewer</option>
                  </Select>
                </div>
                <div className="sm:col-span-3">
                  <Button
                    type="submit"
                    className="w-full gap-1.5"
                    disabled={addMemberMutation.isPending}
                  >
                    <UserPlus className="h-4 w-4" />
                    Add
                  </Button>
                </div>
              </form>
            )}

            <div className="divide-y divide-border">
              {(membersQuery.data ?? []).map((m) => (
                <div
                  key={m.id}
                  className="flex items-center justify-between gap-4 py-3 first:pt-0 last:pb-0"
                >
                  <div>
                    <p className="text-sm font-medium">{m.full_name}</p>
                    <p className="text-xs text-muted-foreground">{m.email}</p>
                  </div>
                  <div className="flex items-center gap-3">
                    <Badge variant="outline">{formatEnumLabel(m.role)}</Badge>
                    <span className="hidden text-xs text-muted-foreground sm:inline">
                      Joined {formatDate(m.created_at)}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Org Audit Trail */}
      <Card>
        <CardHeader>
          <CardTitle>Organization Audit History</CardTitle>
          <CardDescription>
            Server-recorded authentication, organization, project, and requirement events.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <ActivityList activities={activitiesQuery.data?.items ?? []} />
        </CardContent>
      </Card>
    </div>
  );
}
