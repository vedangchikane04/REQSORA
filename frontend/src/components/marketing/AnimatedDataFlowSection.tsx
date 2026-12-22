import { useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Cpu,
  Link2,
  ShieldAlert,
  Sparkles,
} from "lucide-react";
import { cn } from "@/lib/utils";
import {
  GitHubMark,
  GoogleDriveMark,
  JiraMark,
  SlackMark,
} from "@/components/marketing/BrandIcons";

interface SignalSource {
  id: "github" | "jira" | "slack" | "drive";
  name: string;
  signal: string;
  Icon: typeof GitHubMark;
  iconClass: string;
  sampleFlow: string;
  highlightsOutputs: string[];
  yCoord: number;
}

const SOURCES: SignalSource[] = [
  {
    id: "github",
    name: "GitHub",
    signal: "PRs, commits, reviews & CI runs",
    Icon: GitHubMark,
    iconClass: "text-slate-900",
    sampleFlow: "PR #418 & CI check_run → linked to Requirement Evidence & Scope Drift check",
    highlightsOutputs: ["coverage", "drift", "evidence", "risk"],
    yCoord: 50,
  },
  {
    id: "jira",
    name: "Jira Cloud",
    signal: "Issues, epics, sprints & dependencies",
    Icon: JiraMark,
    iconClass: "",
    sampleFlow: "Issue PAY-149 (Story) → correlated against approved requirement baseline",
    highlightsOutputs: ["coverage", "drift", "evidence", "actions"],
    yCoord: 150,
  },
  {
    id: "slack",
    name: "Slack",
    signal: "Channel discussions & thread decisions",
    Icon: SlackMark,
    iconClass: "",
    sampleFlow: "#client-delivery thread → flagged as supporting signal (never auto-approved)",
    highlightsOutputs: ["drift", "evidence", "actions"],
    yCoord: 250,
  },
  {
    id: "drive",
    name: "Google Drive",
    signal: "Contracts, SOWs, BRDs & specifications",
    Icon: GoogleDriveMark,
    iconClass: "",
    sampleFlow: "Master_SOW_v3.pdf → chunked with page references for semantic traceability",
    highlightsOutputs: ["coverage", "evidence", "risk"],
    yCoord: 350,
  },
];

const OUTPUTS = [
  {
    id: "coverage",
    label: "Requirement coverage",
    detail: "86% verified with page & PR citations",
    Icon: CheckCircle2,
    tone: "text-emerald-400",
    yCoord: 40,
  },
  {
    id: "drift",
    label: "Scope drift findings",
    detail: "Flags unmapped commits & client add-ons",
    Icon: AlertTriangle,
    tone: "text-amber-400",
    yCoord: 120,
  },
  {
    id: "evidence",
    label: "Evidence relationships",
    detail: "Connects docs, tickets, PRs & Slack threads",
    Icon: Link2,
    tone: "text-indigo-400",
    yCoord: 200,
  },
  {
    id: "risk",
    label: "Delivery risk",
    detail: "9-factor weighted score + trend history",
    Icon: ShieldAlert,
    tone: "text-rose-400",
    yCoord: 280,
  },
  {
    id: "actions",
    label: "Recommended actions",
    detail: "Change requests, human approvals & n8n alerts",
    Icon: Sparkles,
    tone: "text-violet-400",
    yCoord: 360,
  },
];

export function AnimatedDataFlowSection() {
  const sectionRef = useRef<HTMLElement>(null);
  const [activeId, setActiveId] = useState<SignalSource["id"]>("github");
  const [reducedMotion, setReducedMotion] = useState(false);
  const [isVisible, setIsVisible] = useState(false);

  useEffect(() => {
    if (typeof window !== "undefined" && window.matchMedia) {
      setReducedMotion(window.matchMedia("(prefers-reduced-motion: reduce)").matches);
    }
    const el = sectionRef.current;
    if (!el || typeof IntersectionObserver === "undefined") {
      setIsVisible(true);
      return;
    }
    const observer = new IntersectionObserver(
      (entries) => setIsVisible(entries.some((e) => e.isIntersecting)),
      { threshold: 0.05 }
    );
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  const animateActive = !reducedMotion && isVisible;
  const activeSource = SOURCES.find((s) => s.id === activeId) ?? SOURCES[0];

  return (
    <section ref={sectionRef} className="border-b border-white/[0.08] bg-[#070512] py-20 text-white lg:py-24">
      <div className="mx-auto w-full max-w-[1760px] px-5 sm:px-8 lg:px-12 xl:px-16">
        <div className="mx-auto max-w-2xl text-center">
          <p className="font-mono text-xs uppercase tracking-[0.18em] text-indigo-300">
            Signal Consolidation Pipeline
          </p>
          <h2 className="mt-2 text-3xl font-semibold tracking-tight text-white sm:text-4xl">
            From disconnected signals to delivery intelligence.
          </h2>
          <p className="mt-3 text-sm leading-relaxed text-slate-300 sm:text-base">
            Select a source to inspect how REQSORA normalizes fragmented development activity,
            tickets, conversations, and documents into accountable governance outputs.
          </p>
        </div>

        {/* Column Labels (Desktop) */}
        <div className="mt-12 hidden grid-cols-[1fr_84px_minmax(280px,340px)_84px_1fr] items-end lg:grid">
          <p className="font-mono text-[11px] uppercase tracking-wider text-slate-400">
            1. External Signals
          </p>
          <span />
          <p className="text-center font-mono text-[11px] uppercase tracking-wider text-indigo-300/80">
            2. Consolidation Core
          </p>
          <span />
          <p className="font-mono text-[11px] uppercase tracking-wider text-slate-400">
            3. Intelligence Outputs
          </p>
        </div>

        {/* Unified 5-Track Pipeline Architecture (Zero Detached SVGs) */}
        <div className="mt-6 grid grid-cols-1 items-stretch gap-4 lg:mt-3 lg:grid-cols-[1fr_84px_minmax(280px,340px)_84px_1fr] lg:gap-0">
          {/* TRACK 1: 4 Equal-Height External Signal Cards */}
          <div className="grid grid-rows-4 gap-3">
            <p className="font-mono text-[11px] uppercase tracking-wider text-slate-400 lg:hidden">
              1. External Signals
            </p>
            {SOURCES.map((src) => {
              const isSelected = activeId === src.id;
              return (
                <button
                  key={src.id}
                  type="button"
                  onClick={() => setActiveId(src.id)}
                  onMouseEnter={() => setActiveId(src.id)}
                  className={cn(
                    "relative flex w-full items-center gap-3 rounded-xl border p-3.5 text-left transition-all",
                    isSelected
                      ? "border-indigo-400/70 bg-[#14102a] shadow-[0_0_28px_-8px_rgba(99,102,241,0.55)]"
                      : "border-white/[0.08] bg-[#0d0a1c]/80 hover:border-white/20 hover:bg-[#110d24]"
                  )}
                >
                  <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-white shadow-sm">
                    <src.Icon className={cn("h-5 w-5", src.iconClass)} />
                  </div>
                  <div className="min-w-0 flex-1 pr-2">
                    <p className="text-sm font-medium text-white">{src.name}</p>
                    <p className="truncate text-xs text-slate-400">{src.signal}</p>
                  </div>

                  {/* Flush Right Port Dot on Desktop */}
                  <span
                    aria-hidden="true"
                    className={cn(
                      "hidden h-2.5 w-2.5 shrink-0 rounded-full border transition-all lg:block",
                      isSelected
                        ? "border-indigo-300 bg-indigo-400 shadow-[0_0_10px_rgba(129,140,248,0.9)]"
                        : "border-white/20 bg-[#070512]"
                    )}
                  />
                </button>
              );
            })}
          </div>

          {/* TRACK 2: Left SVG Bridge (Card Edges -> Central Engine Node) */}
          <div className="hidden lg:block" aria-hidden="true">
            <svg
              viewBox="0 0 84 400"
              preserveAspectRatio="none"
              className="h-full w-full overflow-visible"
            >
              <defs>
                <linearGradient id="reqsora-in-grad" x1="0%" y1="0%" x2="100%" y2="0%">
                  <stop offset="0%" stopColor="#818CF8" stopOpacity="0.95" />
                  <stop offset="100%" stopColor="#6366F1" stopOpacity="1" />
                </linearGradient>
              </defs>
              {SOURCES.map((src) => {
                const pathD = `M 0 ${src.yCoord} C 42 ${src.yCoord}, 42 200, 84 200`;
                const isSelected = activeId === src.id;
                return (
                  <g key={src.id}>
                    <path
                      d={pathD}
                      fill="none"
                      stroke="rgba(255,255,255,0.10)"
                      strokeWidth="1.5"
                    />
                    {isSelected && (
                      <>
                        <path
                          d={pathD}
                          fill="none"
                          stroke="url(#reqsora-in-grad)"
                          strokeWidth="2.25"
                        />
                        {animateActive && (
                          <circle r="3.5" fill="#A5B4FC">
                            <animateMotion dur="1.7s" repeatCount="indefinite" path={pathD} />
                          </circle>
                        )}
                      </>
                    )}
                  </g>
                );
              })}
            </svg>
          </div>

          {/* Mobile Vertical Connector */}
          <div className="flex justify-center py-1 lg:hidden" aria-hidden="true">
            <div className="h-6 w-px bg-gradient-to-b from-indigo-400/70 to-indigo-500/20" />
          </div>

          {/* TRACK 3: Central REQSORA Intelligence Engine Card */}
          <div className="relative flex items-center">
            <div className="relative w-full rounded-2xl border border-indigo-400/40 bg-[radial-gradient(ellipse_at_top,rgba(99,102,241,0.18),transparent_70%),#0e0b20] p-6 text-center shadow-[0_0_50px_-14px_rgba(99,102,241,0.45)]">
              {/* Left & Right Socket Ports */}
              <span
                aria-hidden="true"
                className="hidden h-3 w-3 rounded-full border border-indigo-300 bg-indigo-500 shadow-[0_0_12px_rgba(99,102,241,0.9)] lg:absolute lg:-left-1.5 lg:top-1/2 lg:block lg:-translate-y-1/2"
              />
              <span
                aria-hidden="true"
                className="hidden h-3 w-3 rounded-full border border-emerald-300 bg-emerald-400 shadow-[0_0_12px_rgba(52,211,153,0.9)] lg:absolute lg:-right-1.5 lg:top-1/2 lg:block lg:-translate-y-1/2"
              />

              <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl border border-indigo-400/35 bg-indigo-500/20 text-indigo-300 shadow-[0_0_24px_-6px_rgba(99,102,241,0.7)]">
                <Cpu className="h-6 w-6" />
              </div>
              <p className="mt-3.5 text-base font-semibold text-white">
                REQSORA Intelligence Engine
              </p>
              <p className="mt-1.5 text-xs leading-relaxed text-slate-300">
                Normalizes webhooks, indexes specs, correlates requirements, and scores delivery
                risks.
              </p>

              <div
                key={activeSource.id}
                className="reqsora-panel-enter mt-4 rounded-xl border border-white/[0.1] bg-[#080614]/90 px-3.5 py-2.5 text-left font-mono text-[11px] text-indigo-200"
              >
                <span className="mr-1.5 text-emerald-400">●</span>
                {activeSource.sampleFlow}
              </div>
            </div>
          </div>

          {/* Mobile Vertical Connector */}
          <div className="flex justify-center py-1 lg:hidden" aria-hidden="true">
            <div className="h-6 w-px bg-gradient-to-b from-indigo-500/20 to-emerald-400/70" />
          </div>

          {/* TRACK 4: Right SVG Bridge (Central Engine Node -> 5 Output Cards) */}
          <div className="hidden lg:block" aria-hidden="true">
            <svg
              viewBox="0 0 84 400"
              preserveAspectRatio="none"
              className="h-full w-full overflow-visible"
            >
              <defs>
                <linearGradient id="reqsora-out-grad" x1="0%" y1="0%" x2="100%" y2="0%">
                  <stop offset="0%" stopColor="#6366F1" stopOpacity="0.95" />
                  <stop offset="100%" stopColor="#34D399" stopOpacity="0.95" />
                </linearGradient>
              </defs>
              {OUTPUTS.map((out, idx) => {
                const pathD = `M 0 200 C 42 200, 42 ${out.yCoord}, 84 ${out.yCoord}`;
                const isLit = activeSource.highlightsOutputs.includes(out.id);
                return (
                  <g key={out.id}>
                    <path
                      d={pathD}
                      fill="none"
                      stroke="rgba(255,255,255,0.10)"
                      strokeWidth="1.5"
                    />
                    {isLit && (
                      <>
                        <path
                          d={pathD}
                          fill="none"
                          stroke="url(#reqsora-out-grad)"
                          strokeWidth="2"
                        />
                        {animateActive && (
                          <circle r="3" fill="#6EE7B7">
                            <animateMotion
                              dur={`${1.8 + idx * 0.15}s`}
                              repeatCount="indefinite"
                              path={pathD}
                            />
                          </circle>
                        )}
                      </>
                    )}
                  </g>
                );
              })}
            </svg>
          </div>

          {/* TRACK 5: 5 Equal-Height Intelligence Output Cards */}
          <div className="grid grid-rows-5 gap-2.5">
            <p className="font-mono text-[11px] uppercase tracking-wider text-slate-400 lg:hidden">
              2. Intelligence Outputs
            </p>
            {OUTPUTS.map((out) => {
              const isLit = activeSource.highlightsOutputs.includes(out.id);
              return (
                <div
                  key={out.id}
                  className={cn(
                    "flex items-center gap-3 rounded-xl border p-3 transition-all",
                    isLit
                      ? "border-emerald-400/35 bg-[#101826]/90 shadow-[0_0_24px_-10px_rgba(52,211,153,0.35)]"
                      : "border-white/[0.08] bg-[#0d0a1c]/70 opacity-70"
                  )}
                >
                  {/* Flush Left Port Dot on Desktop */}
                  <span
                    aria-hidden="true"
                    className={cn(
                      "hidden h-2 w-2 shrink-0 rounded-full border transition-all lg:block",
                      isLit
                        ? "border-emerald-300 bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.9)]"
                        : "border-white/20 bg-[#070512]"
                    )}
                  />
                  <out.Icon className={cn("h-4 w-4 shrink-0", out.tone)} />
                  <div className="min-w-0">
                    <p className="text-sm font-medium text-white">{out.label}</p>
                    <p className="truncate text-xs text-slate-400">{out.detail}</p>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </section>
  );
}
