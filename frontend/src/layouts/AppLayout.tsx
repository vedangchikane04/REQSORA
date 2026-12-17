import React, { useState } from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  Building2,
  CheckSquare,
  ClipboardList,
  FileBarChart2,
  FolderKanban,
  GitBranch,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  Plus,
  Settings,
  ShieldCheck,
  SlidersHorizontal,
  Sun,
  X,
} from "lucide-react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Modal } from "@/components/ui/modal";
import { Badge } from "@/components/ui/badge";
import { useAuth } from "@/context/AuthContext";
import { useTheme } from "@/context/ThemeContext";
import { getApiErrorMessage } from "@/lib/api-client";
import { cn, formatEnumLabel } from "@/lib/utils";
import { organizationService } from "@/services/organizationService";

const SIDEBAR_ITEMS = [
  { to: "/app", label: "Overview", icon: LayoutDashboard, end: true },
  { to: "/app/projects", label: "Projects", icon: FolderKanban },
  { to: "/app/requirements", label: "Requirements", icon: ClipboardList },
  { to: "/app/scope-changes", label: "Scope Changes", icon: SlidersHorizontal },
  { to: "/app/development-activity", label: "Development Activity", icon: Activity },
  { to: "/app/risks", label: "Risks", icon: AlertTriangle },
  { to: "/app/corrective-actions", label: "Corrective Actions", icon: CheckSquare },
  { to: "/app/reports", label: "Reports", icon: FileBarChart2 },
  { to: "/app/integrations", label: "Integrations", icon: GitBranch },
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

  const sidebarContent = (
    <div className="flex h-full flex-col bg-sidebar text-sidebar-foreground">
      <div className="flex h-16 items-center justify-between border-b border-sidebar-border px-4">
        <Link to="/app" className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-md bg-blue-600/20 text-blue-400">
            <ShieldCheck className="h-4 w-4" />
          </div>
          <span className="text-sm font-bold tracking-tight text-white">DeliveryGuard</span>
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
          <span className="text-[11px] font-semibold uppercase tracking-wider text-sidebar-muted">
            Organization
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
        <div className="relative">
          <select
            aria-label="Switch active organization"
            value={activeOrganization?.organization_id ?? ""}
            onChange={(e) => switchOrganization(e.target.value)}
            className="h-9 w-full rounded-md border border-sidebar-border bg-sidebar-accent/80 px-2.5 text-xs font-medium text-white focus:outline-none focus:ring-1 focus:ring-blue-500"
          >
            {organizations.map((org) => (
              <option key={org.organization_id} value={org.organization_id}>
                {org.organization_name}
              </option>
            ))}
          </select>
        </div>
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
                "flex items-center gap-2.5 rounded-md px-3 py-2 text-sm font-medium transition-colors",
                isActive
                  ? "bg-blue-600 text-white shadow-sm"
                  : "text-sidebar-muted hover:bg-sidebar-accent hover:text-white"
              )
            }
          >
            <item.icon className="h-4 w-4 shrink-0" />
            <span className="truncate">{item.label}</span>
          </NavLink>
        ))}
      </nav>

      {/* User Profile & Sign Out */}
      <div className="border-t border-sidebar-border p-3">
        <div className="flex items-center justify-between gap-2 rounded-md bg-sidebar-accent/60 px-2.5 py-2">
          <div className="min-w-0">
            <p className="truncate text-xs font-semibold text-white">{user?.full_name}</p>
            <p className="truncate text-[11px] text-sidebar-muted">{user?.email}</p>
          </div>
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
      <aside className="hidden w-64 shrink-0 border-r border-sidebar-border lg:block">
        <div className="sticky top-0 h-screen">{sidebarContent}</div>
      </aside>

      {/* Mobile Sidebar Overlay */}
      {mobileSidebarOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-slate-950/60"
            onClick={() => setMobileSidebarOpen(false)}
          />
          <aside className="relative z-10 h-full w-64 border-r border-sidebar-border">
            {sidebarContent}
          </aside>
        </div>
      )}

      {/* Main Content Shell */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-border bg-card/95 px-4 backdrop-blur sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileSidebarOpen(true)}
              className="rounded-md p-2 text-muted-foreground hover:bg-accent lg:hidden"
              aria-label="Open navigation menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="hidden items-center gap-2 sm:flex">
              <span className="text-sm font-semibold text-foreground">
                {activeOrganization?.organization_name ?? "Workspace"}
              </span>
              <Badge variant="outline" className="text-[11px]">
                Phase 1 Foundation
              </Badge>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <Button
              variant="ghost"
              size="icon"
              onClick={toggleTheme}
              aria-label="Toggle color theme"
              title="Toggle light/dark mode"
            >
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </Button>
            <Link to="/app/projects">
              <Button size="sm" variant="outline" className="hidden sm:inline-flex">
                Projects
              </Button>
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
