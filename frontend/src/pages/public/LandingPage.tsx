import { Link } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  ClipboardList,
  GitBranch,
  Lock,
  Shield,
  SlidersHorizontal,
  Workflow,
} from "lucide-react";
import { Button } from "@/components/ui/button";

export function LandingPage() {
  return (
    <div>
      {/* Hero */}
      <section className="border-b border-slate-200 bg-slate-50/70">
        <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8 lg:py-24">
          <div className="grid items-center gap-12 lg:grid-cols-12">
            <div className="lg:col-span-7">
              <div className="inline-flex items-center gap-2 rounded-full border border-slate-200 bg-white px-3 py-1 text-xs font-medium text-slate-700 shadow-sm">
                <span className="h-2 w-2 rounded-full bg-blue-600" />
                DeliveryGuard Foundation · Multi-Tenant Scope &amp; Requirement Governance
              </div>
              <h1 className="mt-5 text-3xl font-bold tracking-tight text-slate-900 sm:text-5xl sm:leading-[1.12]">
                Know What&apos;s Being Delivered. Not Just What&apos;s Being Reported.
              </h1>
              <p className="mt-5 max-w-2xl text-base leading-relaxed text-slate-600 sm:text-lg">
                DeliveryGuard connects project requirements with real development activity to
                identify scope changes, missing evidence and delivery risks before they become
                expensive problems.
              </p>
              <div className="mt-8 flex flex-wrap items-center gap-3">
                <Link to="/register">
                  <Button size="lg" className="gap-2">
                    Get Started
                    <ArrowRight className="h-4 w-4" />
                  </Button>
                </Link>
                <Link to="/features">
                  <Button size="lg" variant="outline">
                    Explore Platform
                  </Button>
                </Link>
              </div>
              <p className="mt-4 text-xs text-slate-500">
                Available now: Multi-tenant organizations, RBAC, project &amp; requirement
                governance, and immutable audit history. External integrations &amp; AI verification
                roll out in Phase 2.
              </p>
            </div>

            {/* Structured Delivery Governance Overview Card */}
            <div className="lg:col-span-5">
              <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
                <div className="flex items-center justify-between border-b border-slate-100 pb-4">
                  <div>
                    <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                      Delivery Governance Architecture
                    </p>
                    <p className="mt-0.5 text-sm font-semibold text-slate-900">
                      Requirement-to-Delivery Lifecycle
                    </p>
                  </div>
                  <span className="rounded bg-blue-50 px-2 py-0.5 text-xs font-medium text-blue-700">
                    Phase 1 Core Live
                  </span>
                </div>

                <div className="mt-4 space-y-3">
                  {[
                    {
                      stage: "1. Promised Scope Baseline",
                      detail: "Structured requirements, acceptance criteria & priority controls.",
                      status: "Live in Phase 1",
                      live: true,
                    },
                    {
                      stage: "2. Organization & Audit Governance",
                      detail: "Tenant-isolated workspaces, RBAC roles & PostgreSQL audit trail.",
                      status: "Live in Phase 1",
                      live: true,
                    },
                    {
                      stage: "3. Code & Ticket Ingestion",
                      detail: "GitHub PRs, Jira issues & Slack commitments correlation.",
                      status: "Planned Phase 2",
                      live: false,
                    },
                    {
                      stage: "4. Automated Risk & Approvals",
                      detail: "AI evidence verification & human-approved corrective actions.",
                      status: "Planned Phase 2",
                      live: false,
                    },
                  ].map((item) => (
                    <div
                      key={item.stage}
                      className="flex items-start justify-between gap-3 rounded-lg border border-slate-200/80 bg-slate-50/70 p-3"
                    >
                      <div>
                        <p className="text-sm font-medium text-slate-900">{item.stage}</p>
                        <p className="mt-0.5 text-xs text-slate-600">{item.detail}</p>
                      </div>
                      <span
                        className={
                          item.live
                            ? "shrink-0 rounded border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700"
                            : "shrink-0 rounded border border-slate-200 bg-white px-2 py-0.5 text-[11px] font-medium text-slate-600"
                        }
                      >
                        {item.status}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* The Delivery Visibility Problem */}
      <section className="border-b border-slate-200 py-16 lg:py-20">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="max-w-2xl">
            <p className="text-xs font-semibold uppercase tracking-wider text-blue-600">
              The Delivery Visibility Problem
            </p>
            <h2 className="mt-2 text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
              Status meetings report confidence. Engineering reality tells the truth.
            </h2>
            <p className="mt-3 text-base text-slate-600">
              Software agencies, IT consultancies, and product teams lose margin and trust when
              promised deliverables drift silently from what teams are actually implementing.
            </p>
          </div>
          <div className="mt-10 grid gap-6 md:grid-cols-3">
            {[
              {
                title: "Silent Scope Creep",
                desc: "Ad-hoc client requests in meetings or chat bypass formal change control and erode delivery timelines.",
              },
              {
                title: "Unverified Completion",
                desc: "Tasks marked 'Done' in trackers without corresponding implementation evidence or acceptance verification.",
              },
              {
                title: "Late Risk Discovery",
                desc: "Missing requirements and blocked dependencies surface days before launch instead of weeks earlier.",
              },
            ].map((card) => (
              <div
                key={card.title}
                className="rounded-lg border border-slate-200 bg-white p-6 shadow-sm"
              >
                <h3 className="text-base font-semibold text-slate-900">{card.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-600">{card.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* How DeliveryGuard Works */}
      <section className="border-b border-slate-200 bg-slate-50/70 py-16 lg:py-20">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="max-w-2xl">
            <p className="text-xs font-semibold uppercase tracking-wider text-blue-600">
              How DeliveryGuard Works
            </p>
            <h2 className="mt-2 text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
              A single system of record from requirement baseline to verified delivery.
            </h2>
          </div>
          <div className="mt-10 grid gap-6 md:grid-cols-4">
            {[
              {
                step: "01",
                title: "Structure Organizations & Projects",
                desc: "Isolate client and internal initiatives with role-based permissions and timelines.",
              },
              {
                step: "02",
                title: "Define Requirements & Criteria",
                desc: "Capture coded requirements, categories, priorities, and clear acceptance criteria.",
              },
              {
                step: "03",
                title: "Correlate Activity (Phase 2)",
                desc: "Connect GitHub, Jira, and Slack to verify code evidence against every requirement.",
              },
              {
                step: "04",
                title: "Approve Corrective Actions (Phase 2)",
                desc: "Detect delivery risks early and execute controlled actions with human approval.",
              },
            ].map((item) => (
              <div
                key={item.step}
                className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm"
              >
                <span className="font-mono text-xs font-semibold text-blue-600">{item.step}</span>
                <h3 className="mt-2 text-sm font-semibold text-slate-900">{item.title}</h3>
                <p className="mt-1.5 text-sm text-slate-600">{item.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Core Platform Capabilities (5 requested domains) */}
      <section className="border-b border-slate-200 py-16 lg:py-20">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="max-w-2xl">
            <p className="text-xs font-semibold uppercase tracking-wider text-blue-600">
              Platform Capabilities
            </p>
            <h2 className="mt-2 text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
              Built for engineering leaders who need evidence, not guesswork.
            </h2>
          </div>

          <div className="mt-10 grid gap-6 md:grid-cols-2 lg:grid-cols-3">
            {[
              {
                icon: SlidersHorizontal,
                title: "Scope Intelligence",
                status: "Foundation Ready · Phase 2 Engine",
                desc: "Baseline scope versions and automatically flag unapproved additions or removals before engineering hours drift.",
              },
              {
                icon: ClipboardList,
                title: "Requirement Verification",
                status: "CRUD Live in Phase 1",
                desc: "Manage requirement codes, acceptance criteria, and verification states from Not Started through Verified.",
              },
              {
                icon: Activity,
                title: "Development Activity Monitoring",
                status: "Planned Phase 2",
                desc: "Correlate commits, pull requests, and issue transitions directly to promised deliverables without manual chasing.",
              },
              {
                icon: AlertTriangle,
                title: "Risk Intelligence",
                status: "Planned Phase 2",
                desc: "Surface stalled requirements, missing implementation evidence, and approaching target dates with zero fabricated metrics.",
              },
              {
                icon: Workflow,
                title: "Controlled Corrective Actions",
                status: "Planned Phase 2",
                desc: "Recommend remediation steps and enforce human-in-the-loop approvals before automated notifications or updates run.",
              },
              {
                icon: CheckCircle2,
                title: "Immutable Audit History",
                status: "Live in Phase 1",
                desc: "Every organization, project, requirement, and auth event is logged in PostgreSQL for executive and compliance visibility.",
              },
            ].map((cap) => (
              <div
                key={cap.title}
                className="flex flex-col justify-between rounded-lg border border-slate-200 bg-white p-6 shadow-sm"
              >
                <div>
                  <div className="flex items-center justify-between">
                    <div className="flex h-9 w-9 items-center justify-center rounded-md border border-slate-200 bg-slate-50 text-slate-700">
                      <cap.icon className="h-4 w-4" />
                    </div>
                    <span className="rounded border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] font-medium text-slate-600">
                      {cap.status}
                    </span>
                  </div>
                  <h3 className="mt-4 text-base font-semibold text-slate-900">{cap.title}</h3>
                  <p className="mt-2 text-sm leading-relaxed text-slate-600">{cap.desc}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Supported Integrations (explicitly distinguishing planned vs active) */}
      <section className="border-b border-slate-200 bg-slate-50/70 py-16 lg:py-20">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-blue-600">
                Integration Roadmap
              </p>
              <h2 className="mt-2 text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
                Designed for your engineering stack
              </h2>
              <p className="mt-2 max-w-2xl text-sm text-slate-600">
                Phase 1 delivers the core workspace and normalized database schema. External
                connectors below are scheduled for Phase 2 and are not yet active.
              </p>
            </div>
            <Link to="/integrations">
              <Button variant="outline" size="sm">
                View Integration Roadmap
              </Button>
            </Link>
          </div>

          <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[
              { name: "GitHub", role: "PRs, commits & CI evidence", phase: "Planned · Phase 2" },
              { name: "Jira", role: "Issue & sprint sync", phase: "Planned · Phase 2" },
              { name: "Slack", role: "Commitment & scope signals", phase: "Planned · Phase 2" },
              { name: "Google Drive", role: "SOW & PRD ingestion", phase: "Planned · Phase 2" },
            ].map((item) => (
              <div
                key={item.name}
                className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm"
              >
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-slate-900">{item.name}</span>
                  <GitBranch className="h-4 w-4 text-slate-400" />
                </div>
                <p className="mt-1.5 text-sm text-slate-600">{item.role}</p>
                <span className="mt-3 inline-block rounded border border-amber-200 bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-700">
                  {item.phase}
                </span>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Security & Privacy */}
      <section className="border-b border-slate-200 py-16 lg:py-20">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="grid gap-8 rounded-xl border border-slate-200 bg-slate-900 p-8 text-white lg:grid-cols-12 lg:p-10">
            <div className="lg:col-span-5">
              <div className="flex h-10 w-10 items-center justify-center rounded-md bg-slate-800 text-blue-400">
                <Lock className="h-5 w-5" />
              </div>
              <h2 className="mt-4 text-2xl font-bold tracking-tight">
                Enterprise Security &amp; Tenant Isolation
              </h2>
              <p className="mt-3 text-sm leading-relaxed text-slate-300">
                Built from day one with strict backend tenant isolation, Argon2id password hashing,
                role-based access control, and full PostgreSQL audit logging.
              </p>
            </div>
            <div className="grid gap-4 sm:grid-cols-2 lg:col-span-7">
              {[
                {
                  title: "Backend-Enforced Isolation",
                  desc: "Every project, requirement, and activity query validates organization membership on the server.",
                },
                {
                  title: "Argon2id + JWT Auth",
                  desc: "Modern password hashing and signed bearer tokens with configurable expiration.",
                },
                {
                  title: "Granular RBAC",
                  desc: "Five distinct roles (Owner, Admin, Project Manager, Member, Viewer) enforced per endpoint.",
                },
                {
                  title: "Full Audit Trail",
                  desc: "Immutable records of workspace creation, project updates, requirement changes, and auth events.",
                },
              ].map((sec) => (
                <div key={sec.title} className="rounded-lg border border-slate-800 bg-slate-950/60 p-4">
                  <div className="flex items-center gap-2 text-sm font-semibold text-white">
                    <Shield className="h-4 w-4 text-blue-400" />
                    {sec.title}
                  </div>
                  <p className="mt-1.5 text-xs leading-relaxed text-slate-400">{sec.desc}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* Final CTA */}
      <section className="py-16 lg:py-20">
        <div className="mx-auto max-w-4xl px-4 text-center sm:px-6 lg:px-8">
          <h2 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
            Bring verifiable clarity to your software delivery pipeline.
          </h2>
          <p className="mx-auto mt-3 max-w-2xl text-base text-slate-600">
            Create your organization workspace today to manage projects, formalize requirements,
            and establish an auditable baseline for your delivery teams.
          </p>
          <div className="mt-7 flex flex-wrap justify-center gap-3">
            <Link to="/register">
              <Button size="lg">Get Started Free</Button>
            </Link>
            <Link to="/login">
              <Button size="lg" variant="outline">
                Sign In to Workspace
              </Button>
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
}
