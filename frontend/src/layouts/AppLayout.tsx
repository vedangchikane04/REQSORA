import React, { useState } from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  Bell,
  Building2,
  ClipboardList,
  FileBarChart2,
  FileText,
  FolderKanban,
  GitBranch,
  GitPullRequestDraft,
  LayoutDashboard,
  Link2,
  LogOut,
  Menu,
  Moon,
  Plus,
  Search,
  Settings,
  SlidersHorizontal,
  Sun,
  Workflow,
  X,
} from "lucide-react";
import { ReqsoraLogo } from "@/components/common/ReqsoraLogo";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Modal } from "@/components/ui/modal";
import { useAuth } from "@/context/AuthContext";
import { useTheme } from "@/context/ThemeContext";
import { getApiErrorMessage } from "@/lib/api-client";
import { cn, formatEnumLabel } from "@/lib/utils";
import { governanceService } from "@/services/governanceService";
import { organizationService } from "@/services/organizationService";
import { projectService } from "@/services/projectService";

const SIDEBAR_ITEMS = [
  { to: "/app", label: "Overview", icon: LayoutDashboard, end: true },
  { to: "/app/projects", label: "Projects", icon: FolderKanban },
  { to: "/app/requirements", label: "Requirements", icon: ClipboardList },
  { to: "/app/documents", label: "Documents", icon: FileText },
  { to: "/app/development-activity", label: "Development Activity", icon: Activity },
  { to: "/app/scope-changes", label: "Scope Intelligence", icon: SlidersHorizontal },
  { to: "/app/risks", label: "Risks", icon: AlertTriangle },
  { to: "/app/evidence", label: "Evidence", icon: Link2 },
  { to: "/app/change-requests", label: "Change Requests", icon: GitPullRequestDraft },
  { to: "/app/integrations", label: "Integrations", icon: GitBranch },
  { to: "/app/automations", label: "Automations", icon: Workflow },
  { to: "/app/reports", label: "Reports", icon: FileBarChart2 },
  { to: "/app/notifications", label: "Notifications", icon: Bell },
  { to: "/app/settings", label: "Settings", icon: Settings },
];

export function AppLayout() {
  const {
    user,
    organizations,
    activeOrganization,
    switchOrganization,
    logout,
    refreshUser,
  } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false);
  const [createOrgOpen, setCreateOrgOpen] = useState(false);
  const [newOrgName, setNewOrgName] = useState("");
  const [globalSearch, setGlobalSearch] = useState("");
  const [selectedProjectId, setSelectedProjectId] = useState("");

  const projectsQuery = useQuery({
    queryKey: ["nav-projects", activeOrganization?.organization_id],
    queryFn: () => projectService.list({ page_size: 50 }),
    enabled: Boolean(activeOrganization),
  });

  const notificationsQuery = useQuery({
    queryKey: ["notifications-badge", activeOrganization?.organization_id],
    queryFn: () => governanceService.listNotifications(true),
    enabled: Boolean(activeOrganization),
    refetchInterval: 60000,
  });

  const createOrgMutation = useMutation({
    mutationFn: (name: string) => organizationService.create({ name }),
    onSuccess: async (org) => {
      await refreshUser();
      switchOrganization(org.id);
      queryClient.invalidateQueries();
      toast.success(`Organization "${org.name}" created.`);
      setNewOrgName("");
      setCreateOrgOpen(false);
    },
    onError: (err) => {
      toast.error(getApiErrorMessage(err, "Failed to create organization."));
    },
  });

  const handleCreateOrg = (e: React.FormEvent) => {
    e.preventDefault();
    if (newOrgName.trim().length < 2) {
      toast.error("Organization name must be at least 2 characters.");
      return;
    }
    createOrgMutation.mutate(newOrgName.trim());
  };

  const handleLogout = async () => {
    await logout();
    toast.success("Signed out.");
    navigate("/login", { replace: true });
  };

  const handleProjectJump = (projectId: string) => {
    setSelectedProjectId(projectId);
    if (projectId) {
      navigate(`/app/projects/${projectId}`);
    }
  };

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const q = globalSearch.trim();
    if (!q) return;
    navigate(`/app/projects?search=${encodeURIComponent(q)}`);
  };

  const unreadCount = notificationsQuery.data?.unread_count ?? 0;

  const sidebarContent = (
    <div className="flex h-full flex-col bg-sidebar text-sidebar-foreground">
      <div className="flex h-14 items-center justify-between border-b border-sidebar-border px-4">
        <Link to="/app" className="flex items-center">
          <ReqsoraLogo variant="sidebar" markClassName="h-7 w-7" textClassName="text-sm text-white" />
        </Link>
        <button
          type="button"
          className="rounded p-1 text-sidebar-muted hover:text-white lg:hidden"
          onClick={() => setMobileSidebarOpen(false)}
          aria-label="Close sidebar"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      {/* Organization Switcher */}
      <div className="border-b border-sidebar-border p-3">
        <div className="mb-1.5 flex items-center justify-between px-1">
          <span className="text-[10px] font-semibold uppercase tracking-wider text-sidebar-muted">
            Workspace
          </span>
          <button
            type="button"
            onClick={() => setCreateOrgOpen(true)}
            className="inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-[11px] font-medium text-blue-400 hover:bg-sidebar-accent"
          >
            <Plus className="h-3 w-3" />
            New
          </button>
        </div>
        <select
          aria-label="Switch active organization"
          value={activeOrganization?.organization_id ?? ""}
          onChange={(e) => {
            setSelectedProjectId("");
            switchOrganization(e.target.value);
          }}
          className="h-8 w-full rounded-md border border-sidebar-border bg-sidebar-accent/80 px-2.5 text-xs font-medium text-white focus:outline-none focus:ring-1 focus:ring-blue-500"
        >
          {organizations.map((org) => (
            <option key={org.organization_id} value={org.organization_id}>
              {org.organization_name}
            </option>
          ))}
        </select>
        {activeOrganization && (
          <div className="mt-1.5 flex items-center justify-between px-1 text-[11px] text-sidebar-muted">
            <span className="flex items-center gap-1 truncate">
              <Building2 className="h-3 w-3 shrink-0" />
              {activeOrganization.organization_slug}
            </span>
            <span className="rounded bg-sidebar-accent px-1.5 py-0.5 font-mono text-[10px] text-slate-300">
              {formatEnumLabel(activeOrganization.role)}
            </span>
          </div>
        )}
      </div>

      {/* Primary Nav */}
      <nav className="flex-1 space-y-0.5 overflow-y-auto px-2.5 py-3">
        {SIDEBAR_ITEMS.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.end}
            onClick={() => setMobileSidebarOpen(false)}
            className={({ isActive }) =>
              cn(
                "flex items-center justify-between gap-2.5 rounded-md px-2.5 py-1.5 text-[13px] font-medium transition-colors",
                isActive
                  ? "bg-blue-600 text-white shadow-sm"
                  : "text-sidebar-muted hover:bg-sidebar-accent hover:text-white"
              )
            }
          >
            <span className="flex min-w-0 items-center gap-2.5">
              <item.icon className="h-4 w-4 shrink-0" />
              <span className="truncate">{item.label}</span>
            </span>
            {item.to === "/app/notifications" && unreadCount > 0 && (
              <span className="rounded-full bg-blue-500 px-1.5 py-0.5 text-[10px] font-semibold text-white">
                {unreadCount}
              </span>
            )}
          </NavLink>
        ))}
      </nav>

      {/* User Profile & Sign Out */}
      <div className="border-t border-sidebar-border p-3">
        <div className="flex items-center justify-between gap-2 rounded-md bg-sidebar-accent/60 px-2.5 py-2">
          <Link to="/app/settings" className="min-w-0 flex-1">
            <p className="truncate text-xs font-semibold text-white">{user?.full_name}</p>
            <p className="truncate text-[11px] text-sidebar-muted">{user?.email}</p>
          </Link>
          <button
            type="button"
            onClick={handleLogout}
            title="Sign out"
            className="rounded p-1.5 text-sidebar-muted hover:bg-sidebar-accent hover:text-white"
          >
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-background text-foreground">
      {/* Desktop Sidebar */}
      <aside className="hidden w-60 shrink-0 border-r border-sidebar-border lg:block">
        <div className="sticky top-0 h-screen">{sidebarContent}</div>
      </aside>

      {/* Mobile Sidebar Overlay */}
      {mobileSidebarOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-slate-950/60"
            onClick={() => setMobileSidebarOpen(false)}
          />
          <aside className="relative z-10 h-full w-60 border-r border-sidebar-border">
            {sidebarContent}
          </aside>
        </div>
      )}

      {/* Main Content Shell */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between gap-3 border-b border-border bg-card/95 px-4 backdrop-blur sm:px-6">
          <div className="flex min-w-0 flex-1 items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileSidebarOpen(true)}
              className="rounded-md p-1.5 text-muted-foreground hover:bg-accent lg:hidden"
              aria-label="Open navigation menu"
            >
              <Menu className="h-5 w-5" />
            </button>

            {/* Project Selector */}
            <div className="hidden sm:block sm:w-52">
              <select
                aria-label="Quick project selector"
                value={selectedProjectId}
                onChange={(e) => handleProjectJump(e.target.value)}
                className="h-8 w-full rounded-md border border-input bg-background px-2.5 text-xs font-medium text-foreground focus:outline-none focus:ring-1 focus:ring-ring"
              >
                <option value="">Jump to project...</option>
                {(projectsQuery.data?.items ?? []).map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </select>
            </div>

            {/* Search */}
            <form onSubmit={handleSearchSubmit} className="relative hidden max-w-xs flex-1 md:block">
              <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-muted-foreground" />
              <Input
                value={globalSearch}
                onChange={(e) => setGlobalSearch(e.target.value)}
                placeholder="Search projects..."
                className="h-8 pl-8 text-xs"
              />
            </form>
          </div>

          <div className="flex items-center gap-1.5">
            <Link
              to="/app/notifications"
              className="relative rounded-md p-2 text-muted-foreground hover:bg-accent hover:text-foreground"
              aria-label="Notifications"
              title="Notifications"
            >
              <Bell className="h-4 w-4" />
              {unreadCount > 0 && (
                <span className="absolute right-1 top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-blue-600 px-1 text-[10px] font-bold text-white">
                  {unreadCount > 9 ? "9+" : unreadCount}
                </span>
              )}
            </Link>
            <Button
              variant="ghost"
              size="icon"
              onClick={toggleTheme}
              aria-label="Toggle color theme"
              title="Toggle light/dark mode"
            >
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </Button>
            <Link
              to="/app/settings"
              className="hidden items-center gap-2 rounded-md border border-border px-2.5 py-1 text-xs font-medium hover:bg-accent sm:inline-flex"
            >
              <span className="max-w-[120px] truncate">{user?.full_name}</span>
            </Link>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8">
          <div className="mx-auto max-w-7xl">
            <Outlet />
          </div>
        </main>
      </div>

      {/* Create Organization Modal */}
      <Modal
        open={createOrgOpen}
        onClose={() => setCreateOrgOpen(false)}
        title="Create Organization"
        description="Provision a separate tenant-isolated workspace for another team or client unit."
      >
        <form onSubmit={handleCreateOrg} className="space-y-4">
          <div className="space-y-1.5">
            <Label htmlFor="new_org_name">Organization Name</Label>
            <Input
              id="new_org_name"
              placeholder="Northwind Digital Delivery"
              value={newOrgName}
              onChange={(e) => setNewOrgName(e.target.value)}
              required
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setCreateOrgOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={createOrgMutation.isPending}>
              {createOrgMutation.isPending ? "Creating..." : "Create Organization"}
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
