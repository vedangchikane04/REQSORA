import { apiClient } from "@/lib/api-client";
import type {
  ProjectRiskDashboard,
  RequirementAISuggestion,
  RequirementEvidenceItem,
  RiskDetectionItem,
  ScopeDriftFinding,
  TraceabilityMatrix,
} from "@/types/api";

export const intelligenceService = {
  async analyzeRequirements(
    projectId: string,
    payload?: { requirement_id?: string; document_id?: string }
  ): Promise<RequirementAISuggestion[]> {
    const { data } = await apiClient.post<RequirementAISuggestion[]>(
      `/projects/${projectId}/intelligence/requirements/analyze`,
      payload ?? {}
    );
    return data;
  },

  async listSuggestions(projectId: string): Promise<RequirementAISuggestion[]> {
    const { data } = await apiClient.get<RequirementAISuggestion[]>(
      `/projects/${projectId}/intelligence/suggestions`
    );
    return data;
  },

  async reviewSuggestion(
    suggestionId: string,
    decision: "ACCEPTED" | "DISMISSED"
  ): Promise<RequirementAISuggestion> {
    const { data } = await apiClient.post<RequirementAISuggestion>(
      `/intelligence/suggestions/${suggestionId}/review`,
      { decision, create_requirement_if_missing: true }
    );
    return data;
  },

  async correlateEvidence(projectId: string): Promise<RequirementEvidenceItem[]> {
    const { data } = await apiClient.post<RequirementEvidenceItem[]>(
      `/projects/${projectId}/intelligence/correlate-evidence`
    );
    return data;
  },

  async createManualEvidence(
    projectId: string,
    payload: {
      requirement_id: string;
      source_type: string;
      source_identifier: string;
      source_url?: string;
      relevant_text?: string;
      summary?: string;
      evidence_status?: string;
    }
  ): Promise<RequirementEvidenceItem> {
    const { data } = await apiClient.post<RequirementEvidenceItem>(
      `/projects/${projectId}/evidence`,
      payload
    );
    return data;
  },

  async reviewEvidence(
    evidenceId: string,
    payload: { review_status: "APPROVED" | "REJECTED"; evidence_status?: string }
  ): Promise<RequirementEvidenceItem> {
    const { data } = await apiClient.post<RequirementEvidenceItem>(
      `/evidence/${evidenceId}/review`,
      payload
    );
    return data;
  },

  async getTraceability(projectId: string): Promise<TraceabilityMatrix> {
    const { data } = await apiClient.get<TraceabilityMatrix>(
      `/projects/${projectId}/traceability`
    );
    return data;
  },

  async detectScopeDrift(projectId: string): Promise<ScopeDriftFinding[]> {
    const { data } = await apiClient.post<ScopeDriftFinding[]>(
      `/projects/${projectId}/intelligence/detect-scope-drift`
    );
    return data;
  },

  async listOrgScopeDrift(): Promise<ScopeDriftFinding[]> {
    const { data } = await apiClient.get<ScopeDriftFinding[]>("/intelligence/scope-drift");
    return data;
  },

  async listProjectScopeDrift(projectId: string): Promise<ScopeDriftFinding[]> {
    const { data } = await apiClient.get<ScopeDriftFinding[]>(
      `/projects/${projectId}/scope-drift`
    );
    return data;
  },

  async reviewScopeDrift(
    findingId: string,
    reviewStatus: "CONFIRMED" | "DISMISSED"
  ): Promise<ScopeDriftFinding> {
    const { data } = await apiClient.post<ScopeDriftFinding>(
      `/scope-drift/${findingId}/review`,
      { review_status: reviewStatus }
    );
    return data;
  },

  async analyzeProjectRisks(projectId: string): Promise<ProjectRiskDashboard> {
    const { data } = await apiClient.post<ProjectRiskDashboard>(
      `/projects/${projectId}/intelligence/analyze-risks`
    );
    return data;
  },

  async getProjectRisks(projectId: string): Promise<ProjectRiskDashboard> {
    const { data } = await apiClient.get<ProjectRiskDashboard>(`/projects/${projectId}/risks`);
    return data;
  },

  async listOrgRisks(): Promise<RiskDetectionItem[]> {
    const { data } = await apiClient.get<RiskDetectionItem[]>("/intelligence/risks");
    return data;
  },

  async updateRiskStatus(
    riskId: string,
    status: "OPEN" | "MITIGATING" | "RESOLVED" | "DISMISSED"
  ): Promise<RiskDetectionItem> {
    const { data } = await apiClient.patch<RiskDetectionItem>(`/risks/${riskId}`, { status });
    return data;
  },
};
