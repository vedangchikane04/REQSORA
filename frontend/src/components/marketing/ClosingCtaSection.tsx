import { Link } from "react-router-dom";
import { ArrowRight } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/context/AuthContext";

export function ClosingCtaSection() {
  const { isAuthenticated } = useAuth();

  return (
    <section className="relative overflow-hidden border-t border-white/[0.08] bg-[radial-gradient(ellipse_at_bottom,_rgba(99,102,241,0.22),_transparent_60%),#070512] py-24 text-white">
      <div className="mx-auto w-full max-w-[1440px] px-5 text-center sm:px-8 lg:px-12 xl:px-16">
        <p className="font-mono text-xs uppercase tracking-[0.18em] text-indigo-300">
          Delivery Governance
        </p>
        <h2 className="mt-3 text-3xl font-semibold tracking-tight text-white sm:text-5xl">
          Stay in control of what your team delivers.
        </h2>
        <p className="mx-auto mt-4 max-w-2xl text-base leading-relaxed text-slate-300">
          Connect your repositories, issue trackers, conversations, and project specs to verify
          every requirement with auditable engineering evidence.
        </p>
        <div className="mt-8 flex flex-wrap items-center justify-center gap-4">
          <Link to={isAuthenticated ? "/app" : "/register"}>
            <Button
              size="lg"
              className="gap-2 rounded-full bg-indigo-600 px-6 text-white shadow-[0_0_28px_-4px_rgba(99,102,241,0.8)] hover:bg-indigo-500"
            >
              Start with REQSORA
              <ArrowRight className="h-4 w-4" />
            </Button>
          </Link>
          <Link to="/features">
            <Button
              size="lg"
              variant="outline"
              className="rounded-full border-white/15 bg-white/[0.04] px-6 text-slate-100 hover:bg-white/[0.09] hover:text-white"
            >
              Explore the Platform
            </Button>
          </Link>
        </div>
      </div>
    </section>
  );
}
