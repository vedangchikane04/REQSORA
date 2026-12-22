import React, { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Building2, Trash2, UserCog, UserPlus } from "lucide-react";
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
import { authService } from "@/services/authService";
import { activityService } from "@/services/dashboardService";
import { organizationService } from "@/services/organizationService";
import type { OrgRole } from "@/types/api";

export function SettingsPage() {
  const { user, activeOrganization, refreshUser } = useAuth();
  const queryClient = useQueryClient();

  const orgId = activeOrganization?.organization_id;
  const canManageOrg = ["OWNER", "ADMIN"].includes(activeOrganization?.role ?? "");

  const [orgName, setOrgName] = useState("");
  const [fullName, setFullName] = useState(user?.full_name ?? "");
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [memberEmail, setMemberEmail] = useState("");
  const [memberRole, setMemberRole] = useState<OrgRole>("MEMBER");

  useEffect(() => {
    if (user) setFullName(user.full_name);
  }, [user]);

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

  const updateProfileMutation = useMutation({
    mutationFn: () =>
      authService.updateProfile({
        full_name: fullName.trim(),
        current_password: currentPassword || undefined,
        new_password: newPassword || undefined,
      }),
    onSuccess: async () => {
      await refreshUser();
      setCurrentPassword("");
      setNewPassword("");
      toast.success("Profile updated.");
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Failed to update profile.")),
  });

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

  const updateRoleMutation = useMutation({
    mutationFn: ({ memberId, role }: { memberId: string; role: OrgRole }) =>
      organizationService.updateMemberRole(orgId!, memberId, role),
    onSuccess: (updated) => {
      queryClient.invalidateQueries({ queryKey: ["org-members", orgId] });
      toast.success(`Updated ${updated.full_name} to ${formatEnumLabel(updated.role)}.`);
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Unable to update member role.")),
  });

  const removeMemberMutation = useMutation({
    mutationFn: (memberId: string) => organizationService.removeMember(orgId!, memberId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["org-members", orgId] });
      queryClient.invalidateQueries({ queryKey: ["organization", orgId] });
      toast.success("Member removed.");
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Unable to remove member.")),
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
        <h1 className="text-2xl font-semibold tracking-tight">Settings &amp; Access Control</h1>
        <p className="mt-0.5 text-sm text-muted-foreground">
          Manage your user profile, organization workspace, RBAC members, and audit logs.
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left Column: User + Org Profile */}
        <div className="space-y-6 lg:col-span-5">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <UserCog className="h-4 w-4 text-muted-foreground" />
                User Profile &amp; Security
              </CardTitle>
              <CardDescription>{user?.email}</CardDescription>
            </CardHeader>
            <CardContent>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  updateProfileMutation.mutate();
                }}
                className="space-y-3"
              >
                <div className="space-y-1">
                  <Label htmlFor="user_full_name">Full Name</Label>
                  <Input
                    id="user_full_name"
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    required
                  />
                </div>
                <div className="grid gap-2 sm:grid-cols-2">
                  <div className="space-y-1">
                    <Label htmlFor="cur_pwd">Current Password</Label>
                    <Input
                      id="cur_pwd"
                      type="password"
                      placeholder="Optional"
                      value={currentPassword}
                      onChange={(e) => setCurrentPassword(e.target.value)}
                    />
                  </div>
                  <div className="space-y-1">
                    <Label htmlFor="new_pwd">New Password</Label>
                    <Input
                      id="new_pwd"
                      type="password"
                      placeholder="Min 8 chars"
                      value={newPassword}
                      onChange={(e) => setNewPassword(e.target.value)}
                    />
                  </div>
                </div>
                <Button type="submit" size="sm" disabled={updateProfileMutation.isPending}>
                  {updateProfileMutation.isPending ? "Saving..." : "Update Profile"}
                </Button>
              </form>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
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
                  <Button type="submit" size="sm" disabled={updateOrgMutation.isPending}>
                    {updateOrgMutation.isPending ? "Saving..." : "Save Organization"}
                  </Button>
                ) : (
                  <p className="text-xs text-muted-foreground">
                    Only organization Owners or Admins can modify organization settings.
                  </p>
                )}
              </form>
            </CardContent>
          </Card>
        </div>

        {/* Right Column: Members & RBAC */}
        <Card className="lg:col-span-7">
          <CardHeader>
            <CardTitle className="text-base">Organization Members &amp; Roles</CardTitle>
            <CardDescription>
              Role-based access control across projects, requirements, integrations, and approvals.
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
                  className="flex flex-col justify-between gap-3 py-3 first:pt-0 last:pb-0 sm:flex-row sm:items-center"
                >
                  <div>
                    <p className="text-sm font-medium">{m.full_name}</p>
                    <p className="text-xs text-muted-foreground">{m.email}</p>
                  </div>
                  <div className="flex items-center gap-2">
                    {canManageOrg ? (
                      <>
                        <Select
                          aria-label={`Role for ${m.full_name}`}
                          value={m.role}
                          onChange={(e) =>
                            updateRoleMutation.mutate({
                              memberId: m.id,
                              role: e.target.value as OrgRole,
                            })
                          }
                          className="h-8 w-36 text-xs"
                        >
                          <option value="OWNER">Owner</option>
                          <option value="ADMIN">Admin</option>
                          <option value="PROJECT_MANAGER">Project Manager</option>
                          <option value="MEMBER">Member</option>
                          <option value="VIEWER">Viewer</option>
                        </Select>
                        <Button
                          size="icon"
                          variant="ghost"
                          className="h-8 w-8 text-destructive"
                          title="Remove member"
                          onClick={() => removeMemberMutation.mutate(m.id)}
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </Button>
                      </>
                    ) : (
                      <Badge variant="outline">{formatEnumLabel(m.role)}</Badge>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Organization Audit History</CardTitle>
          <CardDescription>
            Server-recorded authentication, organization, project, requirement, integration, and
            governance events.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <ActivityList activities={activitiesQuery.data?.items ?? []} />
        </CardContent>
      </Card>
    </div>
  );
}
