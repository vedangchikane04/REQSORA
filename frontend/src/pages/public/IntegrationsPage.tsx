import { Link } from "react-router-dom";
import { Info } from "lucide-react";
import { Button } from "@/components/ui/button";

export function IntegrationsPage() {
  const integrations = [
    {
      name: "GitHub",
      category: "Source Control & CI",
      status: "Planned (Phase 2)",
      details:
        "GitHub App installation, repository selection, webhook ingestion for commits and pull requests, merge status tracking, and CI test evidence linking.",
    },
    {
      name: "Jira",
      category: "Issue Tracking",
      status: "Planned (Phase 2)",
      details:
        "OAuth 2.0 connection, bidirectional issue synchronization, and automated requirement-to-ticket mapping.",
    },
    {
      name: "Slack",
      category: "Client & Team Signals",
      status: "Planned (Phase 2)",
      details:
        "Authorized channel monitoring to flag informal client requests, scope expansions, and delivery commitments.",
    },
    {
      name: "Google Drive",
      category: "Requirements & SOWs",
      status: "Planned (Phase 2)",
      details:
        "Document ingestion for Statements of Work and PRDs to feed AI requirement extraction.",
    },
    {
      name: "n8n Workflow Automation",
      category: "Controlled Actions",
      status: "Planned (Phase 2)",
      details:
        "Human-approved event orchestration, stakeholder notifications, escalations, and weekly delivery summaries.",
    },
  ];

  return (
    <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 lg:px-8">
      <p className="text-xs font-semibold uppercase tracking-wider text-blue-600">Integrations</p>
      <h1 className="mt-2 text-3xl font-bold tracking-tight text-slate-900">
        Planned ecosystem connectors
      </h1>

      <div className="mt-5 flex items-start gap-3 rounded-lg border border-blue-200 bg-blue-50/70 p-4 text-sm text-blue-900">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-blue-700" />
        <p>
          <strong>Phase 1 Transparency Notice:</strong> External integrations are intentionally not
          enabled in Phase 1. The underlying database schema (`development_events`, `pull_requests`,
          `project_tasks`, `requirement_evidence`, `approvals`) is already provisioned so Phase 2
          connectors attach cleanly without schema rewrites.
        </p>
      </div>

      <div className="mt-8 grid gap-5 md:grid-cols-2">
        {integrations.map((item) => (
          <div
            key={item.name}
            className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm"
          >
            <div className="flex items-center justify-between">
              <div>
                <p className="text-xs font-medium uppercase tracking-wider text-slate-400">
                  {item.category}
                </p>
                <h2 className="mt-0.5 text-lg font-semibold text-slate-900">{item.name}</h2>
              </div>
              <span className="rounded border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-xs font-medium text-amber-700">
                {item.status}
              </span>
            </div>
            <p className="mt-3 text-sm leading-relaxed text-slate-600">{item.details}</p>
          </div>
        ))}
      </div>

      <div className="mt-10">
        <Link to="/register">
          <Button>Start Building Your Foundation</Button>
        </Link>
      </div>
    </div>
  );
}
