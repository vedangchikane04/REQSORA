import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  CheckSquare,
  FileBarChart2,
  GitBranch,
  SlidersHorizontal,
} from "lucide-react";
import { AppLayout } from "@/layouts/AppLayout";
import { PublicLayout } from "@/layouts/PublicLayout";
import { FutureModulePage } from "@/pages/app/FutureModulePage";
import { OverviewPage } from "@/pages/app/OverviewPage";
import { ProjectDetailPage } from "@/pages/app/ProjectDetailPage";
import { ProjectsPage } from "@/pages/app/ProjectsPage";
import { RequirementsHubPage } from "@/pages/app/RequirementsHubPage";
import { SettingsPage } from "@/pages/app/SettingsPage";
import { FeaturesPage } from "@/pages/public/FeaturesPage";
import { HowItWorksPage } from "@/pages/public/HowItWorksPage";
import { IntegrationsPage } from "@/pages/public/IntegrationsPage";
import { LandingPage } from "@/pages/public/LandingPage";
import { LoginPage } from "@/pages/public/LoginPage";
import { PricingPage } from "@/pages/public/PricingPage";
import { RegisterPage } from "@/pages/public/RegisterPage";
import { ProtectedRoute } from "@/routes/ProtectedRoute";

export function AppRouter() {
  return (
    <BrowserRouter>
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
            <Route
              path="scope-changes"
              element={
                <FutureModulePage
                  title="Scope Changes"
                  subtitle="Versioned scope baselines and drift detection across client commitments."
                  icon={SlidersHorizontal}
                  description="Scope change detection compares promised requirement baselines against incoming Jira, Slack, and pull request signals. The `scope_versions` and `scope_changes` database tables are ready for Phase 2 activation."
                />
              }
            />
            <Route
              path="development-activity"
              element={
                <FutureModulePage
                  title="Development Activity"
                  subtitle="Commits, pull requests, and CI evidence correlated to requirements."
                  icon={Activity}
                  description="Engineering activity ingestion from GitHub and Jira webhooks will appear here in Phase 2, linking real pull requests and code changes directly to your project requirements."
                />
              }
            />
            <Route
              path="risks"
              element={
                <FutureModulePage
                  title="Delivery Risks"
                  subtitle="AI-assisted risk classification for stalled or unverified deliverables."
                  icon={AlertTriangle}
                  description="The risk intelligence engine evaluates missing implementation evidence, blocked requirements, and timeline slips. DeliveryGuard does not fabricate risk data while Phase 2 analysis is offline."
                />
              }
            />
            <Route
              path="corrective-actions"
              element={
                <FutureModulePage
                  title="Corrective Actions"
                  subtitle="Human-approved remediation recommendations and n8n workflow execution."
                  icon={CheckSquare}
                  description="Recommended corrective actions and approval queues will appear here once Phase 2 risk intelligence and n8n orchestration workflows are connected."
                />
              }
            />
            <Route
              path="reports"
              element={
                <FutureModulePage
                  title="Reports"
                  subtitle="Executive delivery summaries, scope audits, and verification exports."
                  icon={FileBarChart2}
                  description="Scheduled weekly executive digests and compliance reports will be generated from verified delivery evidence in Phase 2."
                />
              }
            />
            <Route
              path="integrations"
              element={
                <FutureModulePage
                  title="Integrations"
                  subtitle="Manage GitHub, Jira, Slack, Google Drive, and n8n connectors."
                  icon={GitBranch}
                  description="External OAuth and webhook connectors (GitHub App, Jira, Slack, Google Drive, and n8n) are intentionally excluded from Phase 1 and scheduled for Phase 2."
                />
              }
            />
            <Route path="settings" element={<SettingsPage />} />
          </Route>
        </Route>

        {/* Fallback */}
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
