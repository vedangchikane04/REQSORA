import { Link } from "react-router-dom";
import { CheckCircle2, Clock } from "lucide-react";
import { Button } from "@/components/ui/button";

export function FeaturesPage() {
  const sections = [
    {
      title: "Available Today (Phase 1 Foundation)",
      badge: "Live",
      items: [
        "Multi-tenant organizations with instant workspace switching",
        "Role-based access control (Owner, Admin, Project Manager, Member, Viewer)",
        "Project lifecycle CRUD with status, priority, timelines, search, filtering & sorting",
        "Structured requirements foundation with requirement codes, categories, acceptance criteria, and 8 verification statuses",
        "Real-time organization and project audit logs backed by PostgreSQL",
        "Honest delivery health dashboard computed strictly from persistent records",
      ],
    },
    {
      title: "Scheduled Next (Phase 2+ Intelligence & Automation)",
      badge: "Planned",
      items: [
        "GitHub App webhooks for pull requests, commits, and CI test evidence",
        "Jira OAuth issue synchronization and requirement-to-ticket mapping",
        "Slack channel monitoring for informal client commitments & scope creep signals",
        "AI requirement extraction from SOW/PRD documents and semantic evidence matching",
        "Automated risk detection and n8n human-approved corrective action workflows",
      ],
    },
  ];

  return (
    <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 lg:px-8">
      <div className="max-w-2xl">
        <p className="text-xs font-semibold uppercase tracking-wider text-blue-600">Features</p>
        <h1 className="mt-2 text-3xl font-bold tracking-tight text-slate-900">
          Enterprise delivery governance built in disciplined phases.
        </h1>
        <p className="mt-3 text-base text-slate-600">
          We distinguish clearly between capabilities active in the current release and upcoming
          intelligence modules.
        </p>
      </div>

      <div className="mt-10 grid gap-8 md:grid-cols-2">
        {sections.map((section) => (
          <div
            key={section.title}
            className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm"
          >
            <div className="flex items-center justify-between border-b border-slate-100 pb-4">
              <h2 className="text-lg font-semibold text-slate-900">{section.title}</h2>
              <span
                className={
                  section.badge === "Live"
                    ? "rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700"
                    : "rounded-full bg-amber-50 px-2.5 py-0.5 text-xs font-medium text-amber-700"
                }
              >
                {section.badge}
              </span>
            </div>
            <ul className="mt-5 space-y-3">
              {section.items.map((item) => (
                <li key={item} className="flex items-start gap-2.5 text-sm text-slate-700">
                  {section.badge === "Live" ? (
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
                  ) : (
                    <Clock className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
                  )}
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>

      <div className="mt-12 flex gap-3">
        <Link to="/register">
          <Button>Create Workspace</Button>
        </Link>
        <Link to="/how-it-works">
          <Button variant="outline">See How It Works</Button>
        </Link>
      </div>
    </div>
  );
}
