import { useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  FileWarning,
  GitPullRequest,
  RotateCcw,
  ShieldAlert,
  Sparkles,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { GitHubMark, JiraMark, SlackMark } from "@/components/marketing/BrandIcons";

type DemoReviewState = "pending" | "confirmed" | "linked" | "dismissed";

export function ScopeDriftDemoSection() {
  const [reviewState, setReviewState] = useState<DemoReviewState>("pending");

  return (
    <section className="border-b border-white/[0.08] bg-[#0a0818] py-20 text-slate-100 lg:py-24">
      <div className="mx-auto w-full max-w-[1760px] px-5 sm:px-8 lg:px-12 xl:px-16">
        <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-end">
          <div className="max-w-2xl">
            <p className="font-mono text-xs uppercase tracking-[0.16em] text-indigo-300">
              Scope Drift Scenario · Demonstration Data
            </p>
            <h2 className="mt-2 text-3xl font-semibold tracking-tight text-white sm:text-4xl">
              Spot unapproved engineering work before it derails delivery.
            </h2>
            <p className="mt-3 text-sm leading-relaxed text-slate-300 sm:text-base">
              Interact with a realistic scope drift review flow. REQSORA never labels every
              unmatched commit as scope creep automatically — stakeholders review the evidence and
              decide.
            </p>
          </div>
          <span className="inline-flex shrink-0 items-center gap-1.5 self-start rounded-full border border-indigo-400/30 bg-indigo-500/10 px-3 py-1 text-xs font-medium text-indigo-200">
            <Sparkles className="h-3.5 w-3.5 text-indigo-300" />
            Interactive Demonstration Data
          </span>
        </div>

        <div className="mt-10 grid gap-6 lg:grid-cols-12">
          {/* Left Column: Approved Requirement + Incoming Evidence */}
          <div className="space-y-4 lg:col-span-5">
            {/* Approved Requirement */}
            <div className="rounded-2xl border border-emerald-400/25 bg-[#0f0c20] p-5">
              <div className="flex items-center justify-between">
                <span className="font-mono text-xs font-semibold text-emerald-300">
                  APPROVED REQUIREMENT · REQ-101
                </span>
                <span className="rounded-full border border-emerald-400/30 bg-emerald-500/15 px-2.5 py-0.5 text-[11px] font-medium text-emerald-300">
                  Baseline Locked
                </span>
              </div>
              <h3 className="mt-2 text-base font-semibold text-white">
                Implement secure user authentication
              </h3>
              <p className="mt-1 text-xs leading-relaxed text-slate-300">
                Acceptance criteria: SAML 2.0 SSO login, MFA verification, and Argon2id password
                fallback scoped to organization tenants.
              </p>

              <div className="mt-4 space-y-2 border-t border-white/[0.08] pt-3">
                <p className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
                  Matched Incoming Evidence
                </p>
                <div className="flex items-center gap-2 text-xs text-slate-200">
                  <GitHubMark className="h-3.5 w-3.5 text-white" />
                  <span>GitHub PR #394 · SAML callback &amp; MFA tests</span>
                </div>
                <div className="flex items-center gap-2 text-xs text-slate-200">
                  <JiraMark className="h-3.5 w-3.5" />
                  <span>Jira AUTH-88 · Configure tenant IdP metadata</span>
                </div>
                <div className="flex items-center gap-2 text-xs text-slate-200">
                  <SlackMark className="h-3.5 w-3.5" />
                  <span>Slack #eng-security · Pen-test token expiry verified</span>
                </div>
              </div>
            </div>

            {/* Incoming Unmatched Developer Activity */}
            <div className="rounded-2xl border border-amber-400/35 bg-amber-500/[0.08] p-5">
              <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-amber-300">
                <GitPullRequest className="h-4 w-4 text-amber-400" />
                Incoming Unmapped Engineering Activity
              </div>
              <p className="mt-2 text-sm font-semibold text-white">
                GitHub PR #418 · Implement multi-currency Stripe subscription webhooks &amp;
                automated proration invoices
              </p>
              <p className="mt-1 text-xs leading-relaxed text-slate-300">
                Triggered alongside a Slack message in{" "}
                <code className="font-mono text-amber-200">#client-chat</code> asking for &ldquo;quick
                EU VAT invoicing before launch&rdquo;.
              </p>
            </div>
          </div>

          {/* Right Column: Detection Output & Interactive Review Panel */}
          <div className="rounded-2xl border border-white/[0.11] bg-[#0f0c20] p-6 shadow-xl lg:col-span-7">
            <div className="flex flex-wrap items-start justify-between gap-3 border-b border-white/[0.08] pb-4">
              <div>
                <div className="flex items-center gap-2">
                  <FileWarning className="h-4 w-4 text-amber-400" />
                  <span className="font-mono text-xs font-semibold uppercase tracking-wider text-amber-300">
                    Potential Scope Drift Detected
                  </span>
                </div>
                <h3 className="mt-1 text-lg font-semibold text-white">
                  Unapproved Billing Expansion Outside REQ-101 Baseline
                </h3>
              </div>
              <span
                className={cn(
                  "rounded-full border px-2.5 py-0.5 text-xs font-medium",
                  reviewState === "pending" &&
                    "border-amber-400/35 bg-amber-500/15 text-amber-200",
                  reviewState === "confirmed" &&
                    "border-rose-400/35 bg-rose-500/15 text-rose-200",
                  reviewState === "linked" &&
                    "border-indigo-400/35 bg-indigo-500/15 text-indigo-200",
                  reviewState === "dismissed" &&
                    "border-white/15 bg-white/5 text-slate-300"
                )}
              >
                {reviewState === "pending" && "Pending Human Review"}
                {reviewState === "confirmed" && "Confirmed Drift → CR-042 Drafted"}
                {reviewState === "linked" && "Linked to Approved Requirement"}
                {reviewState === "dismissed" && "Dismissed by Reviewer"}
              </span>
            </div>

            <div className="mt-4 grid gap-3 sm:grid-cols-2">
              <div className="rounded-xl border border-white/[0.08] bg-[#090714] p-3.5">
                <p className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
                  Affected Activity
                </p>
                <p className="mt-1 text-xs font-medium text-white">
                  PR #418 (+1,420 LOC across 14 files) · Branch{" "}
                  <code className="font-mono text-indigo-300">feat/billing-webhooks</code>
                </p>
              </div>
              <div className="rounded-xl border border-rose-500/25 bg-rose-500/[0.08] p-3.5">
                <p className="text-[11px] font-medium uppercase tracking-wider text-rose-300">
                  Risk Level
                </p>
                <div className="mt-1 flex items-center gap-1.5 text-xs font-semibold text-rose-200">
                  <ShieldAlert className="h-4 w-4 text-rose-400" />
                  HIGH (Score 78/100 · +4 days schedule impact)
                </div>
              </div>
            </div>

            <div className="mt-4 rounded-xl border border-white/[0.08] bg-[#090714] p-4">
              <p className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
                Supporting Evidence &amp; Baseline Gap
              </p>
              <ul className="mt-2 space-y-1.5 text-xs text-slate-300">
                <li className="flex items-start gap-2">
                  <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-400" />
                  <span>
                    No approved requirement or Google Drive SOW section references Stripe VAT/billing
                    webhooks.
                  </span>
                </li>
                <li className="flex items-start gap-2">
                  <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-400" />
                  <span>
                    Slack signal cannot authorize scope expansion under REQSORA governance
                    policy.
                  </span>
                </li>
              </ul>
            </div>

            <div className="mt-4 rounded-xl border border-indigo-400/25 bg-indigo-500/[0.09] p-4">
              <p className="text-[11px] font-medium uppercase tracking-wider text-indigo-300">
                Suggested Next Action
              </p>
              <p className="mt-1 text-xs leading-relaxed text-slate-200">
                Confirm scope drift to generate Change Request{" "}
                <code className="font-mono text-indigo-200">CR-042</code> for client/PM sign-off,
                map PR #418 to an approved billing requirement, or dismiss if intentionally
                authorized as refactoring.
              </p>
            </div>

            {/* Interactive Demo Review Controls */}
            <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-white/[0.08] pt-4">
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={() => setReviewState("confirmed")}
                  className={cn(
                    "inline-flex items-center gap-1.5 rounded-full px-4 py-2 text-xs font-medium transition-colors",
                    reviewState === "confirmed"
                      ? "bg-rose-600 text-white"
                      : "bg-indigo-600 text-white hover:bg-indigo-500"
                  )}
                >
                  Confirm Scope Drift &amp; Draft CR
                </button>
                <button
                  type="button"
                  onClick={() => setReviewState("linked")}
                  className="rounded-full border border-white/15 bg-white/[0.04] px-3.5 py-2 text-xs font-medium text-slate-200 hover:bg-white/[0.09]"
                >
                  Link to Requirement
                </button>
                <button
                  type="button"
                  onClick={() => setReviewState("dismissed")}
                  className="rounded-full border border-white/15 bg-white/[0.04] px-3.5 py-2 text-xs font-medium text-slate-300 hover:bg-white/[0.09]"
                >
                  Dismiss
                </button>
              </div>
              {reviewState !== "pending" && (
                <button
                  type="button"
                  onClick={() => setReviewState("pending")}
                  className="inline-flex items-center gap-1 text-xs font-medium text-slate-400 hover:text-white"
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                  Reset Demo
                </button>
              )}
            </div>

            {reviewState === "confirmed" && (
              <div className="reqsora-panel-enter mt-3 flex items-center gap-2 rounded-lg border border-emerald-400/30 bg-emerald-500/15 px-3 py-2 text-xs text-emerald-200">
                <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
                <span>
                  Demo result: Finding confirmed and queued for Change Request CR-042 approval
                  routing.
                </span>
              </div>
            )}
          </div>
        </div>
      </div>
    </section>
  );
}
