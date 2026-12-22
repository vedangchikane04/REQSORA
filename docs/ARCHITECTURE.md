# REQSORA Architecture Overview

## High-Level System Architecture

REQSORA is a multi-tenant B2B SaaS platform separated into a **React 19 + TypeScript SPA** (`frontend/`) and a **FastAPI + SQLAlchemy 2.0 REST API** (`backend/`) backed by **PostgreSQL** (`reqsora_db`, compatible with existing `deliveryguard_db`).

```text
React SPA (TanStack Query, Axios, JWT + X-Organization-ID)
   │
   ▼ REST JSON / Multipart Upload (/api/*)
FastAPI Router Layer (128 API Endpoints + /docs)
   ├─ Auth, Organizations, RBAC, Projects, Requirements, Dashboard
   ├─ Integration Adapters (GitHub App, Jira 3LO, Slack v2, Google Drive)
   ├─ Inbound Webhook Verifiers (/webhooks/github|jira|slack|google-drive|n8n)
   ├─ Document Pipeline (Validate → Extract → Classify → Chunk → Embed → Search)
   ├─ AI Intelligence (AIProviderClient → Suggestions, Evidence, Drift, 9-Factor Risk)
   ├─ Governance (Change Requests, Approvals, ReportLab PDF Export, Notifications)
   └─ Outbox Automation Engine (AutomationEvent → HMAC HTTP Dispatcher → n8n Cloud)
   │
   ▼ SQLAlchemy 2.0 + Alembic (46 Tables) + Fernet Encrypted Secrets
PostgreSQL (reqsora_db / deliveryguard_db) + Local Document Artifact Store (backend/storage/)
```

---

## Multi-Tenant Isolation Model

Every business table scopes rows to `organization_id` (and `project_id` where project-bound). Backend FastAPI dependencies (`app/api/dependencies.py`) validate:
1. Authenticated JWT Bearer token resolves active `User`.
2. Organization context (`X-Organization-ID` header or path `organization_id`) exists in `organization_members` for that user.
3. User's role satisfies the endpoint permission string in `app/core/permissions.py` (`OWNER`, `ADMIN`, `PROJECT_MANAGER`, `MEMBER`, `VIEWER`).
4. Cross-organization IDs passed in URL paths or request bodies raise `403 Forbidden` or `404 Not Found` before any mutation.

---

## Shared Evidence & Governance Loop

1. **Promised Scope:** Requirements (`project_requirements`) and uploaded/synced specs (`documents` → `document_chunks`) establish the baseline. Formal approvals set `approval_status = APPROVED`.
2. **Engineering Reality:** GitHub (`pull_requests`, `pull_request_reviews`, `ci_check_runs`, `development_events`), Jira (`jira_issues`, `project_tasks`), and Slack (`slack_messages`) sync via OAuth/App APIs or signed webhooks.
3. **Intelligence Correlation:** `IntelligenceService` correlates artifacts to requirements (`requirement_evidence` + `/traceability` matrix), flags unmapped/conflicting activity (`scope_changes`), and evaluates 9-factor weighted project risk (`risk_detections` + `risk_history`).
4. **Human Control & Automation:** Stakeholders review AI findings, decide `ChangeRequest` / `Approval` records, export PDF governance reports, and emit signed `AutomationEvent` payloads to externally built n8n Cloud workflows.
