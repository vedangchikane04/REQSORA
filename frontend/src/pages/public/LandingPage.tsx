import { Link } from "react-router-dom";
import { ArrowRight, ChevronRight, Lock, Sparkles } from "lucide-react";
import { AnimatedDataFlowSection } from "@/components/marketing/AnimatedDataFlowSection";
import { ClosingCtaSection } from "@/components/marketing/ClosingCtaSection";
import { EcosystemIntegrationsShowcase } from "@/components/marketing/EcosystemIntegrationsShowcase";
import { FeatureShowcaseSection } from "@/components/marketing/FeatureShowcaseSection";
import { HeroProductPreview } from "@/components/marketing/HeroProductPreview";
import { RevealSection } from "@/components/marketing/RevealSection";
import { ScopeDriftDemoSection } from "@/components/marketing/ScopeDriftDemoSection";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/context/AuthContext";

export function LandingPage() {
  const { isAuthenticated } = useAuth();

  return (
    <div className="bg-[#070512] text-slate-100">
      {/* Section 2: Centered Midnight-Indigo Hero + Layered Floating Multi-Window Showcase */}
      <section className="relative overflow-hidden border-b border-white/[0.08] bg-[radial-gradient(ellipse_75%_50%_at_50%_0%,rgba(99,102,241,0.28),transparent_68%),radial-gradient(circle_at_80%_25%,rgba(139,92,246,0.14),transparent_45%),#070512] pb-20 pt-14 sm:pt-20 lg:pb-28">
        <div className="mx-auto w-full max-w-[1760px] px-5 sm:px-8 lg:px-12 xl:px-16">
          <div className="reqsora-panel-enter mx-auto max-w-4xl text-center">
            <Link
              to="/integrations"
              className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/[0.05] px-3.5 py-1 text-xs font-medium text-slate-200 backdrop-blur transition-colors hover:border-indigo-400/40 hover:bg-white/[0.08]"
            >
              <Sparkles className="h-3.5 w-3.5 text-indigo-300" />
              <span>REQSORA · Requirements aligned with reality</span>
              <ArrowRight className="h-3 w-3 opacity-70" />
            </Link>

            <h1 className="font-display mt-6 bg-gradient-to-b from-white via-white to-slate-300 bg-clip-text text-4xl font-semibold tracking-tight text-transparent sm:text-6xl sm:leading-[1.06]">
              Your entire delivery ecosystem. One intelligence layer.
            </h1>

            <p className="mx-auto mt-5 max-w-2xl text-base leading-relaxed text-slate-300/90 sm:text-lg">
              Connect your development tools, project conversations and delivery documents. REQSORA
              brings everything together to detect scope drift, uncover delivery risks and keep
              commitments accountable.
            </p>

            <div className="mt-8 flex flex-wrap items-center justify-center gap-5">
              <Link to={isAuthenticated ? "/app" : "/register"}>
                <Button
                  size="lg"
                  className="gap-2 rounded-full bg-indigo-600 px-6 text-white shadow-[0_0_32px_-4px_rgba(99,102,241,0.85)] hover:bg-indigo-500"
                >
                  Get Started
                  <ArrowRight className="h-4 w-4" />
                </Button>
              </Link>
              <Link to="/features">
                <Button
                  size="lg"
                  variant="ghost"
                  className="gap-1 rounded-full text-slate-200 hover:bg-white/[0.07] hover:text-white"
                >
                  Explore the Platform
                  <ChevronRight className="h-4 w-4 opacity-70" />
                </Button>
              </Link>
            </div>

            <div className="mt-6 flex flex-wrap items-center justify-center gap-x-6 gap-y-2 text-xs text-slate-400">
              <span className="inline-flex items-center gap-1.5">
                <Lock className="h-3.5 w-3.5 text-indigo-400" />
                Tenant-isolated PostgreSQL architecture
              </span>
              <span>Human-in-the-loop requirement approvals</span>
            </div>
          </div>

          <HeroProductPreview />
        </div>
      </section>

      {/* Section 3: Interactive Product Demonstration */}
      <RevealSection>
        <FeatureShowcaseSection />
      </RevealSection>

      {/* Section 4, 5 & 6: Interactive Ecosystem Integrations Showcase */}
      <RevealSection>
        <EcosystemIntegrationsShowcase />
      </RevealSection>

      {/* Section 7: Animated Data Flow Section */}
      <RevealSection>
        <AnimatedDataFlowSection />
      </RevealSection>

      {/* Section 8: Interactive Scope Drift Product Demonstration */}
      <RevealSection>
        <ScopeDriftDemoSection />
      </RevealSection>

      {/* Section 9: Final Closing CTA */}
      <ClosingCtaSection />
    </div>
  );
}
