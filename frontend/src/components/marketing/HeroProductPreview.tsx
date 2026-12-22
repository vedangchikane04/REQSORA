import { useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  ArrowLeftRight,
  CheckCircle2,
  GitPullRequest,
  Link2,
  ShieldAlert,
  Sparkles,
  Terminal,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { ReqsoraMark } from "@/components/common/ReqsoraLogo";
import {
  GitHubMark,
  GoogleDriveMark,
  JiraMark,
  SlackMark,
} from "@/components/marketing/BrandIcons";

type StageCardId = "github" | "jira" | "slack" | "google-drive";

interface StageCardSpec {
  id: StageCardId;
  name: string;
  subtitle: string;
  summary: string;
  terminalCmd: string;
  terminalOut: string;
  ruleLabel: string;
  entityName: string;
  mappingLeft: string;
  mappingRight: string;
  secondLeft: string;
  secondRight: string;
  Icon: typeof GitHubMark;
  iconBg: string;
  iconColor: string;
}

const STAGE_CARDS: StageCardSpec[] = [
  {
    id: "github",
    name: "GitHub",
    subtitle: "Configure GitHub App & PR evidence correlation",
    summary: "Sync commits, pull requests, code reviews, branches, and CI checks",
    terminalCmd: "POST /api/webhooks/github · event=pull_request · sha256=verified",
    terminalOut: "PR #418 indexed → unmapped vs REQ-101 baseline · risk alert queued",
    ruleLabel: "Correlate PRs & CI checks to requirements",
    entityName: "acme-engineering/payments-api",
    mappingLeft: "PR #394 · SAML SSO",
    mappingRight: "REQ-101 · Verified",
    secondLeft: "PR #418 · Billing VAT",
    secondRight: "Drift · Pending Review",
    Icon: GitHubMark,
    iconBg: "bg-sky-500/20 border-sky-400/30",
    iconColor: "text-sky-300",
  },
  {
    id: "jira",
    name: "Jira Cloud",
    subtitle: "Configure Atlassian OAuth 2.0 & incremental issue sync",
    summary: "Sync epics, sprints, statuses, priorities & dependencies via JQL",
    terminalCmd: "GET /ex/jira/cloud-01/rest/api/3/search/jql · updated >= -15m",
    terminalOut: "Synced 14 Jira stories → 12 mapped to baseline, 2 flagged unmapped",
    ruleLabel: "Sync sprint issues & epics into evidence graph",
    entityName: "PAY · Payments & Identity Core",
    mappingLeft: "AUTH-142 (Done)",
    mappingRight: "REQ-101 · Traceable",
    secondLeft: "PAY-149 (In Progress)",
    secondRight: "Unmapped Scope Alert",
    Icon: JiraMark,
    iconBg: "bg-blue-500/20 border-blue-400/30",
    iconColor: "",
  },
  {
    id: "slack",
    name: "Slack",
    subtitle: "Configure Slack OAuth v2 & Events API channels",
    summary: "Capture thread discussions as advisory context (never auto-approval)",
    terminalCmd: "POST /api/webhooks/slack · X-Slack-Signature v0=verified",
    terminalOut: "#client-delivery thread captured · logged as advisory drift signal",
    ruleLabel: "Ingest authorized channels as advisory evidence",
    entityName: "#client-delivery · Thread 1734500",
    mappingLeft: "Client VAT request",
    mappingRight: "Advisory Signal Only",
    secondLeft: "#eng-security signoff",
    secondRight: "Evidence Attached",
    Icon: SlackMark,
    iconBg: "bg-fuchsia-500/20 border-fuchsia-400/30",
    iconColor: "",
  },
  {
    id: "google-drive",
    name: "Google Drive",
    subtitle: "Configure Drive OAuth 2.0 & SOW chunking pipeline",
    summary: "Extract PDF, DOCX, XLSX & Google Docs into semantic vector chunks",
    terminalCmd: "POST /api/projects/.../documents/search · backend=cosine_python_hybrid",
    terminalOut: "Master_SOW_v3.pdf (v2) → 18 chunks indexed with page citations",
    ruleLabel: "Auto-extract & index SOW/BRD specs on sync",
    entityName: "Drive / Client Contracts & SOWs",
    mappingLeft: "Master_SOW_v3.pdf p.4",
    mappingRight: "REQ-101 Baseline",
    secondLeft: "Acceptance_Matrix.xlsx",
    secondRight: "Indexed · 24 Chunks",
    Icon: GoogleDriveMark,
    iconBg: "bg-emerald-500/20 border-emerald-400/30",
    iconColor: "",
  },
];

const RECENT_ACTIVITY = [
  {
    id: "a1",
    source: "github" as const,
    text: "PR #418 · Multi-currency billing webhooks",
    badge: "Scope Drift",
    tone: "amber",
  },
  {
    id: "a2",
    source: "jira" as const,
    text: "AUTH-142 · SAML assertion & MFA tests",
    badge: "Verified",
    tone: "emerald",
  },
  {
    id: "a3",
    source: "drive" as const,
    text: "Master_SOW_v3.pdf · Chunk 14 indexed",
    badge: "Baseline",
    tone: "indigo",
  },
];

export function HeroProductPreview() {
  const containerRef = useRef<HTMLDivElement>(null);
  const [selectedId, setSelectedId] = useState<StageCardId>("github");
  const [autoSyncOn, setAutoSyncOn] = useState(true);
  const [isVisible, setIsVisible] = useState(true);
  const [isPaused, setIsPaused] = useState(false);

  useEffect(() => {
    const el = containerRef.current;
    if (!el || typeof IntersectionObserver === "undefined") return;
    const observer = new IntersectionObserver(
      (entries) => setIsVisible(entries.some((e) => e.isIntersecting)),
      { threshold: 0.05 }
    );
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    if (!isVisible || isPaused) return;
    if (
      typeof window !== "undefined" &&
      window.matchMedia?.("(prefers-reduced-motion: reduce)").matches
    ) {
      return;
    }
    const order: StageCardId[] = ["github", "jira", "slack", "google-drive"];
    const timer = window.setInterval(() => {
      setSelectedId((prev) => order[(order.indexOf(prev) + 1) % order.length]);
    }, 5200);
    return () => window.clearInterval(timer);
  }, [isVisible, isPaused]);

  const active = STAGE_CARDS.find((c) => c.id === selectedId) ?? STAGE_CARDS[0];

  return (
    <div
      ref={containerRef}
      onMouseEnter={() => setIsPaused(true)}
      onMouseLeave={() => setIsPaused(false)}
      className="relative mx-auto mt-12 w-full max-w-[1440px]"
      aria-label="Interactive REQSORA product preview with demonstration data"
    >
      {/* Floating Terminal / Sync Event Bar Overlapping Top Frame (Signature Layered Card) */}
      <div className="relative z-20 mx-auto -mb-6 max-w-xl rounded-xl border border-white/15 bg-[#0f0c1f] shadow-xl">
        <div className="flex items-center justify-between border-b border-white/[0.08] px-3.5 py-2">
          <div className="flex items-center gap-1.5" aria-hidden="true">
            <span className="h-2.5 w-2.5 rounded-full bg-white/15" />
            <span className="h-2.5 w-2.5 rounded-full bg-white/15" />
            <span className="h-2.5 w-2.5 rounded-full bg-white/15" />
          </div>
          <span className="inline-flex items-center gap-1.5 font-mono text-[10px] text-indigo-300">
            <Terminal className="h-3 w-3" />
            Webhook &amp; Sync Telemetry
          </span>
        </div>
        <div key={`term-${active.id}`} className="reqsora-panel-enter px-4 py-3 font-mono text-xs">
          <p className="truncate text-cyan-300">$ {active.terminalCmd}</p>
          <p className="mt-1 truncate text-slate-400">{active.terminalOut}</p>
        </div>
      </div>

      {/* Main Background Application Window */}
      <div className="relative z-10 overflow-hidden rounded-2xl border border-white/[0.11] bg-[#0b0917] shadow-[0_18px_45px_-18px_rgba(79,70,229,0.28)]">
        {/* Window Top Chrome */}
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/[0.08] bg-white/[0.02] px-5 pb-3 pt-9 sm:pt-8">
          <div className="flex items-center gap-2.5">
            <div className="hidden gap-1.5 sm:flex" aria-hidden="true">
              <span className="h-2.5 w-2.5 rounded-full bg-white/15" />
              <span className="h-2.5 w-2.5 rounded-full bg-white/15" />
              <span className="h-2.5 w-2.5 rounded-full bg-white/15" />
            </div>
            <ReqsoraMark className="h-5 w-5" />
            <span className="text-xs font-medium text-slate-200">
              Your Workspace <span className="text-slate-500">&gt;</span> Delivery &amp; Integrations
            </span>
          </div>

          <span className="inline-flex items-center gap-1.5 rounded-full border border-indigo-400/30 bg-indigo-500/15 px-2.5 py-0.5 text-[10px] font-medium text-indigo-200">
            <Sparkles className="h-3 w-3" />
            Interactive Preview · Sample Data
          </span>
        </div>

        {/* Live Telemetry Metrics Strip */}
        <div className="grid grid-cols-2 gap-3 border-b border-white/[0.07] bg-white/[0.015] px-5 py-4 lg:grid-cols-5">
          <div className="rounded-xl border border-white/[0.07] bg-[#110e22]/80 px-3 py-2.5">
            <p className="text-[10px] font-medium uppercase tracking-wider text-slate-400">
              Project Health
            </p>
            <p className="mt-1 text-lg font-semibold tabular-nums text-white">
              82 <span className="text-xs font-normal text-emerald-400">/ 100</span>
            </p>
          </div>
          <div className="rounded-xl border border-white/[0.07] bg-[#110e22]/80 px-3 py-2.5">
            <p className="text-[10px] font-medium uppercase tracking-wider text-slate-400">
              Req. Coverage
            </p>
            <p className="mt-1 text-lg font-semibold tabular-nums text-white">
              86% <span className="text-xs font-normal text-slate-400">(19/22)</span>
            </p>
          </div>
          <div className="rounded-xl border border-amber-400/20 bg-amber-500/[0.07] px-3 py-2.5">
            <p className="text-[10px] font-medium uppercase tracking-wider text-amber-300/90">
              Scope Drift
            </p>
            <p className="mt-1 flex items-center gap-1.5 text-lg font-semibold tabular-nums text-amber-300">
              2 Alerts <AlertTriangle className="h-3.5 w-3.5" />
            </p>
          </div>
          <div className="rounded-xl border border-white/[0.07] bg-[#110e22]/80 px-3 py-2.5">
            <p className="text-[10px] font-medium uppercase tracking-wider text-slate-400">
              Evidence Links
            </p>
            <p className="mt-1 flex items-center gap-1.5 text-lg font-semibold tabular-nums text-white">
              41 <Link2 className="h-3.5 w-3.5 text-indigo-400" />
            </p>
          </div>
          <div className="col-span-2 rounded-xl border border-rose-500/25 bg-rose-500/[0.08] px-3 py-2.5 lg:col-span-1">
            <p className="text-[10px] font-medium uppercase tracking-wider text-rose-300">
              Delivery Risk
            </p>
            <p className="mt-1 flex items-center gap-1.5 text-sm font-semibold text-rose-200">
              <ShieldAlert className="h-3.5 w-3.5 text-rose-400" />
              High · Unmapped PR
            </p>
          </div>
        </div>

        {/* Connector Grid Inside Background Window */}
        <div className="grid gap-4 p-5 sm:grid-cols-2 lg:grid-cols-4">
          {STAGE_CARDS.map((card) => {
            const isSelected = card.id === selectedId;
            return (
              <button
                key={card.id}
                type="button"
                onClick={() => setSelectedId(card.id)}
                className={cn(
                  "flex flex-col justify-between rounded-xl border p-4 text-left transition-[border-color,opacity,background-color] duration-150",
                  isSelected
                    ? "border-white/55 bg-[#15112c] shadow-[0_0_28px_-8px_rgba(129,140,248,0.55)]"
                    : "border-white/[0.08] bg-white/[0.02] opacity-75 hover:border-white/20 hover:opacity-100"
                )}
              >
                <div>
                  <div
                    className={cn(
                      "flex h-10 w-10 items-center justify-center rounded-lg border",
                      card.iconBg
                    )}
                  >
                    <card.Icon className={cn("h-5 w-5", card.iconColor)} />
                  </div>
                  <h3 className="mt-3.5 text-sm font-semibold text-white">{card.name}</h3>
                  <p className="mt-1 line-clamp-2 text-xs leading-relaxed text-slate-400">
                    {card.summary}
                  </p>
                </div>
                <span className="mt-4 text-xs font-medium text-indigo-300">
                  {isSelected ? "Inspecting configuration ↓" : "Select connector"}
                </span>
              </button>
            );
          })}
        </div>

        {/* Compact Recent Activity Strip Behind Overlapping Card */}
        <div className="border-t border-white/[0.06] bg-white/[0.015] px-5 pb-28 pt-3 sm:pb-32">
          <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-400">
            <span className="flex items-center gap-1.5 font-mono uppercase tracking-wider">
              <GitPullRequest className="h-3.5 w-3.5 text-indigo-400" />
              Recent Development &amp; Scope Activity
            </span>
            <div className="flex flex-wrap gap-3">
              {RECENT_ACTIVITY.map((item) => (
                <span key={item.id} className="inline-flex items-center gap-1.5 text-slate-300">
                  <CheckCircle2 className="h-3 w-3 text-emerald-400" />
                  {item.text}
                </span>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Elevated Floating Inspector Modal Card (Signature Layered Foreground Card) */}
      <div
        key={`modal-${active.id}`}
        className="reqsora-panel-enter relative z-30 mx-4 -mt-20 rounded-2xl border border-white/15 bg-[#120e26] p-5 shadow-2xl sm:mx-auto sm:-mt-24 sm:max-w-lg"
      >
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-3">
            <div
              className={cn(
                "flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border",
                active.iconBg
              )}
            >
              <active.Icon className={cn("h-5 w-5", active.iconColor)} />
            </div>
            <div>
              <h4 className="text-base font-semibold text-white">{active.name}</h4>
              <p className="text-xs text-slate-400">{active.subtitle}</p>
            </div>
          </div>
          <span className="rounded-full border border-white/10 bg-white/5 px-2 py-0.5 font-mono text-[10px] text-slate-300">
            Sample Preview
          </span>
        </div>

        <div className="mt-4 flex items-center justify-between border-t border-white/[0.08] pt-3.5 text-xs">
          <span className="text-slate-200">{active.ruleLabel}</span>
          <button
            type="button"
            role="switch"
            aria-checked={autoSyncOn}
            aria-label="Toggle sample sync rule"
            onClick={() => setAutoSyncOn((prev) => !prev)}
            className={cn(
              "relative inline-flex h-5 w-9 shrink-0 items-center rounded-full transition-colors",
              autoSyncOn ? "bg-indigo-600" : "bg-slate-700"
            )}
          >
            <span
              className={cn(
                "inline-block h-3.5 w-3.5 rounded-full bg-white transition-transform",
                autoSyncOn ? "translate-x-4" : "translate-x-1"
              )}
            />
          </button>
        </div>

        <div className="mt-3 rounded-lg border border-white/[0.09] bg-[#090714] px-3 py-2 font-mono text-xs text-slate-200">
          {active.entityName}
        </div>

        <div className="mt-2.5 grid gap-2 text-xs">
          <div className="grid grid-cols-[1fr_auto_1fr] items-center gap-2">
            <div className="truncate rounded-md border border-white/[0.08] bg-[#090714] px-2.5 py-1.5 text-slate-200">
              {active.mappingLeft}
            </div>
            <ArrowLeftRight className="h-3.5 w-3.5 text-slate-500" />
            <div className="truncate rounded-md border border-emerald-400/25 bg-emerald-500/10 px-2.5 py-1.5 text-emerald-300">
              {active.mappingRight}
            </div>
          </div>
          <div className="grid grid-cols-[1fr_auto_1fr] items-center gap-2">
            <div className="truncate rounded-md border border-white/[0.08] bg-[#090714] px-2.5 py-1.5 text-slate-200">
              {active.secondLeft}
            </div>
            <ArrowLeftRight className="h-3.5 w-3.5 text-slate-500" />
            <div className="truncate rounded-md border border-amber-400/25 bg-amber-500/10 px-2.5 py-1.5 text-amber-200">
              {active.secondRight}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
