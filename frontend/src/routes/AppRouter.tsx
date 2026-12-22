import { lazy, Suspense } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppLayout } from "@/layouts/AppLayout";
import { PublicLayout } from "@/layouts/PublicLayout";
import { IntegrationsPage } from "@/pages/public/IntegrationsPage";
import { LandingPage } from "@/pages/public/LandingPage";
import { ProtectedRoute } from "@/routes/ProtectedRoute";

const FeaturesPage = lazy(() =>
  import("@/pages/public/FeaturesPage").then((m) => ({ default: m.FeaturesPage }))
);
const HowItWorksPage = lazy(() =>
  import("@/pages/public/HowItWorksPage").then((m) => ({ default: m.HowItWorksPage }))
);
const PricingPage = lazy(() =>
  import("@/pages/public/PricingPage").then((m) => ({ default: m.PricingPage }))
);
const LoginPage = lazy(() =>
  import("@/pages/public/LoginPage").then((m) => ({ default: m.LoginPage }))
);
const RegisterPage = lazy(() =>
  import("@/pages/public/RegisterPage").then((m) => ({ default: m.RegisterPage }))
);

const OverviewPage = lazy(() =>
  import("@/pages/app/OverviewPage").then((m) => ({ default: m.OverviewPage }))
);
const ProjectsPage = lazy(() =>
  import("@/pages/app/ProjectsPage").then((m) => ({ default: m.ProjectsPage }))
);
const ProjectDetailPage = lazy(() =>
  import("@/pages/app/ProjectDetailPage").then((m) => ({ default: m.ProjectDetailPage }))
);
const RequirementsHubPage = lazy(() =>
  import("@/pages/app/RequirementsHubPage").then((m) => ({ default: m.RequirementsHubPage }))
);
const DocumentsPage = lazy(() =>
  import("@/pages/app/DocumentsPage").then((m) => ({ default: m.DocumentsPage }))
);
const DevelopmentActivityPage = lazy(() =>
  import("@/pages/app/DevelopmentActivityPage").then((m) => ({
    default: m.DevelopmentActivityPage,
  }))
);
const ScopeIntelligencePage = lazy(() =>
  import("@/pages/app/ScopeIntelligencePage").then((m) => ({ default: m.ScopeIntelligencePage }))
);
const RisksPage = lazy(() =>
  import("@/pages/app/RisksPage").then((m) => ({ default: m.RisksPage }))
);
const EvidenceTraceabilityPage = lazy(() =>
  import("@/pages/app/EvidenceTraceabilityPage").then((m) => ({
    default: m.EvidenceTraceabilityPage,
  }))
);
const ChangeRequestsPage = lazy(() =>
  import("@/pages/app/ChangeRequestsPage").then((m) => ({ default: m.ChangeRequestsPage }))
);
const IntegrationsHubPage = lazy(() =>
  import("@/pages/app/IntegrationsHubPage").then((m) => ({ default: m.IntegrationsHubPage }))
);
const GitHubCallbackPage = lazy(() =>
  import("@/pages/app/GitHubCallbackPage").then((m) => ({ default: m.GitHubCallbackPage }))
);
const OAuthProviderCallbackPage = lazy(() =>
  import("@/pages/app/OAuthProviderCallbackPage").then((m) => ({
    default: m.OAuthProviderCallbackPage,
  }))
);
const AutomationsPage = lazy(() =>
  import("@/pages/app/AutomationsPage").then((m) => ({ default: m.AutomationsPage }))
);
const ReportsPage = lazy(() =>
  import("@/pages/app/ReportsPage").then((m) => ({ default: m.ReportsPage }))
);
const NotificationsPage = lazy(() =>
  import("@/pages/app/NotificationsPage").then((m) => ({ default: m.NotificationsPage }))
);
const SettingsPage = lazy(() =>
  import("@/pages/app/SettingsPage").then((m) => ({ default: m.SettingsPage }))
);

function RouteFallback() {
  return (
    <div className="flex min-h-[40vh] items-center justify-center text-sm text-muted-foreground">
      Loading view...
    </div>
  );
}

export function AppRouter() {
  return (
    <BrowserRouter>
      <Suspense fallback={<RouteFallback />}>
        <Routes>
          {/* Public Marketing & Auth Routes */}
          <Route element={<PublicLayout />}>
            <Route path="/" element={<LandingPage />} />
            <Route path="/features" element={<FeaturesPage />} />
            <Route path="/how-it-works" element={<HowItWorksPage />} />
            <Route path="/integrations" element={<IntegrationsPage />} />
            <Route path="/pricing" element={<PricingPage />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />
          </Route>

          {/* Protected SaaS Workspace */}
          <Route element={<ProtectedRoute />}>
            <Route path="/app" element={<AppLayout />}>
              <Route index element={<OverviewPage />} />
              <Route path="projects" element={<ProjectsPage />} />
              <Route path="projects/:projectId" element={<ProjectDetailPage />} />
              <Route path="requirements" element={<RequirementsHubPage />} />
              <Route path="documents" element={<DocumentsPage />} />
              <Route path="development-activity" element={<DevelopmentActivityPage />} />
              <Route path="scope-changes" element={<ScopeIntelligencePage />} />
              <Route path="risks" element={<RisksPage />} />
              <Route path="evidence" element={<EvidenceTraceabilityPage />} />
              <Route path="change-requests" element={<ChangeRequestsPage />} />
              <Route
                path="corrective-actions"
                element={<Navigate to="/app/change-requests" replace />}
              />
              <Route path="integrations" element={<IntegrationsHubPage />} />
              <Route path="integrations/github/callback" element={<GitHubCallbackPage />} />
              <Route
                path="integrations/jira/callback"
                element={<OAuthProviderCallbackPage provider="jira" />}
              />
              <Route
                path="integrations/slack/callback"
                element={<OAuthProviderCallbackPage provider="slack" />}
              />
              <Route
                path="integrations/google-drive/callback"
                element={<OAuthProviderCallbackPage provider="google-drive" />}
              />
              <Route path="automations" element={<AutomationsPage />} />
              <Route path="reports" element={<ReportsPage />} />
              <Route path="notifications" element={<NotificationsPage />} />
              <Route path="settings" element={<SettingsPage />} />
            </Route>
          </Route>

          {/* Fallback */}
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Suspense>
    </BrowserRouter>
  );
}
