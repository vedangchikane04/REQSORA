import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AutomationsPage } from "@/pages/app/AutomationsPage";
import { DocumentsPage } from "@/pages/app/DocumentsPage";
import { EvidenceTraceabilityPage } from "@/pages/app/EvidenceTraceabilityPage";
import { RequirementsHubPage } from "@/pages/app/RequirementsHubPage";
import { documentService } from "@/services/documentService";
import { governanceService } from "@/services/governanceService";
import { intelligenceService } from "@/services/intelligenceService";
import { projectService } from "@/services/projectService";
import { requirementService } from "@/services/requirementService";

vi.mock("@/context/AuthContext", () => ({
  useAuth: () => ({
    activeOrganization: {
      organization_id: "org-1",
      organization_name: "Acme Corp",
      organization_slug: "acme-corp",
      role: "OWNER",
    },
  }),
}));

vi.mock("@/services/projectService", () => ({
  projectService: {
    list: vi.fn(),
  },
}));

vi.mock("@/services/requirementService", () => ({
  requirementService: {
    listByProject: vi.fn(),
    approve: vi.fn(),
    reject: vi.fn(),
  },
}));

vi.mock("@/services/documentService", () => ({
  documentService: {
    listAll: vi.fn(),
    getDetail: vi.fn(),
    upload: vi.fn(),
    retry: vi.fn(),
    remove: vi.fn(),
    searchProject: vi.fn(),
  },
}));

vi.mock("@/services/governanceService", () => ({
  governanceService: {
    listEventTypes: vi.fn(),
    listAutomationConfigs: vi.fn(),
    listAutomationEvents: vi.fn(),
    listOutboundDeliveries: vi.fn(),
    createAutomationConfig: vi.fn(),
    updateAutomationConfig: vi.fn(),
    deleteAutomationConfig: vi.fn(),
    testAutomationConfig: vi.fn(),
    retryDelivery: vi.fn(),
  },
}));

vi.mock("@/services/intelligenceService", () => ({
  intelligenceService: {
    getTraceability: vi.fn(),
    correlateEvidence: vi.fn(),
    createManualEvidence: vi.fn(),
    reviewEvidence: vi.fn(),
    analyzeRequirements: vi.fn(),
  },
}));

function wrap(ui: React.ReactElement) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>{ui}</MemoryRouter>
    </QueryClientProvider>
  );
}

describe("Core SaaS, Document, Traceability & Automation UI pages", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(projectService.list).mockResolvedValue({
      items: [
        {
          id: "proj-1",
          organization_id: "org-1",
          name: "REQSORA Platform",
          description: "Core governance",
          status: "ACTIVE",
          priority: "HIGH",
          start_date: null,
          target_date: null,
          created_by: "user-1",
          requirement_count: 2,
          verified_requirement_count: 1,
          progress_percentage: 50,
          created_at: "2026-12-01T00:00:00Z",
          updated_at: "2026-12-18T00:00:00Z",
        },
      ],
      total: 1,
      page: 1,
      page_size: 100,
      total_pages: 1,
    });
  });

  it("RequirementsHubPage displays requirements, approval state, and handles approve click", async () => {
    vi.mocked(requirementService.listByProject).mockResolvedValue({
      items: [
        {
          id: "req-1",
          project_id: "proj-1",
          organization_id: "org-1",
          requirement_code: "REQ-101",
          title: "Enforce SSO SAML login",
          description: "Enterprise authentication requirement",
          category: "Security",
          priority: "CRITICAL",
          acceptance_criteria: "SAML assertion verified",
          current_status: "IN_PROGRESS",
          confidence_score: 0.9,
          approval_status: "PENDING",
          created_at: "2026-12-01T00:00:00Z",
          updated_at: "2026-12-18T00:00:00Z",
        },
      ],
      total: 1,
      page: 1,
      page_size: 100,
      total_pages: 1,
    });
    vi.mocked(requirementService.approve).mockResolvedValue({
      id: "req-1",
      project_id: "proj-1",
      organization_id: "org-1",
      requirement_code: "REQ-101",
      title: "Enforce SSO SAML login",
      description: "Enterprise authentication requirement",
      category: "Security",
      priority: "CRITICAL",
      acceptance_criteria: "SAML assertion verified",
      current_status: "IN_PROGRESS",
      confidence_score: 0.9,
      approval_status: "APPROVED",
      created_at: "2026-12-01T00:00:00Z",
      updated_at: "2026-12-18T00:00:00Z",
    });

    wrap(<RequirementsHubPage />);

    await waitFor(() => {
      expect(screen.getByText("REQ-101")).toBeInTheDocument();
    });
    expect(screen.getByText("Enforce SSO SAML login")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /^Approve$/i }));
    await waitFor(() => {
      expect(requirementService.approve).toHaveBeenCalledWith("req-1");
    });
  });

  it("DocumentsPage renders failed processing retry action and error details cleanly", async () => {
    vi.mocked(documentService.listAll).mockResolvedValue([
      {
        id: "doc-1",
        organization_id: "org-1",
        project_id: "proj-1",
        title: "Client SOW v2.pdf",
        filename: "Client SOW v2.pdf",
        mime_type: "application/pdf",
        file_size_bytes: 20480,
        document_type: "SOW",
        source_type: "UPLOAD",
        external_file_id: null,
        external_url: null,
        classification_confidence: 0.92,
        current_version_number: 2,
        processing_status: "FAILED",
        processing_error: "Encrypted PDF cannot be parsed",
        checksum_sha256: "abc123",
        last_processed_at: null,
        created_at: "2026-12-18T00:00:00Z",
        updated_at: "2026-12-18T00:00:00Z",
      },
    ]);

    wrap(<DocumentsPage />);

    await waitFor(() => {
      expect(screen.getByText("Client SOW v2.pdf")).toBeInTheDocument();
    });
    expect(screen.getByText(/Encrypted PDF cannot be parsed/i)).toBeInTheDocument();
    expect(screen.getByTitle("Reprocess document")).toBeInTheDocument();
  });

  it("AutomationsPage renders registered webhook configs and unverified boundary notice", async () => {
    vi.mocked(governanceService.listEventTypes).mockResolvedValue([
      "HIGH_RISK_DETECTED",
      "SCOPE_DRIFT_DETECTED",
    ]);
    vi.mocked(governanceService.listAutomationConfigs).mockResolvedValue([
      {
        id: "cfg-1",
        project_id: "proj-1",
        name: "Escalate High Delivery Risk",
        description: null,
        trigger_event_type: "HIGH_RISK_DETECTED",
        n8n_base_url: "https://n8n.example.com",
        webhook_url: "https://n8n.example.com/webhook/risk-alert",
        auth_header_name: "X-Reqsora-Signature",
        has_shared_secret: true,
        enabled: true,
        timeout_seconds: 10,
        max_retries: 3,
        last_tested_at: null,
        last_test_status: null,
        last_executed_at: null,
        last_delivery_status: "PENDING",
        last_error: null,
        created_at: "2026-12-18T00:00:00Z",
      },
    ]);
    vi.mocked(governanceService.listAutomationEvents).mockResolvedValue([]);
    vi.mocked(governanceService.listOutboundDeliveries).mockResolvedValue([]);

    wrap(<AutomationsPage />);

    await waitFor(() => {
      expect(screen.getByText("Escalate High Delivery Risk")).toBeInTheDocument();
    });
    expect(
      screen.getByText(/Workflows are not marked verified until a live webhook test succeeds/i)
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /^Test$/i })).toBeInTheDocument();
  });

  it("EvidenceTraceabilityPage renders matrix coverage summary and requirement states", async () => {
    vi.mocked(intelligenceService.getTraceability).mockResolvedValue({
      project_id: "proj-1",
      total_requirements: 2,
      fully_supported_count: 1,
      partially_supported_count: 0,
      no_evidence_count: 1,
      conflicting_evidence_count: 0,
      awaiting_review_count: 0,
      rows: [
        {
          requirement_id: "req-1",
          requirement_code: "REQ-101",
          title: "SAML Authentication",
          approval_status: "APPROVED",
          current_status: "VERIFIED",
          priority: "HIGH",
          traceability_state: "FULLY_SUPPORTED",
          evidence_count: 2,
          approved_evidence_count: 2,
          documents_count: 1,
          jira_issues_count: 1,
          github_links_count: 1,
          slack_links_count: 0,
          change_requests_count: 0,
          approvals_count: 1,
          evidence_items: [],
        },
        {
          requirement_id: "req-2",
          requirement_code: "REQ-102",
          title: "PDF Export",
          approval_status: "PENDING",
          current_status: "NOT_STARTED",
          priority: "MEDIUM",
          traceability_state: "NO_EVIDENCE",
          evidence_count: 0,
          approved_evidence_count: 0,
          documents_count: 0,
          jira_issues_count: 0,
          github_links_count: 0,
          slack_links_count: 0,
          change_requests_count: 0,
          approvals_count: 0,
          evidence_items: [],
        },
      ],
    });

    wrap(<EvidenceTraceabilityPage />);

    await waitFor(() => {
      expect(screen.getByText("REQ-101")).toBeInTheDocument();
    });
    expect(screen.getByText("REQ-102")).toBeInTheDocument();
    expect(screen.getByText(/SAML Authentication/i)).toBeInTheDocument();
    expect(screen.getByText(/PDF Export/i)).toBeInTheDocument();
  });
});
