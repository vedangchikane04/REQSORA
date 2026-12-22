import { useState } from "react";
import { Link, NavLink, Outlet } from "react-router-dom";
import { ChevronRight, Menu, X } from "lucide-react";
import { ReqsoraLogo } from "@/components/common/ReqsoraLogo";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/context/AuthContext";
import { cn } from "@/lib/utils";

const NAV_LINKS = [
  { to: "/features", label: "Features" },
  { to: "/how-it-works", label: "How It Works" },
  { to: "/integrations", label: "Integrations" },
  { to: "/pricing", label: "Pricing" },
];

export function PublicLayout() {
  const { isAuthenticated } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <div className="flex min-h-screen flex-col bg-[#070512] text-slate-100 selection:bg-indigo-500/30 selection:text-white">
      <header className="sticky top-0 z-40 border-b border-white/[0.08] bg-[#070512]/95">
        <div className="mx-auto flex h-16 w-full max-w-[1760px] items-center justify-between px-5 sm:px-8 lg:px-12 xl:px-16">
          <Link to="/" className="font-semibold tracking-tight">
            <ReqsoraLogo markClassName="h-8 w-8" textClassName="text-base text-white" />
          </Link>

          <nav className="hidden items-center gap-7 md:flex">
            {NAV_LINKS.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) =>
                  cn(
                    "text-sm font-medium transition-colors hover:text-white",
                    isActive ? "text-white" : "text-slate-300/80"
                  )
                }
              >
                {item.label}
              </NavLink>
            ))}
          </nav>

          <div className="hidden items-center gap-4 md:flex">
            {isAuthenticated ? (
              <Link to="/app">
                <Button
                  size="sm"
                  className="rounded-full bg-indigo-600 px-4 text-white shadow-[0_0_24px_-4px_rgba(99,102,241,0.75)] hover:bg-indigo-500"
                >
                  Open Workspace
                </Button>
              </Link>
            ) : (
              <>
                <Link
                  to="/login"
                  className="inline-flex items-center gap-1 text-sm font-medium text-slate-300 transition-colors hover:text-white"
                >
                  Sign in
                  <ChevronRight className="h-3.5 w-3.5 opacity-70" />
                </Link>
                <Link to="/register">
                  <Button
                    size="sm"
                    className="rounded-full bg-indigo-600 px-4 text-white shadow-[0_0_24px_-4px_rgba(99,102,241,0.75)] hover:bg-indigo-500"
                  >
                    Get Started
                  </Button>
                </Link>
              </>
            )}
          </div>

          <button
            type="button"
            className="rounded-md p-2 text-slate-300 hover:bg-white/10 md:hidden"
            onClick={() => setMobileOpen((prev) => !prev)}
            aria-label="Toggle navigation menu"
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>

        {mobileOpen && (
          <div className="border-t border-white/[0.08] bg-[#0a0818] px-4 py-4 md:hidden">
            <div className="flex flex-col gap-3">
              {NAV_LINKS.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  onClick={() => setMobileOpen(false)}
                  className="rounded-md px-2 py-1.5 text-sm font-medium text-slate-200 hover:bg-white/10"
                >
                  {item.label}
                </NavLink>
              ))}
              <div className="mt-2 flex flex-col gap-2 border-t border-white/[0.08] pt-3">
                {isAuthenticated ? (
                  <Link to="/app" onClick={() => setMobileOpen(false)}>
                    <Button className="w-full rounded-full bg-indigo-600 hover:bg-indigo-500">
                      Open Workspace
                    </Button>
                  </Link>
                ) : (
                  <>
                    <Link to="/login" onClick={() => setMobileOpen(false)}>
                      <Button
                        variant="outline"
                        className="w-full rounded-full border-white/15 bg-white/5 text-white hover:bg-white/10"
                      >
                        Sign in
                      </Button>
                    </Link>
                    <Link to="/register" onClick={() => setMobileOpen(false)}>
                      <Button className="w-full rounded-full bg-indigo-600 hover:bg-indigo-500">
                        Get Started
                      </Button>
                    </Link>
                  </>
                )}
              </div>
            </div>
          </div>
        )}
      </header>

      <main className="flex-1">
        <Outlet />
      </main>

      <footer className="border-t border-white/[0.08] bg-[#05030d] text-slate-400">
        <div className="mx-auto w-full max-w-[1760px] px-5 py-12 sm:px-8 lg:px-12 xl:px-16">
          <div className="grid gap-8 md:grid-cols-4">
            <div className="md:col-span-2">
              <ReqsoraLogo markClassName="h-8 w-8" textClassName="text-base text-white" />
              <p className="mt-3 max-w-md text-sm leading-relaxed text-slate-400">
                AI Requirement &amp; Delivery Intelligence Platform — requirements aligned with
                reality across engineering repositories, issues, discussions, and specs.
              </p>
            </div>
            <div>
              <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                Platform
              </h4>
              <ul className="mt-3 space-y-2 text-sm">
                <li>
                  <Link to="/features" className="hover:text-white">
                    Features
                  </Link>
                </li>
                <li>
                  <Link to="/how-it-works" className="hover:text-white">
                    How It Works
                  </Link>
                </li>
                <li>
                  <Link to="/integrations" className="hover:text-white">
                    Integrations
                  </Link>
                </li>
                <li>
                  <Link to="/pricing" className="hover:text-white">
                    Pricing
                  </Link>
                </li>
              </ul>
            </div>
            <div>
              <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                Workspace
              </h4>
              <ul className="mt-3 space-y-2 text-sm">
                <li>
                  <Link to="/login" className="hover:text-white">
                    Sign In
                  </Link>
                </li>
                <li>
                  <Link to="/register" className="hover:text-white">
                    Create Workspace
                  </Link>
                </li>
              </ul>
            </div>
          </div>
          <div className="mt-10 flex flex-col items-center justify-between gap-4 border-t border-white/[0.06] pt-6 text-xs text-slate-500 sm:flex-row">
            <p>© {new Date().getFullYear()} REQSORA. All rights reserved.</p>
            <p>Multi-Tenant Scope Governance, Requirement Intelligence &amp; Delivery Evidence</p>
          </div>
        </div>
      </footer>
    </div>
  );
}
