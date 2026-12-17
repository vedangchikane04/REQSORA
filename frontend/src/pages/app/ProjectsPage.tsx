import { useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  FolderKanban,
  Pencil,
  Plus,
  Search,
  Trash2,
} from "lucide-react";
import { toast } from "sonner";
import { EmptyState } from "@/components/common/EmptyState";
import { StatusBadge } from "@/components/common/StatusBadge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Modal } from "@/components/ui/modal";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/context/AuthContext";
import { ProjectFormModal } from "@/features/projects/ProjectFormModal";
import { getApiErrorMessage } from "@/lib/api-client";
import { formatDate } from "@/lib/utils";
import { projectService, type ProjectPayload } from "@/services/projectService";
import type { Project, ProjectPriority, ProjectStatus } from "@/types/api";

export function ProjectsPage() {
  const { activeOrganization } = useAuth();
  const queryClient = useQueryClient();

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<ProjectStatus | "">("");
  const [priorityFilter, setPriorityFilter] = useState<ProjectPriority | "">("");
  const [sortBy, setSortBy] = useState("updated_at");
  const [sortOrder, setSortOrder] = useState<"asc" | "desc">("desc");
  const [page, setPage] = useState(1);

  const [formOpen, setFormOpen] = useState(false);
  const [editingProject, setEditingProject] = useState<Project | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<Project | null>(null);

  const role = activeOrganization?.role ?? "VIEWER";
  const canManageProjects = ["OWNER", "ADMIN", "PROJECT_MANAGER"].includes(role);
  const canDeleteProjects = ["OWNER", "ADMIN"].includes(role);

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: [
      "projects",
      activeOrganization?.organization_id,
      search,
      statusFilter,
      priorityFilter,
      sortBy,
      sortOrder,
      page,
    ],
    queryFn: () =>
      projectService.list({
        search,
        status: statusFilter,
        priority: priorityFilter,
        sort_by: sortBy,
        sort_order: sortOrder,
        page,
        page_size: 12,
      }),
    enabled: Boolean(activeOrganization),
  });

  const createMutation = useMutation({
    mutationFn: (payload: ProjectPayload) => projectService.create(payload),
    onSuccess: (created) => {
      queryClient.invalidateQueries({ queryKey: ["projects"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      toast.success(`Project "${created.name}" created.`);
      setFormOpen(false);
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Failed to create project.")),
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: ProjectPayload }) =>
      projectService.update(id, payload),
    onSuccess: (updated) => {
      queryClient.invalidateQueries({ queryKey: ["projects"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      toast.success(`Project "${updated.name}" updated.`);
      setEditingProject(null);
      setFormOpen(false);
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Failed to update project.")),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => projectService.remove(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["projects"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      toast.success("Project deleted.");
      setDeleteTarget(null);
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Failed to delete project.")),
  });

  const handleSaveProject = async (payload: ProjectPayload) => {
    if (editingProject) {
      await updateMutation.mutateAsync({ id: editingProject.id, payload });
    } else {
      await createMutation.mutateAsync(payload);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Projects</h1>
          <p className="mt-0.5 text-sm text-muted-foreground">
            Manage delivery initiatives, timelines, and requirement progress.
          </p>
        </div>
        {canManageProjects && (
          <Button
            onClick={() => {
              setEditingProject(null);
              setFormOpen(true);
            }}
            className="gap-1.5"
          >
            <Plus className="h-4 w-4" />
            New Project
          </Button>
        )}
      </div>

      {/* Filters & Search */}
      <Card>
        <CardContent className="grid gap-3 p-4 sm:grid-cols-2 lg:grid-cols-5">
          <div className="relative lg:col-span-2">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
            <Input
              placeholder="Search projects by name or description..."
              className="pl-9"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
            />
          </div>

          <Select
            aria-label="Filter by status"
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value as ProjectStatus | "");
              setPage(1);
            }}
          >
            <option value="">All Statuses</option>
            <option value="PLANNING">Planning</option>
            <option value="ACTIVE">Active</option>
            <option value="ON_HOLD">On Hold</option>
            <option value="COMPLETED">Completed</option>
            <option value="CANCELLED">Cancelled</option>
          </Select>

          <Select
            aria-label="Filter by priority"
            value={priorityFilter}
            onChange={(e) => {
              setPriorityFilter(e.target.value as ProjectPriority | "");
              setPage(1);
            }}
          >
            <option value="">All Priorities</option>
            <option value="LOW">Low</option>
            <option value="MEDIUM">Medium</option>
            <option value="HIGH">High</option>
            <option value="CRITICAL">Critical</option>
          </Select>

          <div className="flex gap-2">
            <Select
              aria-label="Sort projects"
              value={`${sortBy}:${sortOrder}`}
              onChange={(e) => {
                const [field, ord] = e.target.value.split(":");
                setSortBy(field);
                setSortOrder(ord as "asc" | "desc");
              }}
            >
              <option value="updated_at:desc">Recently Updated</option>
              <option value="created_at:desc">Newest First</option>
              <option value="name:asc">Name (A-Z)</option>
              <option value="target_date:asc">Target Date</option>
            </Select>
          </div>
        </CardContent>
      </Card>

      {/* Content */}
      {isLoading ? (
        <div className="space-y-3">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-16 w-full" />
          ))}
        </div>
      ) : isError ? (
        <EmptyState
          icon={FolderKanban}
          title="Could not load projects"
          description="There was a problem communicating with the DeliveryGuard API."
          action={<Button onClick={() => void refetch()}>Retry</Button>}
        />
      ) : !data || data.items.length === 0 ? (
        <EmptyState
          icon={FolderKanban}
          title="No projects found"
          description={
            search || statusFilter || priorityFilter
              ? "Try adjusting your search or filter criteria."
              : "Create your first project to begin tracking requirements and delivery progress."
          }
          action={
            canManageProjects ? (
              <Button
                onClick={() => {
                  setEditingProject(null);
                  setFormOpen(true);
                }}
              >
                Create Project
              </Button>
            ) : undefined
          }
        />
      ) : (
        <Card>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-border bg-muted/40 text-xs uppercase text-muted-foreground">
                  <th className="px-5 py-3 font-medium">Project</th>
                  <th className="px-4 py-3 font-medium">Status</th>
                  <th className="px-4 py-3 font-medium">Priority</th>
                  <th className="px-4 py-3 font-medium">Requirements</th>
                  <th className="px-4 py-3 font-medium">Timeline</th>
                  <th className="px-5 py-3 text-right font-medium">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {data.items.map((project) => (
                  <tr key={project.id} className="hover:bg-muted/30">
                    <td className="px-5 py-3.5">
                      <Link
                        to={`/app/projects/${project.id}`}
                        className="font-semibold text-foreground hover:text-primary hover:underline"
                      >
                        {project.name}
                      </Link>
                      {project.description && (
                        <p className="mt-0.5 line-clamp-1 max-w-md text-xs text-muted-foreground">
                          {project.description}
                        </p>
                      )}
                    </td>
                    <td className="px-4 py-3.5">
                      <StatusBadge value={project.status} />
                    </td>
                    <td className="px-4 py-3.5">
                      <StatusBadge value={project.priority} />
                    </td>
                    <td className="px-4 py-3.5">
                      <div className="flex items-center gap-2">
                        <div className="h-1.5 w-16 overflow-hidden rounded-full bg-secondary">
                          <div
                            className="h-full bg-primary"
                            style={{ width: `${project.progress_percentage}%` }}
                          />
                        </div>
                        <span className="text-xs text-muted-foreground">
                          {project.verified_requirement_count}/{project.requirement_count} verified
                        </span>
                      </div>
                    </td>
                    <td className="px-4 py-3.5 text-xs text-muted-foreground">
                      {formatDate(project.start_date)} → {formatDate(project.target_date)}
                    </td>
                    <td className="px-5 py-3.5 text-right">
                      <div className="inline-flex items-center gap-1">
                        {canManageProjects && (
                          <Button
                            variant="ghost"
                            size="icon"
                            title="Edit project"
                            onClick={() => {
                              setEditingProject(project);
                              setFormOpen(true);
                            }}
                          >
                            <Pencil className="h-4 w-4" />
                          </Button>
                        )}
                        {canDeleteProjects && (
                          <Button
                            variant="ghost"
                            size="icon"
                            title="Delete project"
                            className="text-destructive hover:text-destructive"
                            onClick={() => setDeleteTarget(project)}
                          >
                            <Trash2 className="h-4 w-4" />
                          </Button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {data.total_pages > 1 && (
            <div className="flex items-center justify-between border-t border-border px-5 py-3 text-xs text-muted-foreground">
              <span>
                Page {data.page} of {data.total_pages} ({data.total} total)
              </span>
              <div className="flex gap-2">
                <Button
                  size="sm"
                  variant="outline"
                  disabled={page <= 1}
                  onClick={() => setPage((p) => p - 1)}
                >
                  Previous
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  disabled={page >= data.total_pages}
                  onClick={() => setPage((p) => p + 1)}
                >
                  Next
                </Button>
              </div>
            </div>
          )}
        </Card>
      )}

      {/* Create / Edit Modal */}
      <ProjectFormModal
        open={formOpen}
        onClose={() => {
          setFormOpen(false);
          setEditingProject(null);
        }}
        initialProject={editingProject}
        onSubmit={handleSaveProject}
        isSubmitting={createMutation.isPending || updateMutation.isPending}
      />

      {/* Delete Confirmation Modal */}
      <Modal
        open={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        title="Delete Project"
        description="This action permanently deletes the project and all associated requirements."
      >
        <div className="space-y-4">
          <p className="text-sm text-foreground">
            Are you sure you want to delete{" "}
            <span className="font-semibold">{deleteTarget?.name}</span>?
          </p>
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setDeleteTarget(null)}>
              Cancel
            </Button>
            <Button
              variant="destructive"
              disabled={deleteMutation.isPending}
              onClick={() => deleteTarget && deleteMutation.mutate(deleteTarget.id)}
            >
              {deleteMutation.isPending ? "Deleting..." : "Delete Project"}
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
