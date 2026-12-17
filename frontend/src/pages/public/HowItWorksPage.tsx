import { Link } from "react-router-dom";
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
      title: "Register Projects & Delivery Milestones",
      body: "Create projects with clear status, priority, start dates, and target dates. Track progress across your portfolio without fabricated metrics.",
    },
    {
      num: "03",
      title: "Capture Coded Requirements & Acceptance Criteria",
      body: "Break commitments down into uniquely coded requirements (e.g., REQ-101) with categories, priorities, acceptance criteria, and verification states.",
    },
    {
      num: "04",
      title: "Audit Every Change & Prepare for Automated Evidence (Phase 2)",
      body: "Every action generates an immutable audit log entry. As GitHub, Jira, Slack, and AI verification modules are enabled in Phase 2, evidence and risk detections attach directly to your existing requirements.",
    },
  ];

  return (
    <div className="mx-auto max-w-5xl px-4 py-16 sm:px-6 lg:px-8">
      <p className="text-xs font-semibold uppercase tracking-wider text-blue-600">How It Works</p>
      <h1 className="mt-2 text-3xl font-bold tracking-tight text-slate-900">
        From promised scope to verified execution.
      </h1>
      <p className="mt-3 max-w-2xl text-base text-slate-600">
        DeliveryGuard replaces fragmented spreadsheets and status guesses with an auditable
        delivery data model.
      </p>

      <div className="mt-10 space-y-5">
        {steps.map((s) => (
          <div
            key={s.num}
            className="flex flex-col gap-4 rounded-xl border border-slate-200 bg-white p-6 shadow-sm sm:flex-row sm:items-start"
          >
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-md bg-slate-900 font-mono text-sm font-semibold text-white">
              {s.num}
            </span>
            <div>
              <h2 className="text-lg font-semibold text-slate-900">{s.title}</h2>
              <p className="mt-1.5 text-sm leading-relaxed text-slate-600">{s.body}</p>
            </div>
          </div>
        ))}
      </div>

      <div className="mt-10">
        <Link to="/register">
          <Button size="lg">Get Started with DeliveryGuard</Button>
        </Link>
      </div>
    </div>
  );
}
