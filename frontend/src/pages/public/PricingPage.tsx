import { Link } from "react-router-dom";
import { Check } from "lucide-react";
import { Button } from "@/components/ui/button";

export function PricingPage() {
  const tiers = [
    {
      name: "Foundation",
      price: "$0",
      period: "Phase 1 Early Access",
      desc: "For engineering teams establishing structured requirement & project governance.",
      features: [
        "Multi-tenant organizations",
        "Unlimited projects & requirements",
        "Role-based access control (5 roles)",
        "Full PostgreSQL audit trail",
      ],
      cta: "Get Started",
      highlighted: false,
    },
    {
      name: "Growth Delivery",
      price: "$49",
      period: "per project / month (Phase 2)",
      desc: "For software agencies & IT service providers needing automated verification.",
      features: [
        "Everything in Foundation",
        "GitHub & Jira integration (Phase 2)",
        "AI requirement & evidence matching (Phase 2)",
        "Scope drift & risk detection alerts (Phase 2)",
      ],
      cta: "Start with Foundation",
      highlighted: true,
    },
    {
      name: "Enterprise",
      price: "Custom",
      period: "annual agreement",
      desc: "For multi-unit delivery organizations with strict governance & compliance needs.",
      features: [
        "Everything in Growth Delivery",
        "Slack & Google Drive signals (Phase 2)",
        "n8n controlled corrective workflows (Phase 2)",
        "Dedicated deployment & SLA options",
      ],
      cta: "Create Workspace",
      highlighted: false,
    },
  ];

  return (
    <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 lg:px-8">
      <div className="text-center">
        <p className="text-xs font-semibold uppercase tracking-wider text-blue-600">Pricing</p>
        <h1 className="mt-2 text-3xl font-bold tracking-tight text-slate-900">
          Transparent plans aligned with your delivery maturity
        </h1>
        <p className="mx-auto mt-3 max-w-2xl text-base text-slate-600">
          Begin immediately with the Phase 1 Core Foundation at zero cost while preparing your
          repositories and requirement baselines for Phase 2 intelligence.
        </p>
      </div>

      <div className="mt-12 grid gap-6 lg:grid-cols-3">
        {tiers.map((tier) => (
          <div
            key={tier.name}
            className={`flex flex-col justify-between rounded-xl border p-6 shadow-sm ${
              tier.highlighted
                ? "border-blue-600 bg-slate-900 text-white"
                : "border-slate-200 bg-white text-slate-900"
            }`}
          >
            <div>
              <h2 className="text-lg font-semibold">{tier.name}</h2>
              <div className="mt-3 flex items-baseline gap-2">
                <span className="text-3xl font-bold">{tier.price}</span>
                <span
                  className={`text-xs ${tier.highlighted ? "text-slate-300" : "text-slate-500"}`}
                >
                  {tier.period}
                </span>
              </div>
              <p
                className={`mt-3 text-sm ${tier.highlighted ? "text-slate-300" : "text-slate-600"}`}
              >
                {tier.desc}
              </p>
              <ul className="mt-6 space-y-2.5">
                {tier.features.map((feat) => (
                  <li key={feat} className="flex items-start gap-2 text-sm">
                    <Check
                      className={`mt-0.5 h-4 w-4 shrink-0 ${
                        tier.highlighted ? "text-blue-400" : "text-blue-600"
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
                  className="w-full"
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
  );
}
