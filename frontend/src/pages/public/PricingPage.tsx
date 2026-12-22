import { Link } from "react-router-dom";
import { Check } from "lucide-react";
import { ClosingCtaSection } from "@/components/marketing/ClosingCtaSection";
import { Button } from "@/components/ui/button";

export function PricingPage() {
  const tiers = [
    {
      name: "Core Governance",
      price: "$0",
      period: "Self-Hosted Starter",
      desc: "For engineering teams establishing structured requirement & document governance.",
      features: [
        "Multi-tenant organizations & 5-role RBAC",
        "Projects, requirements approval & audit trail",
        "Document upload pipeline & local search",
        "Manual evidence linking & executive reports",
      ],
      cta: "Get Started",
      highlighted: false,
    },
    {
      name: "Growth Delivery",
      price: "$49",
      period: "per project / month",
      desc: "For software agencies & IT consultancies needing automated verification.",
      features: [
        "Everything in Core Governance",
        "GitHub App & Jira Cloud bidirectional evidence sync",
        "AI requirement analysis & evidence correlation",
        "Scope drift detection & 9-factor risk scoring",
      ],
      cta: "Create Workspace",
      highlighted: true,
    },
    {
      name: "Enterprise",
      price: "Custom",
      period: "annual agreement",
      desc: "For multi-unit delivery organizations with strict governance & compliance needs.",
      features: [
        "Everything in Growth Delivery",
        "Slack & Google Drive automated ingestion",
        "n8n outbound webhook outbox & signed callbacks",
        "Dedicated deployment, KMS encryption & SLA",
      ],
      cta: "Start Workspace",
      highlighted: false,
    },
  ];

  return (
    <div className="bg-[#070512] text-slate-100">
      <div className="mx-auto w-full max-w-[1760px] px-5 py-16 sm:px-8 lg:px-12 lg:py-24 xl:px-16">
        <div className="text-center">
          <p className="font-mono text-xs uppercase tracking-[0.16em] text-indigo-300">Pricing</p>
          <h1 className="mt-2.5 bg-gradient-to-b from-white to-slate-300 bg-clip-text text-3xl font-semibold tracking-tight text-transparent sm:text-5xl">
            Transparent plans aligned with your delivery maturity
          </h1>
          <p className="mx-auto mt-4 max-w-2xl text-base leading-relaxed text-slate-300">
            Start with core governance out of the box, then connect external repositories, issue
            trackers, AI models, and automation webhooks as your team scales.
          </p>
        </div>

        <div className="mt-12 grid gap-6 lg:grid-cols-3">
          {tiers.map((tier) => (
            <div
              key={tier.name}
              className={`flex flex-col justify-between rounded-2xl border p-6 ${
                tier.highlighted
                  ? "border-indigo-400/50 bg-[#14102b] text-white shadow-[0_0_50px_-14px_rgba(99,102,241,0.55)]"
                  : "border-white/[0.09] bg-[#0d0a1c]/90 text-slate-100"
              }`}
            >
              <div>
                <h2 className="text-lg font-semibold text-white">{tier.name}</h2>
                <div className="mt-3 flex items-baseline gap-2">
                  <span className="text-3xl font-semibold tracking-tight text-white">
                    {tier.price}
                  </span>
                  <span className="text-xs text-slate-400">{tier.period}</span>
                </div>
                <p className="mt-3 text-sm leading-relaxed text-slate-300">{tier.desc}</p>
                <ul className="mt-6 space-y-2.5">
                  {tier.features.map((feat) => (
                    <li key={feat} className="flex items-start gap-2 text-sm text-slate-200">
                      <Check
                        className={`mt-0.5 h-4 w-4 shrink-0 ${
                          tier.highlighted ? "text-indigo-300" : "text-indigo-400"
                        }`}
                      />
                      <span>{feat}</span>
                    </li>
                  ))}
                </ul>
              </div>

              <div className="mt-8">
                <Link to="/register">
                  <Button
                    className={`w-full rounded-full ${
                      tier.highlighted
                        ? "bg-indigo-600 text-white hover:bg-indigo-500"
                        : "border-white/15 bg-white/[0.05] text-white hover:bg-white/10"
                    }`}
                    variant={tier.highlighted ? "default" : "outline"}
                  >
                    {tier.cta}
                  </Button>
                </Link>
              </div>
            </div>
          ))}
        </div>
      </div>

      <ClosingCtaSection />
    </div>
  );
}
