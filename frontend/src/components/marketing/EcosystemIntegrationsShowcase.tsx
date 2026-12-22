import { useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery } from "@tanstack/react-query";
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  Cpu,
  KeyRound,
  RefreshCw,
  ShieldCheck,
} from "lucide-react";
import { toast } from "sonner";
import {
  GitHubMark,
  GoogleDriveMark,
  JiraMark,
  SlackMark,
} from "@/components/marketing/BrandIcons";
import { ConnectionStatusPill } from "@/components/marketing/ConnectionStatusPill";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/context/AuthContext";
import { getApiErrorMessage } from "@/lib/api-client";
import {
  deriveDriveConnectionState,
  deriveGitHubConnectionState,
  deriveJiraConnectionState,
  deriveSlackConnectionState,
  type DerivedConnectionState,
} from "@/lib/connection-status";
import { cn, formatDateTime } from "@/lib/utils";
import { githubService } from "@/services/githubService";
import { integrationsService } from "@/services/integrationsService";

export type ProviderId = "github" | "jira" | "slack" | "google-drive";

interface IntegrationSpec {
  id: ProviderId;
  name: string;
  directionLabel: string;
  purpose: string;
  Icon: typeof GitHubMark;
  iconBg: string;
  iconClass: string;
  capabilities: string[];
  setupEnvVars: string[];
  setupGuide: string;
  samplePreviewTitle: string;
  samplePreviewItems: { label: string; detail: string }[];
}

const INTEGRATIONS: IntegrationSpec[] = [
  {
    id: "github",
    name: "GitHub",
    directionLabel: "Development activity",
    purpose:
      "Connect GitHub organizations via least-privilege GitHub App installation to ingest commits, pull requests, peer reviews, branches, and CI checks without cloning repositories.",
    Icon: GitHubMark,
    iconBg: "border-sky-400/30 bg-sky-500/15",
    iconClass: "text-sky-200",
    capabilities: [
      "App installation",
      "Repository access",
      "Repository mapping",
      "Commit synchronization",
      "Pull requests",
      "Reviews",
      "CI checks",
    ],
    setupEnvVars: [
      "GITHUB_APP_ID",
      "GITHUB_APP_SLUG",
      "GITHUB_APP_PRIVATE_KEY",
      "GITHUB_WEBHOOK_SECRET",
    ],
    setupGuide: "docs/GITHUB_APP_SETUP.md",
    samplePreviewTitle: "Synchronized GitHub Metadata",
    samplePreviewItems: [
      { label: "PR #394 · SAML 2.0 SSO flow", detail: "2 approvals · CI checks passed" },
      { label: "PR #418 · Multi-currency webhooks", detail: "Flagged unmapped vs approved SOW" },
      { label: "Branch feat/sso-audit", detail: "6 commits normalized to development_events" },
    ],
  },
  {
    id: "jira",
    name: "Jira Cloud",
    directionLabel: "Issues and project tracking",
    purpose:
      "Authorize Atlassian OAuth 2.0 (3LO) to discover Jira Cloud sites and projects, incrementally sync issues, epics, sprints, comments, and link dependencies to requirements.",
    Icon: JiraMark,
    iconBg: "border-blue-400/30 bg-blue-500/15",
    iconClass: "",
    capabilities: [
      "OAuth 2.0 (3LO)",
      "Site selection",
      "Project mapping",
      "Issues & priorities",
      "Epics & sprints",
      "Comments and dependencies where authorized",
    ],
    setupEnvVars: ["JIRA_CLIENT_ID", "JIRA_CLIENT_SECRET", "JIRA_WEBHOOK_SECRET"],
    setupGuide: "docs/JIRA_SETUP.md",
    samplePreviewTitle: "Synchronized Jira Work Graph",
    samplePreviewItems: [
      { label: "AUTH-142 · SAML assertion handler", detail: "Epic: Identity · Sprint 12 · Done" },
      { label: "PAY-149 · Multi-currency VAT rules", detail: "Unmapped ticket · Drift candidate" },
      { label: "REP-22 · Executive PDF generator", detail: "Linked to REQ-104 · In Progress" },
    ],
  },
  {
    id: "slack",
    name: "Slack",
    directionLabel: "Team and client discussions",
    purpose:
      "Connect authorized Slack channels and threads to capture informal scope requests and delivery blockers as supporting signals—never treating chat messages as formal requirement approvals.",
    Icon: SlackMark,
    iconBg: "border-fuchsia-400/30 bg-fuchsia-500/15",
    iconClass: "",
    capabilities: [
      "Workspace connection",
      "Channel mapping",
      "Authorized messages",
      "Thread replies & attribution",
      "Signed Events API processing",
    ],
    setupEnvVars: ["SLACK_CLIENT_ID", "SLACK_CLIENT_SECRET", "SLACK_SIGNING_SECRET"],
    setupGuide: "docs/SLACK_SETUP.md",
    samplePreviewTitle: "Channel Discussion Signals",
    samplePreviewItems: [
      { label: "#client-delivery · Thread TS 1734500", detail: "Requested EU VAT invoicing add-on" },
      { label: "#eng-security · Thread TS 1734512", detail: "MFA token TTL confirmed for REQ-101" },
      { label: "Governance Rule", detail: "Signals stay advisory; CR approval required" },
    ],
  },
  {
    id: "google-drive",
    name: "Google Drive",
    directionLabel: "Requirements and documents",
    purpose:
      "Map project Drive folders to discover and extract PDFs, DOCX, spreadsheets, and exported Google Docs into versioned chunks for semantic retrieval and AI baseline comparison.",
    Icon: GoogleDriveMark,
    iconBg: "border-emerald-400/30 bg-emerald-500/15",
    iconClass: "",
    capabilities: [
      "OAuth 2.0",
      "Folder mapping",
      "Document discovery",
      "Document extraction",
      "Document processing",
    ],
    setupEnvVars: [
      "GOOGLE_CLIENT_ID",
      "GOOGLE_CLIENT_SECRET",
      "GOOGLE_DRIVE_WEBHOOK_TOKEN",
    ],
    setupGuide: "docs/GOOGLE_DRIVE_SETUP.md",
    samplePreviewTitle: "Document Pipeline Ingestion",
    samplePreviewItems: [
      { label: "Enterprise_MSA_SOW_v3.pdf", detail: "Extracted 18 chunks · Page citations kept" },
      { label: "Technical_Architecture_SRS.docx", detail: "Classified: SRS · v2 SHA-256 verified" },
      { label: "Acceptance_Matrix.xlsx", detail: "Processed · Ready for traceability search" },
    ],
  },
];

export function EcosystemIntegrationsShowcase({
  heading = "Connect your engineering ecosystem to one intelligence layer.",
  subheading = "GitHub, Jira Cloud, Slack, and Google Drive feed normalized development activity, issues, discussions, and specifications into the REQSORA engine.",
}: {
  heading?: string;
  subheading?: string;
}) {
  const { isAuthenticated, activeOrganization } = useAuth();
  const [selectedId, setSelectedId] = useState<ProviderId>("github");
  const [connectingProvider, setConnectingProvider] = useState<ProviderId | null>(null);

  const orgId = activeOrganization?.organization_id;
  const role = activeOrganization?.role ?? "VIEWER";
  const canManage = ["OWNER", "ADMIN"].includes(role);
  const canInspectLive = Boolean(isAuthenticated && orgId);

  const githubQuery = useQuery({
    queryKey: ["public-live-gh-status", orgId],
    queryFn: () => githubService.getStatus(),
    enabled: canInspectLive,
    retry: false,
  });

  const jiraQuery = useQuery({
    queryKey: ["public-live-jira-status", orgId],
    queryFn: () => integrationsService.getJiraStatus(),
    enabled: canInspectLive,
    retry: false,
  });

  const slackQuery = useQuery({
    queryKey: ["public-live-slack-status", orgId],
    queryFn: () => integrationsService.getSlackStatus(),
    enabled: canInspectLive,
    retry: false,
  });

  const driveQuery = useQuery({
    queryKey: ["public-live-drive-status", orgId],
    queryFn: () => integrationsService.getDriveStatus(),
    enabled: canInspectLive,
    retry: false,
  });

  const connectMutation = useMutation({
    mutationFn: async (provider: ProviderId) => {
      setConnectingProvider(provider);
      if (provider === "github") {
        const res = await githubService.getInstallUrl();
        window.location.assign(res.install_url);
        return;
      }
      const res =
        provider === "jira"
          ? await integrationsService.getJiraOAuthUrl()
          : provider === "slack"
            ? await integrationsService.getSlackOAuthUrl()
            : await integrationsService.getDriveOAuthUrl();
      window.location.assign(res.auth_url);
    },
    onError: (err) => {
      setConnectingProvider(null);
      toast.error(getApiErrorMessage(err, "Unable to initiate connector authorization."));
    },
  });

  const stateByProvider: Record<ProviderId, DerivedConnectionState> = {
    github: deriveGitHubConnectionState(githubQuery.data, {
      authenticated: canInspectLive,
      isConnecting: connectingProvider === "github",
      isError: githubQuery.isError,
    }),
    jira: deriveJiraConnectionState(jiraQuery.data, {
      authenticated: canInspectLive,
      isConnecting: connectingProvider === "jira",
      isError: jiraQuery.isError,
    }),
    slack: deriveSlackConnectionState(slackQuery.data, {
      authenticated: canInspectLive,
      isConnecting: connectingProvider === "slack",
      isError: slackQuery.isError,
    }),
    "google-drive": deriveDriveConnectionState(driveQuery.data, {
      authenticated: canInspectLive,
      isConnecting: connectingProvider === "google-drive",
      isError: driveQuery.isError,
    }),
  };

  const activeSpec = INTEGRATIONS.find((i) => i.id === selectedId) ?? INTEGRATIONS[0];
  const activeState = stateByProvider[activeSpec.id];

  const isBackendConfigured =
    activeSpec.id === "github"
      ? Boolean(githubQuery.data?.app_configured)
      : activeSpec.id === "jira"
        ? Boolean(jiraQuery.data?.configured)
        : activeSpec.id === "slack"
          ? Boolean(slackQuery.data?.configured)
          : Boolean(driveQuery.data?.configured);

  const isBackendConnected =
    activeSpec.id === "github"
      ? Boolean(githubQuery.data?.connected)
      : activeSpec.id === "jira"
        ? Boolean(jiraQuery.data?.connected)
        : activeSpec.id === "slack"
          ? Boolean(slackQuery.data?.connected)
          : Boolean(driveQuery.data?.connected);

  const isLoadingStatus =
    canInspectLive &&
    ((selectedId === "github" && githubQuery.isLoading) ||
      (selectedId === "jira" && jiraQuery.isLoading) ||
      (selectedId === "slack" && slackQuery.isLoading) ||
      (selectedId === "google-drive" && driveQuery.isLoading));

  return (
    <section className="border-b border-white/[0.08] bg-[radial-gradient(ellipse_at_center,rgba(79,70,229,0.14),transparent_65%),#0b0819] py-20 text-slate-100 lg:py-24">
      <div className="mx-auto w-full max-w-[1760px] px-5 sm:px-8 lg:px-12 xl:px-16">
        {/* Header */}
        <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-end">
          <div className="max-w-2xl">
            <p className="font-mono text-xs uppercase tracking-[0.16em] text-indigo-300">
              Ecosystem Architecture
            </p>
            <h2 className="mt-2 text-3xl font-semibold tracking-tight text-white sm:text-4xl">
              {heading}
            </h2>
            <p className="mt-3 text-sm leading-relaxed text-slate-300 sm:text-base">
              {subheading}
            </p>
          </div>
          {canInspectLive ? (
            <div className="inline-flex items-center gap-2 self-start rounded-full border border-indigo-400/30 bg-indigo-500/10 px-3.5 py-1.5 text-xs text-indigo-100">
              <ShieldCheck className="h-3.5 w-3.5 text-indigo-300" />
              Live Workspace Status: <strong>{activeOrganization?.organization_name}</strong>
            </div>
          ) : (
            <div className="inline-flex items-center gap-2 self-start rounded-full border border-white/10 bg-white/[0.04] px-3.5 py-1.5 text-xs text-slate-300">
              <KeyRound className="h-3.5 w-3.5 text-slate-400" />
              Sign in to inspect live workspace connection states
            </div>
          )}
        </div>

        {/* Visual Ecosystem Hub + Detail Panel */}
        <div className="mt-12 grid items-stretch gap-8 lg:grid-cols-12">
          {/* LEFT: Connected Hub Diagram (4 Sources -> Flush Vertical Bus -> Central Engine) */}
          <div className="flex flex-col justify-between gap-5 rounded-2xl border border-white/[0.09] bg-[#0d0a1c]/90 p-6 backdrop-blur-xl lg:col-span-5">
            <div>
              <p className="font-mono text-[11px] uppercase tracking-wider text-slate-400">
                Select a connector to inspect capabilities &amp; status
              </p>

              <div className="mt-4 space-y-2.5" role="tablist" aria-label="Ecosystem integrations">
                {INTEGRATIONS.map((item) => {
                  const st = stateByProvider[item.id];
                  const isActive = item.id === selectedId;
                  return (
                    <button
                      key={item.id}
                      type="button"
                      role="tab"
                      aria-selected={isActive}
                      onClick={() => setSelectedId(item.id)}
                      className={cn(
                        "group flex w-full items-center justify-between gap-3 rounded-xl border p-3.5 text-left transition-all",
                        isActive
                          ? "border-indigo-400/60 bg-[#16122e] shadow-[0_0_28px_-8px_rgba(99,102,241,0.55)]"
                          : "border-white/[0.08] bg-white/[0.025] hover:border-white/20 hover:bg-white/[0.05]"
                      )}
                    >
                      <div className="flex min-w-0 items-center gap-3">
                        <div
                          className={cn(
                            "flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border transition-transform group-hover:scale-[1.03]",
                            item.iconBg
                          )}
                        >
                          <item.Icon className={cn("h-5 w-5", item.iconClass)} />
                        </div>
                        <div className="min-w-0">
                          <span className="text-sm font-semibold text-white">{item.name}</span>
                          <p className="truncate text-xs text-slate-400">
                            → {item.directionLabel}
                          </p>
                        </div>
                      </div>

                      <div className="flex shrink-0 items-center gap-2">
                        <ConnectionStatusPill tone="dark" status={st.status} />
                      </div>
                    </button>
                  );
                })}
              </div>

              {/* Flush Vertical Signal Bus into Central Intelligence Node */}
              <div className="relative flex flex-col items-center" aria-hidden="true">
                <svg viewBox="0 0 240 52" className="h-12 w-full">
                  <defs>
                    <linearGradient id="reqsora-hub-bus" x1="0%" y1="0%" x2="0%" y2="100%">
                      <stop offset="0%" stopColor="#818CF8" stopOpacity="0.25" />
                      <stop offset="50%" stopColor="#6366F1" stopOpacity="0.95" />
                      <stop offset="100%" stopColor="#34D399" stopOpacity="0.95" />
                    </linearGradient>
                  </defs>
                  {/* Side circuit traces anchoring into central spine */}
                  <path
                    d="M 48 0 C 48 22, 120 18, 120 34"
                    fill="none"
                    stroke="rgba(255,255,255,0.09)"
                    strokeWidth="1.25"
                  />
                  <path
                    d="M 192 0 C 192 22, 120 18, 120 34"
                    fill="none"
                    stroke="rgba(255,255,255,0.09)"
                    strokeWidth="1.25"
                  />
                  {/* Main vertical glowing conduit touching top of Unified Hub card */}
                  <line
                    x1="120"
                    y1="0"
                    x2="120"
                    y2="52"
                    stroke="url(#reqsora-hub-bus)"
                    strokeWidth="2.25"
                  />
                  <circle cx="120" cy="4" r="3" fill="#818CF8" />
                  <circle cx="120" cy="48" r="3" fill="#34D399" />
                  <circle r="3.5" fill="#A5B4FC" className="motion-reduce:hidden">
                    <animateMotion
                      dur="1.5s"
                      repeatCount="indefinite"
                      path="M 120 2 L 120 50"
                    />
                  </circle>
                </svg>
              </div>

              <div className="rounded-xl border border-indigo-400/35 bg-[radial-gradient(ellipse_at_top,rgba(99,102,241,0.16),transparent_70%),#120e28] p-4 shadow-[0_0_40px_-14px_rgba(99,102,241,0.5)]">
                <div className="flex items-center gap-3">
                  <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-indigo-400/30 bg-indigo-500/20 text-indigo-300">
                    <Cpu className="h-5 w-5" />
                  </div>
                  <div>
                    <p className="text-[11px] font-semibold uppercase tracking-wider text-indigo-300">
                      Unified Hub
                    </p>
                    <p className="text-sm font-semibold text-white">
                      REQSORA Unified Intelligence Engine
                    </p>
                  </div>
                </div>
                <p className="mt-2.5 text-xs leading-relaxed text-slate-300">
                  Consolidates {activeSpec.name} ({activeSpec.directionLabel.toLowerCase()}) with
                  requirement baselines and semantic evidence scoring.
                </p>
                <div className="mt-3 flex flex-wrap gap-1.5 border-t border-white/[0.08] pt-3">
                  <span className="rounded-md border border-white/10 bg-white/[0.04] px-2 py-0.5 font-mono text-[10px] text-slate-300">
                    Tenant Isolated
                  </span>
                  <span className="rounded-md border border-white/10 bg-white/[0.04] px-2 py-0.5 font-mono text-[10px] text-slate-300">
                    HMAC Verified Webhooks
                  </span>
                  <span className="rounded-md border border-white/10 bg-white/[0.04] px-2 py-0.5 font-mono text-[10px] text-slate-300">
                    Fernet Encrypted Tokens
                  </span>
                </div>
              </div>
            </div>
          </div>

          {/* RIGHT: Interactive Integration Detail Experience */}
          <div className="flex flex-col justify-between rounded-2xl border border-white/[0.11] bg-[#0f0c20] p-6 shadow-xl lg:col-span-7">
            <div key={activeSpec.id} className="reqsora-panel-enter space-y-6">
              {/* Top Detail Header */}
              <div className="flex flex-col justify-between gap-4 border-b border-white/[0.08] pb-5 sm:flex-row sm:items-start">
                <div className="flex items-start gap-3.5">
                  <div
                    className={cn(
                      "flex h-12 w-12 shrink-0 items-center justify-center rounded-xl border",
                      activeSpec.iconBg
                    )}
                  >
                    <activeSpec.Icon className={cn("h-6 w-6", activeSpec.iconClass)} />
                  </div>
                  <div>
                    <div className="flex flex-wrap items-center gap-2.5">
                      <h3 className="text-xl font-semibold text-white">{activeSpec.name}</h3>
                      <ConnectionStatusPill tone="dark" status={activeState.status} />
                    </div>
                    <p className="mt-1 text-xs font-medium text-indigo-300">
                      Feeds: {activeSpec.directionLabel} → Unified Intelligence Engine
                    </p>
                  </div>
                </div>

                {/* Truthful Connect / Workspace Action Button */}
                <div className="shrink-0">
                  {!canInspectLive ? (
                    <Link to="/login">
                      <Button
                        size="sm"
                        variant="outline"
                        className="gap-1.5 rounded-full border-white/15 bg-white/[0.05] text-white hover:bg-white/10"
                      >
                        Sign In to Connect
                        <ArrowRight className="h-3.5 w-3.5" />
                      </Button>
                    </Link>
                  ) : isLoadingStatus ? (
                    <Button
                      size="sm"
                      variant="outline"
                      disabled
                      className="gap-1.5 rounded-full border-white/15 bg-white/5 text-slate-300"
                    >
                      <RefreshCw className="h-3.5 w-3.5 animate-spin" />
                      Checking status...
                    </Button>
                  ) : isBackendConnected ? (
                    <Link to={`/app/integrations?tab=${activeSpec.id}`}>
                      <Button
                        size="sm"
                        className="gap-1.5 rounded-full bg-indigo-600 text-white hover:bg-indigo-500"
                      >
                        Manage &amp; Sync
                        <ArrowRight className="h-3.5 w-3.5" />
                      </Button>
                    </Link>
                  ) : canManage && isBackendConfigured ? (
                    <Button
                      size="sm"
                      disabled={connectMutation.isPending}
                      onClick={() => connectMutation.mutate(activeSpec.id)}
                      className="gap-1.5 rounded-full bg-indigo-600 text-white hover:bg-indigo-500"
                    >
                      {connectMutation.isPending
                        ? "Connecting..."
                        : `Connect ${activeSpec.name}`}
                      <ArrowRight className="h-3.5 w-3.5" />
                    </Button>
                  ) : (
                    <Link to={`/app/integrations?tab=${activeSpec.id}`}>
                      <Button
                        size="sm"
                        variant="outline"
                        className="gap-1.5 rounded-full border-white/15 bg-white/[0.05] text-white hover:bg-white/10"
                      >
                        Open Setup in Workspace
                        <ArrowRight className="h-3.5 w-3.5" />
                      </Button>
                    </Link>
                  )}
                </div>
              </div>

              {/* Purpose */}
              <p className="text-sm leading-relaxed text-slate-300">{activeSpec.purpose}</p>

              {/* Live Backend Connection State Box */}
              <div
                className={cn(
                  "rounded-xl border p-4 text-xs",
                  activeState.status === "Action required"
                    ? "border-rose-500/35 bg-rose-500/10 text-rose-100"
                    : activeState.status === "Setup required"
                      ? "border-amber-400/25 bg-amber-500/10 text-amber-100"
                      : "border-white/[0.09] bg-white/[0.03] text-slate-200"
                )}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="flex items-center gap-1.5 font-semibold">
                    {activeState.status === "Action required" && (
                      <AlertCircle className="h-4 w-4 text-rose-400" />
                    )}
                    Live Status: {activeState.status}
                  </span>
                  {activeState.lastSyncedAt && (
                    <span className="font-mono text-[11px] text-slate-400">
                      Last sync: {formatDateTime(activeState.lastSyncedAt)}
                    </span>
                  )}
                </div>
                <p className="mt-1 leading-relaxed opacity-90">{activeState.detail}</p>
              </div>

              {/* Capabilities + Required Setup */}
              <div className="grid gap-5 sm:grid-cols-2">
                <div className="rounded-xl border border-white/[0.08] bg-[#0a0816] p-4">
                  <p className="font-mono text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                    Supported Capabilities
                  </p>
                  <ul className="mt-3 space-y-2">
                    {activeSpec.capabilities.map((cap) => (
                      <li key={cap} className="flex items-center gap-2 text-xs text-slate-200">
                        <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-400" />
                        <span>{cap}</span>
                      </li>
                    ))}
                  </ul>
                </div>

                <div className="rounded-xl border border-white/[0.08] bg-[#0a0816] p-4">
                  <p className="font-mono text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                    Required Backend Setup
                  </p>
                  <p className="mt-2 text-xs text-slate-300">
                    Provision in <code className="font-mono text-indigo-300">backend/.env</code>{" "}
                    (<code className="font-mono text-slate-400">{activeSpec.setupGuide}</code>):
                  </p>
                  <div className="mt-2.5 flex flex-wrap gap-1.5">
                    {activeSpec.setupEnvVars.map((envVar) => (
                      <code
                        key={envVar}
                        className="rounded border border-white/10 bg-white/[0.04] px-2 py-0.5 font-mono text-[11px] text-indigo-200"
                      >
                        {envVar}
                      </code>
                    ))}
                  </div>
                </div>
              </div>

              {/* Synchronization Preview */}
              <div className="rounded-xl border border-white/[0.08] bg-[#0a0816] p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="font-mono text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                    {activeSpec.samplePreviewTitle}
                  </p>
                  <span className="rounded-full border border-white/10 bg-white/[0.04] px-2.5 py-0.5 text-[10px] font-medium text-slate-300">
                    {isBackendConnected && activeState.lastSyncedAt
                      ? `Synced (${activeState.mappedCount} mapped)`
                      : "Sample Sync Preview"}
                  </span>
                </div>
                <div className="mt-3 divide-y divide-white/[0.07] rounded-lg border border-white/[0.07] bg-[#0f0c20]">
                  {activeSpec.samplePreviewItems.map((row) => (
                    <div
                      key={row.label}
                      className="flex flex-col justify-between gap-1 px-3 py-2 text-xs sm:flex-row sm:items-center"
                    >
                      <span className="font-medium text-white">{row.label}</span>
                      <span className="text-slate-400">{row.detail}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
