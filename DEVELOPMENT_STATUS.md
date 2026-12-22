# REQSORA — Development Status

**Last Updated:** 2026-12-18  
**Migration Head:** `0003_full_platform` (46 SQLAlchemy models/tables; default DB `reqsora_db`, compatible with existing `deliveryguard_db`)

---

## Completed Through Code

1. **Core SaaS Foundation:**
   - User auth (`register`, `login`, `logout`, `me`, `PATCH /api/auth/me` profile & password update).
   - Organization workspaces, onboarding, member role management (`PATCH`/`DELETE /api/organizations/{id}/members/{member_id}` with last-owner protection).
   - Project & Requirement CRUD plus formal requirement baseline approval/rejection (`/api/requirements/{id}/approve`, `/reject`), project health dashboard (`GET /api/projects/{id}/dashboard`), and PostgreSQL audit trail.
2. **Integrations:**
   - **GitHub App (Preserved & Integrated):** RS256 App JWT, install callback state verification, repo mapping, PR/review/commit/branch/CI sync, HMAC-SHA256 webhooks.
   - **Jira Cloud:** OAuth 2.0 (3LO), encrypted tokens + refresh, accessible sites & projects discovery, JQL incremental sync, signed Jira webhooks + dedup.
   - **Slack:** OAuth v2 workspace connection, channels & thread reply ingestion, `X-Slack-Signature` webhooks + dedup, strict policy preventing Slack messages from auto-approving requirements.
   - **Google Drive:** OAuth 2.0, folder mapping, file download & Google Docs/Sheets export into Document Pipeline, `X-Goog-Channel-Token` push notifications + dedup.
3. **Document Intelligence Pipeline:**
   - Validated multi-format ingestion (`.pdf`, `.docx`, `.xlsx`, `.csv`, `.txt`, `.md`), SHA-256 deduplication & filename/external-ID versioning, explicit `FAILED` status + retry tracking (`DocumentProcessingJob`), chunking with page/section attribution, configurable embeddings, and `cosine_python_hybrid` semantic search.
4. **AI Governance & Delivery Intelligence:**
   - Modular AI provider abstraction (`gemini`, `openai`, `openai_compatible`, deterministic fallback).
   - Requirement intelligence (`RequirementAISuggestion`) preserving approved requirements intact.
   - Shared `RequirementEvidence` graph + manual linking + human review + traceability matrix states.
   - Scope drift detection (`ScopeChange`) across unmapped Jira/GitHub/Slack activity with review states (`CONFIRMED` / `DISMISSED`).
   - 9-factor weighted risk scoring (`RiskDetection` + `RiskHistory`).
   - Generated governance reports across 8 report types with ReportLab PDF export.
5. **Change Management, Notifications & n8n Automation Infrastructure:**
   - Change requests with advisory AI impact, human approval routing, and audit history.
   - In-app notifications (`dedup_key` idempotency, user preferences, muting) + email abstraction (`disabled`, `console`, `smtp`).
   - Outbox `AutomationEvent`, `AutomationConfig` (Fernet-encrypted webhook secrets), `OutboundWebhookDelivery` (HMAC signature + idempotency key + backoff retries + dead-letter queue), and signed `POST /api/webhooks/n8n/callback`.
   - **Excluded by design:** Manual n8n workflow JSONs/diagrams are not built in this repository (`docs/N8N_SETUP.md` documents how to wire manual n8n Cloud workflows).
6. **Frontend Redesign (22+ Routes):**
   - Linear/Stripe/Vercel-inspired enterprise UI across public pages, Overview, Projects, Project Detail (`Requirements`, `Documents`, `Connectors`, `Development Activity`, `Settings`), Requirements Hub, Document Library + Semantic Search, Development Activity, Scope Intelligence, Risks, Evidence Traceability Matrix, Change Requests & Approvals, Integrations Hub, OAuth Callbacks, Automations (n8n), Reports, Notifications, and Settings.

---

## Verified Locally

- **PostgreSQL Alembic State:** Upgraded cleanly to `0003_full_platform (head)`.
- **Backend Automated Tests (`pytest -v`):** 24/24 tests passing (mocked external OAuth/HTTP clients + deterministic AI + real PDF/DOCX/XLSX processing + ReportLab PDF export + SQLite isolated DB).
- **Frontend Tests & Production Build (`npm test`, `npm run build`):** 10/10 Vitest UI tests passing; `tsc -b` + `vite build` succeeded with 0 TypeScript/bundle errors.

---

## Pending External Configuration (Credentials Required for Live Connections)

Live third-party API calls require populating real tenant credentials in `backend/.env` and registering redirect/webhook URLs with each vendor:
- GitHub App (`GITHUB_APP_ID`, `GITHUB_APP_SLUG`, `GITHUB_APP_PRIVATE_KEY` / `_PATH`, `GITHUB_WEBHOOK_SECRET`)
- Atlassian Jira Cloud OAuth (`JIRA_CLIENT_ID`, `JIRA_CLIENT_SECRET`, `JIRA_WEBHOOK_SECRET`)
- Slack App OAuth (`SLACK_CLIENT_ID`, `SLACK_CLIENT_SECRET`, `SLACK_SIGNING_SECRET`)
- Google Cloud OAuth for Drive (`GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_DRIVE_WEBHOOK_TOKEN`)
- LLM & Embedding API Keys (`GEMINI_API_KEY` or `OPENAI_API_KEY`) if using live cloud models instead of deterministic/local_hash fallbacks
- n8n Cloud (`N8N_CALLBACK_SECRET` + webhook URLs created manually in n8n Cloud)
- SMTP server (`EMAIL_PROVIDER=smtp` + `SMTP_*`) for outbound email alerts
