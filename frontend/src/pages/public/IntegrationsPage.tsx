import { Link } from "react-router-dom";
import { ArrowRight, KeyRound, ShieldCheck, Webhook } from "lucide-react";
import { AnimatedDataFlowSection } from "@/components/marketing/AnimatedDataFlowSection";
import { ClosingCtaSection } from "@/components/marketing/ClosingCtaSection";
import { EcosystemIntegrationsShowcase } from "@/components/marketing/EcosystemIntegrationsShowcase";
import { RevealSection } from "@/components/marketing/RevealSection";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/context/AuthContext";

export function IntegrationsPage() {
  const { isAuthenticated } = useAuth();

  return (
    <div className="bg-[#070512] text-slate-100">
      {/* Integrations Hero Header */}
      <section className="border-b border-white/[0.08] bg-[radial-gradient(ellipse_at_top,_rgba(99,102,241,0.24),_transparent_62%),#070512] py-16 lg:py-24">
        <div className="mx-auto w-full max-w-[1760px] px-5 sm:px-8 lg:px-12 xl:px-16">
          <div className="flex flex-col justify-between gap-8 lg:flex-row lg:items-end">
            <div className="max-w-3xl">
              <p className="font-mono text-xs uppercase tracking-[0.16em] text-indigo-300">
                Integrations Ecosystem
              </p>
              <h1 className="mt-2.5 bg-gradient-to-b from-white to-slate-300 bg-clip-text text-3xl font-semibold tracking-tight text-transparent sm:text-5xl">
                Every engineering, planning, chat, and document source—unified.
              </h1>
              <p className="mt-4 text-base leading-relaxed text-slate-300 sm:text-lg">
                Authorize GitHub, Jira Cloud, Slack, and Google Drive with least-privilege OAuth
                scopes and encrypted token storage. Inspect live connection health, capabilities,
                and synchronization requirements below.
              </p>
            </div>
            <div className="flex shrink-0 flex-wrap gap-3">
              <Link to={isAuthenticated ? "/app/integrations" : "/register"}>
                <Button
                  size="lg"
                  className="gap-2 rounded-full bg-indigo-600 px-6 text-white shadow-[0_0_28px_-4px_rgba(99,102,241,0.75)] hover:bg-indigo-500"
                >
                  {isAuthenticated ? "Open Workspace Integrations" : "Get Started"}
                  <ArrowRight className="h-4 w-4" />
                </Button>
              </Link>
              <Link to="/features">
                <Button
                  size="lg"
                  variant="outline"
                  className="rounded-full border-white/15 bg-white/[0.04] text-white hover:bg-white/10"
                >
                  Explore the Platform
                </Button>
              </Link>
            </div>
          </div>
        </div>
      </section>

      {/* Interactive Ecosystem Hub & Connector Detail Experience */}
      <EcosystemIntegrationsShowcase
        heading="Interactive Connector Inspector & Live Status"
        subheading="Select any tool to inspect its governance role, supported capabilities, credential prerequisites, and live workspace connection state."
      />

      {/* Animated Signal Consolidation Flow */}
      <RevealSection>
        <AnimatedDataFlowSection />
      </RevealSection>

      {/* Outbound Automation Infrastructure (n8n) */}
      <RevealSection>
        <section className="border-b border-white/[0.08] bg-[#0a0818] py-16 lg:py-20">
          <div className="mx-auto w-full max-w-[1760px] px-5 sm:px-8 lg:px-12 xl:px-16">
            <div className="grid items-center gap-8 rounded-2xl border border-white/[0.1] bg-[#0f0c20] p-6 shadow-xl lg:grid-cols-12 lg:p-8">
              <div className="space-y-3 lg:col-span-7">
                <div className="inline-flex items-center gap-2 rounded-full border border-indigo-400/30 bg-indigo-500/15 px-3 py-1 text-xs font-medium text-indigo-200">
                  <Webhook className="h-3.5 w-3.5 text-indigo-300" />
                  Outbound Automation Infrastructure · n8n Ready
                </div>
                <h2 className="text-2xl font-semibold tracking-tight text-white">
                  Connect manually authored n8n Cloud workflows via signed webhooks.
                </h2>
                <p className="text-sm leading-relaxed text-slate-300">
                  REQSORA emits transactional outbox events across 12+ governance triggers
                  (scope drift, high risk, approval required, sync failure) with HMAC-SHA256
                  signatures, idempotency keys, exponential retries, and authenticated inbound
                  callbacks. Endpoints are only marked verified once a live webhook handshake returns
                  HTTP 2xx.
                </p>
              </div>
              <div className="grid gap-3 sm:grid-cols-2 lg:col-span-5">
                <div className="rounded-xl border border-white/[0.08] bg-[#090714] p-4">
                  <ShieldCheck className="h-4 w-4 text-emerald-400" />
                  <p className="mt-2 text-xs font-semibold text-white">Encrypted Credentials</p>
                  <p className="mt-1 text-xs text-slate-400">
                    OAuth refresh tokens and webhook shared secrets encrypted with Fernet in
                    PostgreSQL.
                  </p>
                </div>
                <div className="rounded-xl border border-white/[0.08] bg-[#090714] p-4">
                  <KeyRound className="h-4 w-4 text-indigo-400" />
                  <p className="mt-2 text-xs font-semibold text-white">Truthful Verification</p>
                  <p className="mt-1 text-xs text-slate-400">
                    Connection states reflect actual backend authorization and most recent sync
                    outcomes.
                  </p>
                </div>
              </div>
            </div>
          </div>
        </section>
      </RevealSection>

      <ClosingCtaSection />
    </div>
  );
}
