import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { IntegrationsPage } from "@/pages/public/IntegrationsPage";
import { LandingPage } from "@/pages/public/LandingPage";
import { githubService } from "@/services/githubService";
import { integrationsService } from "@/services/integrationsService";

const authState = {
  isAuthenticated: false,
  activeOrganization: null as null | {
    organization_id: string;
    organization_name: string;
    organization_slug: string;
    role: string;
  },
};

vi.mock("@/context/AuthContext", () => ({
  useAuth: () => authState,
}));

vi.mock("@/services/githubService", () => ({
  githubService: {
    getStatus: vi.fn(),
    getInstallUrl: vi.fn(),
  },
}));

vi.mock("@/services/integrationsService", () => ({
  integrationsService: {
    getJiraStatus: vi.fn(),
    getSlackStatus: vi.fn(),
    getDriveStatus: vi.fn(),
    getOAuthUrl: vi.fn(),
  },
}));

function renderWithRouter(ui: React.ReactElement) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>{ui}</MemoryRouter>
    </QueryClientProvider>
  );
}

describe("Premium SaaS Landing & Integrations Showcase", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    authState.isAuthenticated = false;
    authState.activeOrganization = null;
  });

  it("renders redesigned Hero, interactive Feature Showcase, and interactive Scope Drift Demo", () => {
    renderWithRouter(<LandingPage />);

    // Hero
    expect(
      screen.getByRole("heading", {
        name: /Your entire delivery ecosystem\. One intelligence layer\./i,
      })
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Get Started/i })).toBeInTheDocument();
    expect(
      screen.getAllByRole("button", { name: /Explore the Platform/i }).length
    ).toBeGreaterThanOrEqual(1);
    expect(screen.getByText(/Interactive Preview · Sample Data/i)).toBeInTheDocument();

    // Switch Feature Showcase tabs
    fireEvent.click(screen.getByRole("tab", { name: /Requirement Traceability/i }));
    expect(
      screen.getByText(/Every requirement linked from contract clause to passing CI\./i)
    ).toBeInTheDocument();
    expect(screen.getByText(/SAML 2\.0 Authentication/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: /Change Management/i }));
    expect(
      screen.getByText(/Structured change control with advisory impact analysis\./i)
    ).toBeInTheDocument();

    // Interactive Scope Drift Demo
    expect(screen.getByText(/Pending Human Review/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Confirm Scope Drift & Draft CR/i }));
    expect(screen.getByText(/Confirmed Drift → CR-042 Drafted/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Reset Demo/i }));
    expect(screen.getByText(/Pending Human Review/i)).toBeInTheDocument();

    // Final Closing CTA
    expect(
      screen.getByRole("heading", { name: /Stay in control of what your team delivers\./i })
    ).toBeInTheDocument();
  });

  it("never shows Implemented (Code Ready) or fake Connected statuses on IntegrationsPage", () => {
    renderWithRouter(<IntegrationsPage />);

    expect(screen.queryByText(/Implemented \(Code Ready\)/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/^Connected · Healthy$/i)).not.toBeInTheDocument();
    expect(screen.getAllByText(/^Setup required$/i).length).toBeGreaterThanOrEqual(4);
    expect(screen.getByRole("link", { name: /Sign In to Connect/i })).toBeInTheDocument();

    // Switch to Jira Cloud tab and verify detail capabilities
    fireEvent.click(screen.getByRole("tab", { name: /Jira Cloud/i }));
    expect(screen.getByText(/Epics & sprints/i)).toBeInTheDocument();
    expect(screen.getByText("JIRA_CLIENT_ID")).toBeInTheDocument();

    // Switch to Google Drive tab
    fireEvent.click(screen.getByRole("tab", { name: /Google Drive/i }));
    expect(screen.getByText(/Document extraction/i)).toBeInTheDocument();
    expect(screen.getByText("GOOGLE_CLIENT_ID")).toBeInTheDocument();
  });

  it("reflects truthful live backend connection states when authenticated and invokes real connect route", async () => {
    authState.isAuthenticated = true;
    authState.activeOrganization = {
      organization_id: "org-1",
      organization_name: "Acme Engineering",
      organization_slug: "acme-engineering",
      role: "OWNER",
    };

    vi.mocked(githubService.getStatus).mockResolvedValue({
      app_configured: true,
      webhook_configured: true,
      app_slug: "reqsora-app",
      connected: false,
      installation: null,
      repository_count: 0,
      mapped_project_count: 0,
    });
    vi.mocked(githubService.getInstallUrl).mockResolvedValue({
      install_url: "https://github.com/apps/reqsora-app/installations/new?state=abc",
      state: "abc-signed-state",
      app_slug: "reqsora-app",
      expires_in_minutes: 15,
    });

    vi.mocked(integrationsService.getJiraStatus).mockResolvedValue({
      configured: true,
      webhook_configured: true,
      connected: true,
      connections: [
        {
          id: "j-1",
          organization_id: "org-1",
          cloud_id: "cloud-1",
          site_url: "https://acme.atlassian.net",
          site_name: "Acme Jira",
          scopes: "read:jira-work",
          status: "ACTIVE",
          connected_at: "2026-12-18T10:00:00Z",
          last_synced_at: "2026-12-18T12:00:00Z",
          last_sync_status: "SUCCESS",
          last_error: null,
        },
      ],
      mapped_project_count: 2,
      issue_count: 14,
      recent_sync_logs: [],
    });

    vi.mocked(integrationsService.getSlackStatus).mockResolvedValue({
      configured: true,
      signing_secret_configured: true,
      connected: true,
      workspaces: [
        {
          id: "s-1",
          organization_id: "org-1",
          team_id: "T01",
          team_name: "Acme Slack",
          bot_user_id: "U01",
          scopes: "channels:read",
          status: "ACTIVE",
          connected_at: "2026-12-18T10:00:00Z",
          last_synced_at: "2026-12-18T12:00:00Z",
          last_sync_status: "FAILED",
          last_error: "Channel token expired",
        },
      ],
      mapped_channel_count: 1,
      message_count: 5,
      recent_sync_logs: [],
    });

    vi.mocked(integrationsService.getDriveStatus).mockResolvedValue({
      configured: false,
      connected: false,
      connection: null,
      mapped_folder_count: 0,
      document_count: 0,
      recent_sync_logs: [],
    });

    renderWithRouter(<IntegrationsPage />);

    await waitFor(() => {
      expect(screen.getAllByText("Available to connect").length).toBeGreaterThanOrEqual(1);
    });
    expect(screen.getAllByText("Connected · Healthy").length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("Action required").length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("Setup required").length).toBeGreaterThanOrEqual(1);

    const connectBtn = screen.getByRole("button", { name: /Connect GitHub/i });
    fireEvent.click(connectBtn);
    await waitFor(() => {
      expect(githubService.getInstallUrl).toHaveBeenCalledTimes(1);
    });
  });
});
