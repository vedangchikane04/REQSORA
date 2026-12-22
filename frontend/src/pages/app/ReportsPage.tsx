import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, FileBarChart2, Plus } from "lucide-react";
import { toast } from "sonner";
import { EmptyState } from "@/components/common/EmptyState";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/context/AuthContext";
import { getApiErrorMessage } from "@/lib/api-client";
import { formatDateTime, formatEnumLabel } from "@/lib/utils";
import { governanceService } from "@/services/governanceService";
import { projectService } from "@/services/projectService";

const REPORT_TYPES = [
  "PROJECT_HEALTH",
  "SCOPE_DRIFT",
  "REQUIREMENT_COVERAGE",
  "EVIDENCE_COMPLETENESS",
  "DELIVERY_RISKS",
  "UNTRACKED_WORK",
  "PENDING_APPROVALS",
  "ACTIVITY_SUMMARY",
];

export function ReportsPage() {
  const { activeOrganization } = useAuth();
  const queryClient = useQueryClient();

  const [projectId, setProjectId] = useState("");
  const [reportType, setReportType] = useState("PROJECT_HEALTH");
  const [title, setTitle] = useState("");

  const role = activeOrganization?.role ?? "VIEWER";
  const canGenerate = ["OWNER", "ADMIN", "PROJECT_MANAGER", "MEMBER"].includes(role);

  const projectsQuery = useQuery({
    queryKey: ["projects-reports", activeOrganization?.organization_id],
    queryFn: () => projectService.list({ page_size: 100 }),
    enabled: Boolean(activeOrganization),
  });

  const reportsQuery = useQuery({
    queryKey: ["reports", activeOrganization?.organization_id, projectId],
    queryFn: () => governanceService.listReports(projectId || undefined),
    enabled: Boolean(activeOrganization),
  });

  const generateMutation = useMutation({
    mutationFn: () =>
      governanceService.generateReport({
        project_id: projectId || null,
        report_type: reportType,
        title: title.trim() || undefined,
      }),
    onSuccess: (rep) => {
      queryClient.invalidateQueries({ queryKey: ["reports"] });
      setTitle("");
      toast.success(`Generated "${rep.title}".`);
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Report generation failed.")),
  });

  const projects = projectsQuery.data?.items ?? [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Governance Reports</h1>
        <p className="mt-0.5 text-sm text-muted-foreground">
          Generate auditable reports directly from live PostgreSQL metrics with source references
          and PDF export.
        </p>
      </div>

      {canGenerate && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Generate New Report</CardTitle>
            <CardDescription>
              Select scope and report type to snapshot live delivery governance metrics.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                generateMutation.mutate();
              }}
              className="grid gap-3 sm:grid-cols-4"
            >
              <div className="space-y-1">
                <Label className="text-xs">Report Type</Label>
                <Select value={reportType} onChange={(e) => setReportType(e.target.value)}>
                  {REPORT_TYPES.map((rt) => (
                    <option key={rt} value={rt}>
                      {formatEnumLabel(rt)}
                    </option>
                  ))}
                </Select>
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Project Scope</Label>
                <Select value={projectId} onChange={(e) => setProjectId(e.target.value)}>
                  <option value="">Organization-Wide</option>
                  {projects.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name}
                    </option>
                  ))}
                </Select>
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Custom Title (optional)</Label>
                <Input
                  placeholder="Weekly Executive Audit"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                />
              </div>
              <div className="flex items-end">
                <Button
                  type="submit"
                  className="w-full gap-1.5"
                  disabled={generateMutation.isPending}
                >
                  <Plus className="h-4 w-4" />
                  {generateMutation.isPending ? "Generating..." : "Generate Report"}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      )}

      {reportsQuery.isLoading ? (
        <Skeleton className="h-56 w-full" />
      ) : !reportsQuery.data || reportsQuery.data.length === 0 ? (
        <EmptyState
          icon={FileBarChart2}
          title="No reports generated yet"
          description="Generate your first report above to inspect live delivery health and export a PDF."
        />
      ) : (
        <div className="space-y-4">
          {reportsQuery.data.map((rep) => (
            <Card key={rep.id}>
              <CardHeader className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant="outline">{formatEnumLabel(rep.report_type)}</Badge>
                    <span className="text-xs text-muted-foreground">
                      Generated {formatDateTime(rep.generated_at)}
                    </span>
                  </div>
                  <CardTitle className="mt-1 text-base">{rep.title}</CardTitle>
                </div>
                <Button
                  size="sm"
                  variant="outline"
                  className="gap-1.5"
                  onClick={() =>
                    void governanceService.downloadReportPdf(
                      rep.id,
                      `reqsora_${rep.report_type.toLowerCase()}.pdf`
                    )
                  }
                >
                  <Download className="h-3.5 w-3.5" />
                  Export PDF
                </Button>
              </CardHeader>
              <CardContent className="space-y-3">
                <div className="grid gap-2 sm:grid-cols-3 lg:grid-cols-5">
                  {Object.entries(rep.summary_json).map(([k, v]) => (
                    <div key={k} className="rounded border border-border p-2.5">
                      <p className="text-[11px] uppercase text-muted-foreground">
                        {formatEnumLabel(k)}
                      </p>
                      <p className="mt-0.5 text-sm font-semibold tabular-nums">{String(v)}</p>
                    </div>
                  ))}
                </div>
                {rep.source_references && rep.source_references.length > 0 && (
                  <p className="text-xs text-muted-foreground">
                    Source references ({rep.source_references.length}):{" "}
                    {rep.source_references
                      .slice(0, 5)
                      .map((r) => String(r.code || r.title || r.type))
                      .join(", ")}
                  </p>
                )}
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
