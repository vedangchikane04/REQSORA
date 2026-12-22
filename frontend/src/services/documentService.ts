import { apiClient } from "@/lib/api-client";
import type { DocumentDetail, DocumentItem, DocumentSearchResponse } from "@/types/api";

export const documentService = {
  async listAll(params?: {
    project_id?: string;
    document_type?: string;
    processing_status?: string;
    search?: string;
  }): Promise<DocumentItem[]> {
    const cleaned = Object.fromEntries(
      Object.entries(params ?? {}).filter(([, v]) => v !== "" && v !== undefined && v !== null)
    );
    const { data } = await apiClient.get<DocumentItem[]>("/documents", { params: cleaned });
    return data;
  },

  async listByProject(projectId: string): Promise<DocumentItem[]> {
    const { data } = await apiClient.get<DocumentItem[]>(`/projects/${projectId}/documents`);
    return data;
  },

  async upload(
    projectId: string,
    file: File,
    options?: { title?: string; document_type?: string }
  ): Promise<DocumentDetail> {
    const form = new FormData();
    form.append("file", file);
    if (options?.title) form.append("title", options.title);
    if (options?.document_type) form.append("document_type", options.document_type);
    const { data } = await apiClient.post<DocumentDetail>(
      `/projects/${projectId}/documents/upload`,
      form,
      { headers: { "Content-Type": "multipart/form-data" }, timeout: 60000 }
    );
    return data;
  },

  async getDetail(documentId: string): Promise<DocumentDetail> {
    const { data } = await apiClient.get<DocumentDetail>(`/documents/${documentId}`);
    return data;
  },

  async retry(documentId: string): Promise<DocumentDetail> {
    const { data } = await apiClient.post<DocumentDetail>(`/documents/${documentId}/retry`);
    return data;
  },

  async remove(documentId: string): Promise<void> {
    await apiClient.delete(`/documents/${documentId}`);
  },

  async searchProject(projectId: string, query: string, topK = 6): Promise<DocumentSearchResponse> {
    const { data } = await apiClient.post<DocumentSearchResponse>(
      `/projects/${projectId}/documents/search`,
      { query, top_k: topK }
    );
    return data;
  },
};
