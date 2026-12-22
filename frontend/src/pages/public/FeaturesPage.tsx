import { Link } from "react-router-dom";
import { ArrowRight, CheckCircle2, Layers, Shield } from "lucide-react";
import { ClosingCtaSection } from "@/components/marketing/ClosingCtaSection";
import { FeatureShowcaseSection } from "@/components/marketing/FeatureShowcaseSection";
import { Button } from "@/components/ui/button";

export function FeaturesPage() {
  const pillars = [
    {
      title: "Core Scope & Tenant Governance",
      badge: "Included",
      items: [
        "Multi-tenant organizations with instant workspace switching & 5-role RBAC",
        "Project lifecycle dashboards, target timelines & immutable PostgreSQL audit logs",
        "Structured requirements with formal baseline approval/rejection controls",
        "Document intelligence pipeline: PDF, DOCX, XLSX, CSV & TXT chunking and semantic search",
        "Requirement traceability matrix linking specs, PRs, commits, CI checks, Jira & Slack",
        "Scope drift review, 9-factor weighted risk scoring, Change Requests & PDF executive reports",
      ],
    },
    {
      title: "Ecosystem Connectors & Outbox Automation",
      badge: "Connect Your Stack",
      items: [
        "GitHub App installation, repository mapping, PR/review/commit/CI sync & signed webhooks",
        "Jira Cloud OAuth 2.0 integration, site/project mapping & incremental JQL issue sync",
        "Slack OAuth v2 channel mapping & advisory commitment signals (never auto-approves)",
        "Google Drive OAuth 2.0 folder mapping & native Google Docs/Sheets extraction",
        "Configurable AI intelligence providers (Gemini, OpenAI, or OpenAI-compatible endpoints)",
        "n8n outbound webhook outbox with HMAC signatures, retries & authenticated callbacks",
      ],
    },
  ];

  return (
    <div className="bg-[#070512] text-slate-100">
      <section className="border-b border-white/[0.08] bg-[radial-gradient(ellipse_at_top,_rgba(99,102,241,0.22),_transparent_62%),#070512] py-16 lg:py-24">
        <div className="mx-auto w-full max-w-[1760px] px-5 sm:px-8 lg:px-12 xl:px-16">
          <div className="max-w-3xl">
            <p className="font-mono text-xs uppercase tracking-[0.16em] text-indigo-300">
              Platform Capabilities
            </p>
            <h1 className="mt-2.5 bg-gradient-to-b from-white to-slate-300 bg-clip-text text-3xl font-semibold tracking-tight text-transparent sm:text-5xl">
              Accountable software delivery from contract baseline to production.
            </h1>
            <p className="mt-4 text-base leading-relaxed text-slate-300 sm:text-lg">
              REQSORA combines structured requirement baselines, cross-tool engineering
              evidence, and human-controlled change management into a single auditable platform.
            </p>
            <div className="mt-7 flex flex-wrap gap-3">
              <Link to="/register">
                <Button
                  size="lg"
                  className="gap-2 rounded-full bg-indigo-600 px-6 text-white shadow-[0_0_28px_-4px_rgba(99,102,241,0.75)] hover:bg-indigo-500"
                >
                  Get Started
                  <ArrowRight className="h-4 w-4" />
                </Button>
              </Link>
              <Link to="/integrations">
                <Button
                  size="lg"
                  variant="outline"
                  className="rounded-full border-white/15 bg-white/[0.04] text-white hover:bg-white/10"
                >
                  Inspect Integrations
                </Button>
              </Link>
            </div>
          </div>

          <div className="mt-12 grid gap-6 md:grid-cols-2">
            {pillars.map((section, idx) => (
              <div
                key={section.title}
                className="rounded-2xl border border-white/[0.1] bg-[#0f0c20]/90 p-6"
              >
                <div className="flex items-center justify-between border-b border-white/[0.08] pb-4">
                  <div className="flex items-center gap-2.5">
                    {idx === 0 ? (
                      <Shield className="h-4 w-4 text-emerald-400" />
                    ) : (
                      <Layers className="h-4 w-4 text-indigo-400" />
                    )}
                    <h2 className="text-base font-semibold text-white">{section.title}</h2>
                  </div>
                  <span className="rounded-full border border-white/10 bg-white/[0.05] px-2.5 py-0.5 text-xs font-medium text-slate-200">
                    {section.badge}
                  </span>
                </div>
                <ul className="mt-5 space-y-3">
                  {section.items.map((item) => (
                    <li key={item} className="flex items-start gap-2.5 text-sm text-slate-300">
                      <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
                      <span>{item}</span>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </div>
      </section>

      <FeatureShowcaseSection />
      <ClosingCtaSection />
    </div>
  );
}
