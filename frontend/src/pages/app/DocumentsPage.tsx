import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Eye,
  FileText,
  RefreshCw,
  Search,
  Sparkles,
  Trash2,
  Upload,
} from "lucide-react";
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
import { formatDateTime, formatEnumLabel } from "@/lib/utils";
import { documentService } from "@/services/documentService";
import { intelligenceService } from "@/services/intelligenceService";
import { projectService } from "@/services/projectService";

const DOC_TYPES = [
  "OTHER",
  "SOW",
  "CONTRACT",
  "BRD",
  "SRS",
  "FUNCTIONAL_SPEC",
  "TECH_SPEC",
  "CHANGE_REQUEST",
  "MEETING_MINUTES",
  "PROJECT_PLAN",
  "ACCEPTANCE_CRITERIA",
  "DELIVERY_REPORT",
];

export function DocumentsPage() {
  const { activeOrganization } = useAuth();
  const queryClient = useQueryClient();

  const [selectedProjectId, setSelectedProjectId] = useState("");
  const [docTypeFilter, setDocTypeFilter] = useState("");
  const [search, setSearch] = useState("");
  const [uploadOpen, setUploadOpen] = useState(false);
  const [uploadProjectId, setUploadProjectId] = useState("");
  const [uploadTitle, setUploadTitle] = useState("");
  const [uploadType, setUploadType] = useState("OTHER");
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [inspectDocId, setInspectDocId] = useState<string | null>(null);

  const [vectorQuery, setVectorQuery] = useState("");
  const [vectorProjectId, setVectorProjectId] = useState("");

  const role = activeOrganization?.role ?? "VIEWER";
  const canUpload = ["OWNER", "ADMIN", "PROJECT_MANAGER", "MEMBER"].includes(role);
  const canDelete = ["OWNER", "ADMIN", "PROJECT_MANAGER"].includes(role);

  const projectsQuery = useQuery({
    queryKey: ["projects-list-docs", activeOrganization?.organization_id],
    queryFn: () => projectService.list({ page_size: 100 }),
    enabled: Boolean(activeOrganization),
  });

  const docsQuery = useQuery({
    queryKey: ["documents", activeOrganization?.organization_id, selectedProjectId, docTypeFilter, search],
    queryFn: () =>
      documentService.listAll({
        project_id: selectedProjectId || undefined,
        document_type: docTypeFilter || undefined,
        search: search || undefined,
      }),
    enabled: Boolean(activeOrganization),
  });

  const detailQuery = useQuery({
    queryKey: ["document-detail", inspectDocId],
    queryFn: () => documentService.getDetail(inspectDocId!),
    enabled: Boolean(inspectDocId),
  });

  const uploadMutation = useMutation({
    mutationFn: () => {
      if (!uploadProjectId || !uploadFile) throw new Error("Project and file required.");
      return documentService.upload(uploadProjectId, uploadFile, {
        title: uploadTitle || undefined,
        document_type: uploadType,
      });
    },
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ["documents"] });
      setUploadOpen(false);
      setUploadTitle("");
      setUploadFile(null);
      if (res.document.processing_status === "FAILED") {
        toast.error(`Uploaded, but processing failed: ${res.document.processing_error}`);
      } else {
        toast.success(
          `Processed "${res.document.title}" (${res.chunks.length} chunks indexed).`
        );
      }
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Document upload failed.")),
  });

  const retryMutation = useMutation({
    mutationFn: (docId: string) => documentService.retry(docId),
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ["documents"] });
      queryClient.invalidateQueries({ queryKey: ["document-detail", res.document.id] });
      toast.success(`Retry status: ${res.document.processing_status}`);
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Retry failed.")),
  });

  const deleteMutation = useMutation({
    mutationFn: (docId: string) => documentService.remove(docId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["documents"] });
      setInspectDocId(null);
      toast.success("Document deleted.");
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Failed to delete document.")),
  });

  const extractReqsMutation = useMutation({
    mutationFn: ({ projectId, documentId }: { projectId: string; documentId: string }) =>
      intelligenceService.analyzeRequirements(projectId, { document_id: documentId }),
    onSuccess: (items) => {
      queryClient.invalidateQueries({ queryKey: ["ai-suggestions"] });
      toast.success(
        `Extracted ${items.length} reviewable requirement suggestion(s). Review them in Scope Intelligence.`
      );
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "AI extraction failed.")),
  });

  const searchMutation = useMutation({
    mutationFn: () => {
      const pid = vectorProjectId || selectedProjectId || projectsQuery.data?.items[0]?.id;
      if (!pid) throw new Error("Select a project to search.");
      return documentService.searchProject(pid, vectorQuery);
    },
    onError: (err) => toast.error(getApiErrorMessage(err, "Search failed.")),
  });

  const projects = projectsQuery.data?.items ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Document Library</h1>
          <p className="mt-0.5 text-sm text-muted-foreground">
            Upload or sync SOWs, BRDs, contracts, and specifications into the chunking and vector
            retrieval pipeline.
          </p>
        </div>
        {canUpload && (
          <Button
            onClick={() => {
              setUploadProjectId(selectedProjectId || projects[0]?.id || "");
              setUploadOpen(true);
            }}
            className="gap-1.5"
          >
            <Upload className="h-4 w-4" />
            Upload Document
          </Button>
        )}
      </div>

      {/* Filters */}
      <Card>
        <CardContent className="grid gap-3 p-4 sm:grid-cols-3">
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
            <Input
              placeholder="Search title or filename..."
              className="pl-9"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <Select
            aria-label="Filter by project"
            value={selectedProjectId}
            onChange={(e) => setSelectedProjectId(e.target.value)}
          >
            <option value="">All Projects</option>
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </Select>
          <Select
            aria-label="Filter by document type"
            value={docTypeFilter}
            onChange={(e) => setDocTypeFilter(e.target.value)}
          >
            <option value="">All Document Types</option>
            {DOC_TYPES.map((dt) => (
              <option key={dt} value={dt}>
                {formatEnumLabel(dt)}
              </option>
            ))}
          </Select>
        </CardContent>
      </Card>

      {/* Semantic Retrieval Box */}
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base">Semantic Document Retrieval</CardTitle>
          <CardDescription>
            Query indexed document chunks across page and section references using vector + lexical
            retrieval.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (vectorQuery.trim().length >= 2) searchMutation.mutate();
            }}
            className="flex flex-col gap-2 sm:flex-row"
          >
            <div className="sm:w-52">
              <Select
                aria-label="Search project scope"
                value={vectorProjectId || selectedProjectId || projects[0]?.id || ""}
                onChange={(e) => setVectorProjectId(e.target.value)}
              >
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </Select>
            </div>
            <Input
              placeholder="Ask or search (e.g., SLA uptime penalty, authentication acceptance criteria)..."
              value={vectorQuery}
              onChange={(e) => setVectorQuery(e.target.value)}
              className="flex-1"
            />
            <Button type="submit" disabled={searchMutation.isPending || vectorQuery.trim().length < 2}>
              {searchMutation.isPending ? "Searching..." : "Retrieve Chunks"}
            </Button>
          </form>

          {searchMutation.data && (
            <div className="space-y-2 rounded-md border border-border bg-muted/20 p-3">
              <div className="flex items-center justify-between text-xs text-muted-foreground">
                <span>
                  {searchMutation.data.hits.length} matching chunk(s) · Backend:{" "}
                  <code>{searchMutation.data.retrieval_backend}</code> · Embeddings:{" "}
                  <code>{searchMutation.data.embedding_provider}</code>
                </span>
              </div>
              {searchMutation.data.hits.length === 0 ? (
                <p className="text-sm text-muted-foreground">No matching document chunks found.</p>
              ) : (
                <div className="space-y-2">
                  {searchMutation.data.hits.map((hit) => (
                    <div key={hit.chunk_id} className="rounded border border-border bg-card p-3 text-sm">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <span className="font-medium">{hit.document_title}</span>
                          <Badge variant="outline" className="text-[11px]">
                            {formatEnumLabel(hit.document_type)}
                          </Badge>
                          {hit.page_number && (
                            <Badge variant="secondary" className="text-[11px]">
                              Page {hit.page_number}
                            </Badge>
                          )}
                          {hit.section_title && (
                            <span className="text-xs text-muted-foreground">{hit.section_title}</span>
                          )}
                        </div>
                        <span className="font-mono text-xs text-muted-foreground">
                          score {hit.score}
                        </span>
                      </div>
                      <p className="mt-1.5 whitespace-pre-wrap text-xs text-muted-foreground">
                        {hit.content}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Documents Table */}
      {docsQuery.isLoading ? (
        <Skeleton className="h-64 w-full" />
      ) : !docsQuery.data || docsQuery.data.length === 0 ? (
        <EmptyState
          icon={FileText}
          title="No documents ingested yet"
          description="Upload PDF, DOCX, TXT, MD, CSV, or XLSX project documents or connect Google Drive folders."
        />
      ) : (
        <Card>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-border bg-muted/40 text-xs uppercase text-muted-foreground">
                  <th className="px-4 py-3 font-medium">Document</th>
                  <th className="px-4 py-3 font-medium">Type</th>
                  <th className="px-4 py-3 font-medium">Source</th>
                  <th className="px-4 py-3 font-medium">Version</th>
                  <th className="px-4 py-3 font-medium">Status</th>
                  <th className="px-4 py-3 text-right font-medium">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {docsQuery.data.map((doc) => (
                  <tr key={doc.id} className="hover:bg-muted/30">
                    <td className="px-4 py-3">
                      <p className="font-medium text-foreground">{doc.title}</p>
                      <p className="text-xs text-muted-foreground">
                        {doc.filename} · {(doc.file_size_bytes / 1024).toFixed(1)} KB
                      </p>
                      {doc.processing_error && (
                        <p className="mt-0.5 text-xs text-destructive">{doc.processing_error}</p>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <Badge variant="outline">{formatEnumLabel(doc.document_type)}</Badge>
                    </td>
                    <td className="px-4 py-3 text-xs text-muted-foreground">
                      {formatEnumLabel(doc.source_type)}
                    </td>
                    <td className="px-4 py-3 font-mono text-xs">v{doc.current_version_number}</td>
                    <td className="px-4 py-3">
                      <StatusBadge value={doc.processing_status} />
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-1">
                        <Button
                          size="icon"
                          variant="ghost"
                          title="Inspect versions & chunks"
                          onClick={() => setInspectDocId(doc.id)}
                        >
                          <Eye className="h-4 w-4" />
                        </Button>
                        {doc.processing_status === "COMPLETED" && (
                          <Button
                            size="icon"
                            variant="ghost"
                            title="Extract AI requirement suggestions"
                            disabled={extractReqsMutation.isPending}
                            onClick={() =>
                              extractReqsMutation.mutate({
                                projectId: doc.project_id,
                                documentId: doc.id,
                              })
                            }
                          >
                            <Sparkles className="h-4 w-4 text-blue-600" />
                          </Button>
                        )}
                        {canUpload && (
                          <Button
                            size="icon"
                            variant="ghost"
                            title="Reprocess document"
                            onClick={() => retryMutation.mutate(doc.id)}
                          >
                            <RefreshCw className="h-4 w-4" />
                          </Button>
                        )}
                        {canDelete && (
                          <Button
                            size="icon"
                            variant="ghost"
                            className="text-destructive hover:text-destructive"
                            title="Delete document"
                            onClick={() => deleteMutation.mutate(doc.id)}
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
        </Card>
      )}

      {/* Upload Modal */}
      <Modal
        open={uploadOpen}
        onClose={() => setUploadOpen(false)}
        title="Upload & Process Document"
        description="Supported formats: PDF, DOCX, TXT, MD, CSV, XLSX."
      >
        <form
          onSubmit={(e) => {
            e.preventDefault();
            uploadMutation.mutate();
          }}
          className="space-y-4"
        >
          <div className="space-y-1.5">
            <Label>Target Project</Label>
            <Select
              value={uploadProjectId}
              onChange={(e) => setUploadProjectId(e.target.value)}
              required
            >
              <option value="">Select project...</option>
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label>Document Title (optional)</Label>
            <Input
              placeholder="e.g. Phase 2 Statement of Work"
              value={uploadTitle}
              onChange={(e) => setUploadTitle(e.target.value)}
            />
          </div>
          <div className="space-y-1.5">
            <Label>Document Classification</Label>
            <Select value={uploadType} onChange={(e) => setUploadType(e.target.value)}>
              {DOC_TYPES.map((dt) => (
                <option key={dt} value={dt}>
                  {formatEnumLabel(dt)}
                </option>
              ))}
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label>File</Label>
            <Input
              type="file"
              accept=".pdf,.docx,.txt,.md,.csv,.xlsx"
              onChange={(e) => setUploadFile(e.target.files?.[0] ?? null)}
              required
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setUploadOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={uploadMutation.isPending || !uploadFile || !uploadProjectId}>
              {uploadMutation.isPending ? "Ingesting & Indexing..." : "Upload & Process"}
            </Button>
          </div>
        </form>
      </Modal>

      {/* Detail Modal */}
      <Modal
        open={Boolean(inspectDocId)}
        onClose={() => setInspectDocId(null)}
        title={detailQuery.data?.document.title ?? "Document Details"}
        maxWidthClass="max-w-2xl"
      >
        {detailQuery.isLoading || !detailQuery.data ? (
          <Skeleton className="h-40 w-full" />
        ) : (
          <div className="space-y-4 text-sm">
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge value={detailQuery.data.document.processing_status} />
              <Badge variant="outline">
                {formatEnumLabel(detailQuery.data.document.document_type)}
              </Badge>
              <Badge variant="secondary">v{detailQuery.data.document.current_version_number}</Badge>
              <span className="text-xs text-muted-foreground">
                {detailQuery.data.chunks.length} chunk(s)
              </span>
            </div>

            <div>
              <p className="mb-1.5 text-xs font-semibold uppercase text-muted-foreground">
                Processing Jobs
              </p>
              <div className="space-y-1.5">
                {detailQuery.data.jobs.map((j) => (
                  <div
                    key={j.id}
                    className="flex items-center justify-between rounded border border-border px-3 py-1.5 text-xs"
                  >
                    <span>
                      Attempt #{j.attempt_count} · {formatDateTime(j.started_at)}
                    </span>
                    <StatusBadge value={j.status} />
                  </div>
                ))}
              </div>
            </div>

            <div>
              <p className="mb-1.5 text-xs font-semibold uppercase text-muted-foreground">
                Extracted Chunks Preview
              </p>
              <div className="max-h-64 space-y-2 overflow-y-auto pr-1">
                {detailQuery.data.chunks.map((c) => (
                  <div key={c.id} className="rounded border border-border bg-muted/20 p-2.5 text-xs">
                    <div className="mb-1 flex items-center justify-between text-muted-foreground">
                      <span>
                        Chunk #{c.chunk_index + 1}
                        {c.page_number ? ` · Page ${c.page_number}` : ""}
                        {c.section_title ? ` · ${c.section_title}` : ""}
                      </span>
                      <span>{c.embedding_provider}</span>
                    </div>
                    <p className="whitespace-pre-wrap text-foreground">{c.content}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
