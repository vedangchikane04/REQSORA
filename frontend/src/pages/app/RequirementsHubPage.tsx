import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { ArrowRight, ClipboardList } from "lucide-react";
import { EmptyState } from "@/components/common/EmptyState";
import { StatusBadge } from "@/components/common/StatusBadge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/context/AuthContext";
import { projectService } from "@/services/projectService";
import { requirementService } from "@/services/requirementService";

export function RequirementsHubPage() {
  const { activeOrganization } = useAuth();
  const [selectedProjectId, setSelectedProjectId] = useState<string>("");

  const projectsQuery = useQuery({
    queryKey: ["projects", "selector", activeOrganization?.organization_id],
    queryFn: () => projectService.list({ page_size: 50, sort_by: "updated_at", sort_order: "desc" }),
    enabled: Boolean(activeOrganization),
  });

  useEffect(() => {
    const items = projectsQuery.data?.items ?? [];
    if (items.length > 0 && !items.some((p) => p.id === selectedProjectId)) {
      setSelectedProjectId(items[0].id);
    } else if (items.length === 0) {
      setSelectedProjectId("");
    }
  }, [projectsQuery.data, selectedProjectId]);

  const requirementsQuery = useQuery({
    queryKey: ["requirements", "hub", selectedProjectId],
    queryFn: () => requirementService.listByProject(selectedProjectId, { page_size: 50 }),
    enabled: Boolean(selectedProjectId),
  });

  if (projectsQuery.isLoading) {
    return <Skeleton className="h-64 w-full" />;
  }

  const projects = projectsQuery.data?.items ?? [];

  if (projects.length === 0) {
    return (
      <EmptyState
        icon={ClipboardList}
        title="No projects available yet"
        description="Requirements belong to projects. Create your first project to start capturing requirements and acceptance criteria."
        action={
          <Link to="/app/projects">
            <Button>Go to Projects</Button>
          </Link>
        }
      />
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Requirements</h1>
          <p className="mt-0.5 text-sm text-muted-foreground">
            Inspect requirement coverage across projects or open a project workspace to manage
            criteria.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <Select
            aria-label="Select project"
            value={selectedProjectId}
            onChange={(e) => setSelectedProjectId(e.target.value)}
            className="w-64"
          >
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </Select>
          {selectedProjectId && (
            <Link to={`/app/projects/${selectedProjectId}`}>
              <Button size="sm" className="gap-1.5">
                Open Project
                <ArrowRight className="h-4 w-4" />
              </Button>
            </Link>
          )}
        </div>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Project Requirements</CardTitle>
          <CardDescription>
            Showing recorded requirements for the selected project. Open the project workspace to
            add, edit, or delete requirements.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {requirementsQuery.isLoading ? (
            <Skeleton className="h-40 w-full" />
          ) : !requirementsQuery.data || requirementsQuery.data.items.length === 0 ? (
            <div className="rounded-md border border-dashed border-border py-10 text-center">
              <p className="text-sm text-muted-foreground">
                No requirements added to this project yet.
              </p>
              {selectedProjectId && (
                <Link to={`/app/projects/${selectedProjectId}`} className="mt-3 inline-block">
                  <Button size="sm" variant="outline">
                    Open Project to Add Requirements
                  </Button>
                </Link>
              )}
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-border text-xs uppercase text-muted-foreground">
                    <th className="pb-2.5 pr-4 font-medium">Code</th>
                    <th className="pb-2.5 pr-4 font-medium">Title</th>
                    <th className="pb-2.5 pr-4 font-medium">Category</th>
                    <th className="pb-2.5 pr-4 font-medium">Priority</th>
                    <th className="pb-2.5 font-medium">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {requirementsQuery.data.items.map((req) => (
                    <tr key={req.id}>
                      <td className="py-3 pr-4 font-mono text-xs font-semibold text-primary">
                        {req.requirement_code}
                      </td>
                      <td className="py-3 pr-4 font-medium">{req.title}</td>
                      <td className="py-3 pr-4 text-xs text-muted-foreground">
                        {req.category || "—"}
                      </td>
                      <td className="py-3 pr-4">
                        <StatusBadge value={req.priority} />
                      </td>
                      <td className="py-3">
                        <StatusBadge value={req.current_status} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
