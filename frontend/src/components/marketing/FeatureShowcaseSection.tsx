import { useState } from "react";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  GitBranch,
  GitCommit,
  Link2,
  ShieldAlert,
  SlidersHorizontal,
} from "lucide-react";
import { cn } from "@/lib/utils";
import {
  GitHubMark,
  GoogleDriveMark,
  JiraMark,
  SlackMark,
} from "@/components/marketing/BrandIcons";

type FeatureKey =
  | "delivery-intelligence"
  | "scope-drift"
  | "traceability"
  | "risk-monitoring"
  | "change-management";

interface FeatureDefinition {
  key: FeatureKey;
  label: string;
  headline: string;
  description: string;
  highlights: string[];
  icon: typeof Activity;
}

const FEATURES: FeatureDefinition[] = [
  {
    key: "delivery-intelligence",
    label: "Delivery Intelligence",
    headline: "Portfolio health built from verified engineering activity.",
    description:
      "Replace manually compiled status decks with continuous telemetry across commits, PRs, Jira issues, Slack threads, and SOW milestones.",
    highlights: [
      "Live requirement verification progress",
      "Cross-repository & Jira velocity visibility",
      "PostgreSQL audit history on every state transition",
    ],
    icon: Activity,
  },
  {
    key: "scope-drift",
    label: "Scope Drift Detection",
    headline: "Catch unapproved work before sprint capacity disappears.",
    description:
      "Automatically compare incoming code and ticket updates against approved requirement baselines without flagging noise as false scope creep.",
    highlights: [
      "Detects unmapped GitHub PRs and Jira features",
      "Correlates informal Slack requests to scope baselines",
      "Human review states: Pending, Confirmed, Dismissed",
    ],
    icon: SlidersHorizontal,
  },
  {
    key: "traceability",
    label: "Requirement Traceability",
    headline: "Every requirement linked from contract clause to passing CI.",
    description:
      "Inspect full evidence completeness across Google Drive specs, Jira stories, GitHub pull requests, code reviews, and CI checks.",
    highlights: [
      "States: Fully Supported, Partial, Conflicting, No Evidence",
      "Page and section references preserved from SOW/BRD uploads",
      "Human sign-off required for formal verification",
    ],
    icon: Link2,
  },
  {
    key: "risk-monitoring",
    label: "Risk Monitoring",
    headline: "Transparent 9-factor delivery risk scoring with history.",
    description:
      "Quantify schedule slippage, requirement ambiguity, evidence gaps, unresolved blockers, and integration health with explainable mitigation.",
    highlights: [
      "Weighted breakdown per risk category",
      "Historical risk trend tracking per project",
      "Configurable outbound escalation triggers to n8n",
    ],
    icon: ShieldAlert,
  },
  {
    key: "change-management",
    label: "Change Management",
    headline: "Structured change control with advisory impact analysis.",
    description:
      "Route client or engineering scope expansions through formal scope, schedule, and cost impact review with role-based human approval.",
    highlights: [
      "Advisory AI impact analysis preserves human authority",
      "Linked Approval records & full decision history",
      "Automatic notifications & outbound n8n approval callbacks",
    ],
    icon: GitBranch,
  },
];

export function FeatureShowcaseSection() {
  const [selected, setSelected] = useState<FeatureKey>("delivery-intelligence");
  const [crSimulatedStatus, setCrSimulatedStatus] = useState<"SUBMITTED" | "APPROVED" | "REJECTED">(
    "SUBMITTED"
  );

  const active = FEATURES.find((f) => f.key === selected) ?? FEATURES[0];

  return (
    <section
      id="platform-demo"
      className="border-b border-white/[0.08] bg-[#080614] py-20 text-slate-100 lg:py-24"
    >
      <div className="mx-auto w-full max-w-[1760px] px-5 sm:px-8 lg:px-12 xl:px-16">
        <div className="max-w-2xl">
          <p className="font-mono text-xs uppercase tracking-[0.16em] text-indigo-300">
            Interactive Product Demonstration
          </p>
          <h2 className="mt-2 text-3xl font-semibold tracking-tight text-white sm:text-4xl">
            Inspect how REQSORA governs the entire delivery lifecycle.
          </h2>
        </div>

        {/* Horizontal Feature Selector */}
        <div
          className="mt-8 flex flex-wrap gap-2"
          role="tablist"
          aria-label="REQSORA capabilities"
        >
          {FEATURES.map((feat, idx) => {
            const Icon = feat.icon;
            const isActive = feat.key === selected;
            return (
              <button
                key={feat.key}
                type="button"
                role="tab"
                aria-selected={isActive}
                onClick={() => setSelected(feat.key)}
                className={cn(
                  "inline-flex items-center gap-2 rounded-full border px-4 py-2 text-xs font-medium transition-all",
                  isActive
                    ? "border-indigo-400/60 bg-indigo-600 text-white shadow-[0_0_24px_-6px_rgba(99,102,241,0.85)]"
                    : "border-white/10 bg-white/[0.03] text-slate-300 hover:border-white/25 hover:bg-white/[0.07] hover:text-white"
                )}
              >
                <span className="font-mono text-[10px] opacity-70">0{idx + 1}</span>
                <Icon className="h-3.5 w-3.5" />
                {feat.label}
              </button>
            );
          })}
        </div>

        {/* Split Layout */}
        <div className="mt-8 grid items-start gap-8 lg:grid-cols-12">
          {/* LEFT: Explanatory Content */}
          <div
            key={`desc-${active.key}`}
            className="reqsora-panel-enter space-y-5 rounded-2xl border border-white/[0.09] bg-[#0f0c20] p-6 lg:col-span-4"
          >
            <div className="inline-flex items-center gap-2 rounded-full border border-indigo-400/30 bg-indigo-500/15 px-3 py-1 text-xs font-medium text-indigo-200">
              <active.icon className="h-3.5 w-3.5" />
              {active.label}
            </div>
            <h3 className="text-xl font-semibold leading-snug text-white">{active.headline}</h3>
            <p className="text-sm leading-relaxed text-slate-300">{active.description}</p>
            <ul className="space-y-2.5 border-t border-white/[0.08] pt-4">
              {active.highlights.map((item) => (
                <li
                  key={item}
                  className="flex items-start gap-2 text-xs font-medium text-slate-200"
                >
                  <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-400" />
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </div>

          {/* RIGHT: Interactive Dark Glass Application Preview */}
          <div className="overflow-hidden rounded-2xl border border-white/[0.11] bg-[#0c091a] shadow-xl lg:col-span-8">
            <div className="flex items-center justify-between border-b border-white/[0.08] bg-white/[0.02] px-4 py-2.5">
              <div className="flex items-center gap-2">
                <span className="flex gap-1.5" aria-hidden="true">
                  <span className="h-2.5 w-2.5 rounded-full bg-white/15" />
                  <span className="h-2.5 w-2.5 rounded-full bg-white/15" />
                  <span className="h-2.5 w-2.5 rounded-full bg-white/15" />
                </span>
                <span className="ml-1 font-mono text-xs text-slate-300">
                  REQSORA · {active.label}
                </span>
              </div>
              <span className="rounded-full border border-white/10 bg-white/5 px-2.5 py-0.5 text-[10px] font-medium text-slate-300">
                Demonstration Workspace
              </span>
            </div>

            <div key={`preview-${active.key}`} className="reqsora-panel-enter p-5">
              {selected === "delivery-intelligence" && (
                <div className="space-y-4">
                  <div className="grid gap-3 sm:grid-cols-3">
                    <div className="rounded-xl border border-white/[0.08] bg-[#120e26] p-3.5">
                      <p className="text-[11px] uppercase tracking-wider text-slate-400">
                        Active Projects
                      </p>
                      <p className="mt-1 text-2xl font-semibold text-white">6</p>
                      <p className="text-xs text-slate-400">2 flagged for drift review</p>
                    </div>
                    <div className="rounded-xl border border-white/[0.08] bg-[#120e26] p-3.5">
                      <p className="text-[11px] uppercase tracking-wider text-slate-400">
                        Verified Requirements
                      </p>
                      <p className="mt-1 text-2xl font-semibold text-emerald-400">78%</p>
                      <p className="text-xs text-slate-400">42 / 54 evidence backed</p>
                    </div>
                    <div className="rounded-xl border border-white/[0.08] bg-[#120e26] p-3.5">
                      <p className="text-[11px] uppercase tracking-wider text-slate-400">
                        Synced Artifacts
                      </p>
                      <p className="mt-1 text-2xl font-semibold text-white">318</p>
                      <p className="text-xs text-slate-400">PRs, Issues, Docs, Signals</p>
                    </div>
                  </div>
                  <div className="overflow-x-auto rounded-xl border border-white/[0.08]">
                    <table className="w-full text-left text-xs">
                      <thead className="border-b border-white/[0.08] bg-white/[0.03] text-[11px] uppercase text-slate-400">
                        <tr>
                          <th className="px-3.5 py-2.5 font-medium">Project</th>
                          <th className="px-3.5 py-2.5 font-medium">Coverage</th>
                          <th className="px-3.5 py-2.5 font-medium">Drift</th>
                          <th className="px-3.5 py-2.5 font-medium">Risk</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-white/[0.06]">
                        <tr className="bg-indigo-500/[0.08]">
                          <td className="px-3.5 py-2.5 font-medium text-white">
                            Payments &amp; Identity Core
                          </td>
                          <td className="px-3.5 py-2.5 text-slate-300">19/22 (86%)</td>
                          <td className="px-3.5 py-2.5 font-medium text-amber-300">2 findings</td>
                          <td className="px-3.5 py-2.5 font-medium text-amber-300">High (74)</td>
                        </tr>
                        <tr>
                          <td className="px-3.5 py-2.5 font-medium text-white">
                            Clinical Data Warehouse v2
                          </td>
                          <td className="px-3.5 py-2.5 text-slate-300">18/19 (95%)</td>
                          <td className="px-3.5 py-2.5 text-emerald-400">0 findings</td>
                          <td className="px-3.5 py-2.5 text-emerald-400">Low (21)</td>
                        </tr>
                        <tr>
                          <td className="px-3.5 py-2.5 font-medium text-white">
                            Partner Onboarding API
                          </td>
                          <td className="px-3.5 py-2.5 text-slate-300">5/13 (38%)</td>
                          <td className="px-3.5 py-2.5 text-amber-300">1 finding</td>
                          <td className="px-3.5 py-2.5 text-slate-300">Medium (48)</td>
                        </tr>
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              {selected === "scope-drift" && (
                <div className="space-y-4">
                  <div className="rounded-xl border border-amber-400/30 bg-amber-500/[0.09] p-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <AlertTriangle className="h-4 w-4 text-amber-400" />
                        <span className="text-sm font-semibold text-white">
                          Unapproved Multi-Currency Subscription Module
                        </span>
                      </div>
                      <span className="rounded-full border border-amber-400/40 bg-amber-500/15 px-2.5 py-0.5 text-[11px] font-medium text-amber-200">
                        Confidence 91% · Pending Review
                      </span>
                    </div>
                    <p className="mt-2 text-xs leading-relaxed text-slate-300">
                      GitHub PR <code className="font-mono font-semibold text-white">#418</code>{" "}
                      and Jira ticket{" "}
                      <code className="font-mono font-semibold text-white">PAY-149</code>{" "}
                      introduce EUR/GBP recurring billing webhooks not present in approved SOW
                      baseline v3.
                    </p>
                  </div>
                  <div className="grid gap-3 sm:grid-cols-2">
                    <div className="rounded-xl border border-white/[0.08] bg-[#120e26] p-3.5 text-xs">
                      <p className="font-semibold text-white">Baseline Scope Checked</p>
                      <p className="mt-1 text-slate-300">
                        REQ-101 (SSO Auth), REQ-102 (USD Checkout), REQ-103 (Audit Trail)
                      </p>
                    </div>
                    <div className="rounded-xl border border-white/[0.08] bg-[#120e26] p-3.5 text-xs">
                      <p className="font-semibold text-white">Recommended Next Step</p>
                      <p className="mt-1 text-slate-300">
                        Create Change Request CR-042 for timeline/cost sign-off or dismiss if
                        internal refactor.
                      </p>
                    </div>
                  </div>
                </div>
              )}

              {selected === "traceability" && (
                <div className="overflow-x-auto rounded-xl border border-white/[0.08]">
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-white/[0.08] bg-white/[0.03] text-[11px] uppercase text-slate-400">
                      <tr>
                        <th className="px-3.5 py-2.5 font-medium">Requirement</th>
                        <th className="px-3.5 py-2.5 font-medium">Spec</th>
                        <th className="px-3.5 py-2.5 font-medium">Jira</th>
                        <th className="px-3.5 py-2.5 font-medium">GitHub / CI</th>
                        <th className="px-3.5 py-2.5 font-medium">State</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-white/[0.06]">
                      <tr>
                        <td className="px-3.5 py-3">
                          <span className="font-mono font-semibold text-indigo-300">REQ-101</span>
                          <p className="font-medium text-white">SAML 2.0 Authentication</p>
                        </td>
                        <td className="px-3.5 py-3">
                          <span className="inline-flex items-center gap-1.5 text-slate-300">
                            <GoogleDriveMark className="h-3.5 w-3.5" /> SOW p.4
                          </span>
                        </td>
                        <td className="px-3.5 py-3">
                          <span className="inline-flex items-center gap-1.5 text-slate-300">
                            <JiraMark className="h-3.5 w-3.5" /> AUTH-142
                          </span>
                        </td>
                        <td className="px-3.5 py-3">
                          <span className="inline-flex items-center gap-1.5 text-emerald-400">
                            <GitCommit className="h-3.5 w-3.5" /> PR #394 · CI Green
                          </span>
                        </td>
                        <td className="px-3.5 py-3">
                          <span className="rounded-full border border-emerald-400/30 bg-emerald-500/15 px-2 py-0.5 text-[10px] font-medium text-emerald-300">
                            Fully Supported
                          </span>
                        </td>
                      </tr>
                      <tr>
                        <td className="px-3.5 py-3">
                          <span className="font-mono font-semibold text-indigo-300">REQ-104</span>
                          <p className="font-medium text-white">PDF Compliance Export</p>
                        </td>
                        <td className="px-3.5 py-3">
                          <span className="inline-flex items-center gap-1.5 text-slate-300">
                            <GoogleDriveMark className="h-3.5 w-3.5" /> SRS p.11
                          </span>
                        </td>
                        <td className="px-3.5 py-3">
                          <span className="inline-flex items-center gap-1.5 text-slate-300">
                            <JiraMark className="h-3.5 w-3.5" /> REP-22
                          </span>
                        </td>
                        <td className="px-3.5 py-3 text-slate-500">No PR linked yet</td>
                        <td className="px-3.5 py-3">
                          <span className="rounded-full border border-indigo-400/30 bg-indigo-500/15 px-2 py-0.5 text-[10px] font-medium text-indigo-200">
                            Partially Supported
                          </span>
                        </td>
                      </tr>
                      <tr>
                        <td className="px-3.5 py-3">
                          <span className="font-mono font-semibold text-indigo-300">REQ-108</span>
                          <p className="font-medium text-white">Automated SOC2 Archiving</p>
                        </td>
                        <td className="px-3.5 py-3">
                          <span className="inline-flex items-center gap-1.5 text-slate-300">
                            <SlackMark className="h-3.5 w-3.5" /> #security
                          </span>
                        </td>
                        <td className="px-3.5 py-3 text-slate-500">—</td>
                        <td className="px-3.5 py-3 text-slate-500">—</td>
                        <td className="px-3.5 py-3">
                          <span className="rounded-full border border-rose-400/30 bg-rose-500/15 px-2 py-0.5 text-[10px] font-medium text-rose-200">
                            No Evidence
                          </span>
                        </td>
                      </tr>
                    </tbody>
                  </table>
                </div>
              )}

              {selected === "risk-monitoring" && (
                <div className="space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-white/[0.08] bg-[#120e26] p-4">
                    <div>
                      <p className="text-xs font-medium uppercase tracking-wider text-slate-400">
                        Composite 9-Factor Risk Score
                      </p>
                      <div className="mt-1 flex items-baseline gap-2">
                        <span className="text-3xl font-bold tabular-nums text-amber-300">74</span>
                        <span className="text-xs font-medium text-amber-200">
                          / 100 · HIGH RISK
                        </span>
                      </div>
                    </div>
                    <div className="flex items-center gap-1.5 text-xs text-slate-300">
                      <GitHubMark className="h-4 w-4 text-white" />
                      <span>Triggered notification &amp; n8n outbox readiness</span>
                    </div>
                  </div>
                  <div className="grid gap-3 sm:grid-cols-2">
                    {[
                      { factor: "Unmapped Scope Activity", score: 85, note: "PR #418 outside SOW" },
                      { factor: "Evidence Coverage Gap", score: 62, note: "3 reqs lack CI runs" },
                      { factor: "Approval Delay", score: 70, note: "CR-042 pending 4 days" },
                      { factor: "Schedule Proximity", score: 68, note: "Target launch in 12 days" },
                    ].map((item) => (
                      <div
                        key={item.factor}
                        className="rounded-xl border border-white/[0.08] bg-[#120e26] p-3"
                      >
                        <div className="flex items-center justify-between text-xs font-medium">
                          <span className="text-white">{item.factor}</span>
                          <span className="font-mono text-amber-300">{item.score}%</span>
                        </div>
                        <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-white/10">
                          <div
                            className="h-full rounded-full bg-amber-400"
                            style={{ width: `${item.score}%` }}
                          />
                        </div>
                        <p className="mt-1.5 text-[11px] text-slate-400">{item.note}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {selected === "change-management" && (
                <div className="space-y-4">
                  <div className="rounded-xl border border-white/[0.09] bg-[#120e26] p-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <span className="font-mono text-xs text-indigo-300">CR-042</span>
                        <h4 className="text-sm font-semibold text-white">
                          Add Multi-Currency Subscription Billing (EUR / GBP)
                        </h4>
                      </div>
                      <span
                        className={cn(
                          "rounded-full border px-2.5 py-0.5 text-xs font-medium",
                          crSimulatedStatus === "APPROVED" &&
                            "border-emerald-400/35 bg-emerald-500/15 text-emerald-300",
                          crSimulatedStatus === "REJECTED" &&
                            "border-rose-400/35 bg-rose-500/15 text-rose-200",
                          crSimulatedStatus === "SUBMITTED" &&
                            "border-indigo-400/35 bg-indigo-500/15 text-indigo-200"
                        )}
                      >
                        {crSimulatedStatus}
                      </span>
                    </div>
                    <div className="mt-3 grid gap-3 text-xs sm:grid-cols-3">
                      <div className="rounded-lg border border-white/[0.07] bg-[#0a0816] p-2.5">
                        <span className="text-slate-400">Scope Impact</span>
                        <p className="mt-0.5 font-medium text-white">+2 Billing Stories</p>
                      </div>
                      <div className="rounded-lg border border-white/[0.07] bg-[#0a0816] p-2.5">
                        <span className="text-slate-400">Schedule Impact</span>
                        <p className="mt-0.5 font-medium text-white">+5 Engineering Days</p>
                      </div>
                      <div className="rounded-lg border border-white/[0.07] bg-[#0a0816] p-2.5">
                        <span className="text-slate-400">Advisory AI Check</span>
                        <p className="mt-0.5 font-medium text-white">Impacts REQ-102</p>
                      </div>
                    </div>
                    <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-white/[0.08] pt-3">
                      <span className="text-[11px] text-slate-400">
                        Interactive demo decision (human authority required):
                      </span>
                      <div className="flex gap-2">
                        <button
                          type="button"
                          onClick={() => setCrSimulatedStatus("APPROVED")}
                          className="rounded-full bg-indigo-600 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-indigo-500"
                        >
                          Approve Change
                        </button>
                        <button
                          type="button"
                          onClick={() => setCrSimulatedStatus("REJECTED")}
                          className="rounded-full border border-white/15 px-3.5 py-1.5 text-xs font-medium text-slate-200 hover:bg-white/10"
                        >
                          Reject
                        </button>
                        {crSimulatedStatus !== "SUBMITTED" && (
                          <button
                            type="button"
                            onClick={() => setCrSimulatedStatus("SUBMITTED")}
                            className="rounded-md px-2 py-1.5 text-xs text-slate-400 hover:text-white"
                          >
                            Reset
                          </button>
                        )}
                      </div>
                    </div>
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
