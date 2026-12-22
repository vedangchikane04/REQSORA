import { Link } from "react-router-dom";
import { ArrowRight } from "lucide-react";
import { AnimatedDataFlowSection } from "@/components/marketing/AnimatedDataFlowSection";
import { ClosingCtaSection } from "@/components/marketing/ClosingCtaSection";
import { Button } from "@/components/ui/button";

export function HowItWorksPage() {
  const steps = [
    {
      num: "01",
      title: "Establish Tenant & Team Governance",
      body: "Register your organization workspace and assign team members with explicit roles (Owner, Admin, Project Manager, Member, or Viewer). Tenant isolation is enforced on every database query.",
    },
    {
      num: "02",
      title: "Ingest Contracts & Approve Requirement Baselines",
      body: "Upload SOW/BRD/SRS documents or sync Google Drive folders. REQSORA extracts, chunks, and indexes text while keeping human approval mandatory for every baseline requirement.",
    },
    {
      num: "03",
      title: "Synchronize Code, Tickets & Signals",
      body: "Connect GitHub, Jira Cloud, and Slack to ingest pull requests, CI checks, commits, issues, and discussion signals into the shared REQSORA evidence graph.",
    },
    {
      num: "04",
      title: "Detect Drift, Score Risks & Orchestrate Approvals",
      body: "Run Scope Intelligence and 9-factor Risk evaluations, route formal Change Requests, export audit-ready PDF reports, and deliver signed outbox events to your external n8n workflows.",
    },
  ];

  return (
    <div className="bg-[#070512] text-slate-100">
      <div className="mx-auto w-full max-w-[1760px] px-5 py-16 sm:px-8 lg:px-12 lg:py-24 xl:px-16">
        <p className="font-mono text-xs uppercase tracking-[0.16em] text-indigo-300">
          How It Works
        </p>
        <h1 className="mt-2.5 bg-gradient-to-b from-white to-slate-300 bg-clip-text text-3xl font-semibold tracking-tight text-transparent sm:text-5xl">
          From promised scope to verified execution.
        </h1>
        <p className="mt-4 max-w-2xl text-base leading-relaxed text-slate-300">
          REQSORA replaces fragmented spreadsheets and status guesses with an auditable
          evidence graph connecting requirements to engineering reality.
        </p>

        <div className="mt-10 grid gap-5 lg:grid-cols-2">
          {steps.map((s) => (
            <div
              key={s.num}
              className="flex flex-col gap-4 rounded-2xl border border-white/[0.09] bg-[#0f0c20]/90 p-6 sm:flex-row sm:items-start"
            >
              <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-indigo-400/30 bg-indigo-500/15 font-mono text-sm font-semibold text-indigo-200">
                {s.num}
              </span>
              <div>
                <h2 className="text-lg font-semibold text-white">{s.title}</h2>
                <p className="mt-1.5 text-sm leading-relaxed text-slate-300">{s.body}</p>
              </div>
            </div>
          ))}
        </div>

        <div className="mt-10 flex flex-wrap gap-3">
          <Link to="/register">
            <Button
              size="lg"
              className="gap-2 rounded-full bg-indigo-600 px-6 text-white shadow-[0_0_28px_-4px_rgba(99,102,241,0.75)] hover:bg-indigo-500"
            >
              Get Started with REQSORA
              <ArrowRight className="h-4 w-4" />
            </Button>
          </Link>
          <Link to="/integrations">
            <Button
              size="lg"
              variant="outline"
              className="rounded-full border-white/15 bg-white/[0.04] text-white hover:bg-white/10"
            >
              Explore Integrations
            </Button>
          </Link>
        </div>
      </div>

      <AnimatedDataFlowSection />
      <ClosingCtaSection />
    </div>
  );
}
