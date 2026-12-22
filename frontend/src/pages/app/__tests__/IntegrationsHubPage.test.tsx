import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { IntegrationsHubPage } from "@/pages/app/IntegrationsHubPage";
import { githubService } from "@/services/githubService";
import { projectService } from "@/services/projectService";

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

vi.mock("@/services/githubService", () => ({
  githubService: {
    getStatus: vi.fn(),
    listRepositories: vi.fn(),
    getInstallUrl: vi.fn(),
    refreshRepositories: vi.fn(),
    disconnectInstallation: vi.fn(),
    mapRepositoryToProject: vi.fn(),
    syncProjectRepositories: vi.fn(),
    unmapRepositoryFromProject: vi.fn(),
  },
}));

vi.mock("@/services/projectService", () => ({
  projectService: {
    list: vi.fn(),
  },
}));

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <IntegrationsHubPage />
      </MemoryRouter>
    </QueryClientProvider>
  );
}

describe("IntegrationsHubPage GitHub connection states", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(projectService.list).mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 100,
      total_pages: 1,
    });
  });

  it("renders setup-required state when backend GitHub App credentials are missing", async () => {
    vi.mocked(githubService.getStatus).mockResolvedValue({
      app_configured: false,
      webhook_configured: false,
      app_slug: null,
      connected: false,
      installation: null,
      repository_count: 0,
      mapped_project_count: 0,
    });

    renderPage();

    await waitFor(() => {
      expect(screen.getByText("App Setup Required")).toBeInTheDocument();
    });
    expect(
      screen.getByText("GitHub App credentials are not configured on the backend.")
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Connect GitHub/i })).toBeDisabled();
  });

  it("renders ready-to-connect state when app is configured but not installed", async () => {
    vi.mocked(githubService.getStatus).mockResolvedValue({
      app_configured: true,
      webhook_configured: true,
      app_slug: "reqsora-dev",
      connected: false,
      installation: null,
      repository_count: 0,
      mapped_project_count: 0,
    });

    renderPage();

    await waitFor(() => {
      expect(screen.getByText("Not Connected")).toBeInTheDocument();
    });
    expect(screen.getByText(/Ready to connect \(reqsora-dev\)/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Connect GitHub/i })).toBeEnabled();
  });

  it("renders connected installation details, repositories, sync status, and error alert", async () => {
    vi.mocked(githubService.getStatus).mockResolvedValue({
      app_configured: true,
      webhook_configured: true,
      app_slug: "reqsora-dev",
      connected: true,
      installation: {
        id: "inst-uuid-1",
        organization_id: "org-1",
        installation_id: 555001,
        account_login: "acme-engineering",
        account_type: "Organization",
        account_avatar_url: null,
        target_type: "Organization",
        repository_selection: "selected",
        permissions: { contents: "read", pull_requests: "read" },
        status: "ACTIVE",
        installed_by_user_id: "user-1",
        installed_at: "2026-12-17T10:00:00Z",
        last_synced_at: "2026-12-17T12:00:00Z",
        last_sync_status: "SUCCESS",
        last_error: "Temporary rate limit warning",
        created_at: "2026-12-17T10:00:00Z",
        updated_at: "2026-12-17T12:00:00Z",
      },
      repository_count: 1,
      mapped_project_count: 1,
    });

    vi.mocked(githubService.listRepositories).mockResolvedValue([
      {
        id: "repo-1",
        organization_id: "org-1",
        github_installation_id: "inst-uuid-1",
        github_repo_id: 1001,
        owner_login: "acme-engineering",
        name: "reqsora-api",
        full_name: "acme-engineering/reqsora-api",
        default_branch: "main",
        is_private: true,
        archived: false,
        html_url: "https://github.com/acme-engineering/reqsora-api",
        description: "Core backend service",
        language: "Python",
        pushed_at: "2026-12-17T11:30:00Z",
        is_active: true,
        last_synced_at: "2026-12-17T12:00:00Z",
        last_sync_status: "SUCCESS",
        last_sync_error: null,
        mapped_projects: [
          {
            mapping_id: "map-1",
            project_id: "proj-1",
            project_name: "REQSORA Core",
            sync_enabled: true,
            last_synced_at: "2026-12-17T12:00:00Z",
            last_sync_status: "SUCCESS",
            last_sync_error: null,
          },
        ],
        created_at: "2026-12-17T10:00:00Z",
        updated_at: "2026-12-17T12:00:00Z",
      },
    ]);

    renderPage();

    await waitFor(() => {
      expect(screen.getByText("acme-engineering")).toBeInTheDocument();
    });
    expect(screen.getByText(/ID #555001/i)).toBeInTheDocument();
    expect(screen.getByText("Temporary rate limit warning")).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByText("acme-engineering/reqsora-api")).toBeInTheDocument();
    });
    expect(screen.getByText("REQSORA Core")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Refresh Repositories/i })).toBeEnabled();
  });
});
