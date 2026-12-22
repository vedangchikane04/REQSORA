import { apiClient } from "@/lib/api-client";
import type { OrgRole, Organization, OrganizationMember } from "@/types/api";

export const organizationService = {
  list: async (): Promise<Organization[]> => {
    const { data } = await apiClient.get<Organization[]>("/organizations");
    return data;
  },
  create: async (payload: { name: string; slug?: string }): Promise<Organization> => {
    const { data } = await apiClient.post<Organization>("/organizations", payload);
    return data;
  },
  get: async (organizationId: string): Promise<Organization> => {
    const { data } = await apiClient.get<Organization>(`/organizations/${organizationId}`);
    return data;
  },
  update: async (organizationId: string, payload: { name: string }): Promise<Organization> => {
    const { data } = await apiClient.patch<Organization>(`/organizations/${organizationId}`, payload);
    return data;
  },
  listMembers: async (organizationId: string): Promise<OrganizationMember[]> => {
    const { data } = await apiClient.get<OrganizationMember[]>(
      `/organizations/${organizationId}/members`
    );
    return data;
  },
  addMember: async (
    organizationId: string,
    payload: { email: string; role: OrgRole }
  ): Promise<OrganizationMember> => {
    const { data } = await apiClient.post<OrganizationMember>(
      `/organizations/${organizationId}/members`,
      payload
    );
    return data;
  },
  updateMemberRole: async (
    organizationId: string,
    memberId: string,
    role: OrgRole
  ): Promise<OrganizationMember> => {
    const { data } = await apiClient.patch<OrganizationMember>(
      `/organizations/${organizationId}/members/${memberId}`,
      { role }
    );
    return data;
  },
  removeMember: async (organizationId: string, memberId: string): Promise<void> => {
    await apiClient.delete(`/organizations/${organizationId}/members/${memberId}`);
  },
};
