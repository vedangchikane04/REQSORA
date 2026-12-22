# REQSORA REST API & Webhook Reference

**Base Prefix:** `/api`  
**Interactive OpenAPI Docs:** `/docs` and `/redoc` (132 total registered routes; 128 API endpoints)  
**Tenant Headers:**
- `Authorization: Bearer <jwt_access_token>`
- `X-Organization-ID: <organization_uuid>` (for org-scoped requests)

---

## Endpoint Groups

### 1. Auth & Profile (`/api/auth`)
- `POST /api/auth/register` — Register user & create initial organization (`OWNER`).
- `POST /api/auth/login` | `POST /api/auth/logout`
- `GET /api/auth/me` | `PATCH /api/auth/me` — Read or update user full name / password.

### 2. Organizations & Members (`/api/organizations`)
- `GET /api/organizations` | `POST /api/organizations`
- `GET /api/organizations/{organization_id}` | `PATCH /api/organizations/{organization_id}`
- `GET /api/organizations/{organization_id}/members` | `POST .../members`
- `PATCH /api/organizations/{organization_id}/members/{member_id}` — Change role (last-owner protected).
- `DELETE /api/organizations/{organization_id}/members/{member_id}` — Remove member (last-owner protected).
- `GET /api/organizations/{organization_id}/activities` — Organization audit stream.

### 3. Projects, Requirements & Dashboards
- `GET /api/projects` | `POST /api/projects` | `GET / PATCH / DELETE /api/projects/{project_id}`
- `GET /api/projects/{project_id}/activities`
- `GET /api/projects/{project_id}/dashboard` — Real DB metrics, health score, risk history, activity.
- `GET /api/dashboard/overview` — Portfolio metrics, integration health across all 4 providers.
- `GET / POST /api/projects/{project_id}/requirements` | `GET / PATCH / DELETE /api/requirements/{requirement_id}`
- `POST /api/requirements/{requirement_id}/approve` | `POST /api/requirements/{requirement_id}/reject`

### 4. Integrations Hub
- **Unified:** `GET /api/integrations/sync-logs`
- **GitHub:** `/api/integrations/github/{status,install-url,callback,installation,repositories,repositories/refresh,activity}` and `/api/projects/{project_id}/integrations/github{,/mappings,/mappings/{id},/sync}` plus `GET /api/projects/{project_id}/development-activity`
- **Jira Cloud:** `/api/integrations/jira/{status,oauth-url,callback,connections/{id},connections/{id}/projects}` and `/api/projects/{project_id}/integrations/jira{,/mappings,/mappings/{id},/sync,/issues}`
- **Slack:** `/api/integrations/slack/{status,oauth-url,callback,workspaces/{id},workspaces/{id}/channels}` and `/api/projects/{project_id}/integrations/slack{,/mappings,/mappings/{id},/sync,/messages}`
- **Google Drive:** `/api/integrations/google-drive/{status,oauth-url,callback,connection,folders}` and `/api/projects/{project_id}/integrations/google-drive{,/mappings,/mappings/{id},/sync}`

### 5. Document Intelligence Pipeline
- `GET /api/documents` | `GET /api/projects/{project_id}/documents`
- `POST /api/projects/{project_id}/documents/upload` (`multipart/form-data`)
- `GET /api/documents/{document_id}` (versions, jobs, chunks) | `DELETE /api/documents/{document_id}`
- `POST /api/documents/{document_id}/retry`
- `POST /api/projects/{project_id}/documents/search` (semantic vector + lexical retrieval)

### 6. AI Governance, Traceability, Drift & Risk
- `POST /api/projects/{project_id}/intelligence/requirements/analyze` | `GET .../intelligence/suggestions` | `POST /api/intelligence/suggestions/{suggestion_id}/review`
- `POST /api/projects/{project_id}/intelligence/correlate-evidence` | `POST /api/projects/{project_id}/evidence` | `POST /api/evidence/{evidence_id}/review`
- `GET /api/projects/{project_id}/traceability`
- `POST /api/projects/{project_id}/intelligence/detect-scope-drift` | `GET /api/projects/{project_id}/scope-drift` | `GET /api/intelligence/scope-drift` | `POST /api/scope-drift/{finding_id}/review`
- `POST /api/projects/{project_id}/intelligence/analyze-risks` | `GET /api/projects/{project_id}/risks` | `GET /api/intelligence/risks` | `PATCH /api/risks/{risk_id}`
- `GET /api/intelligence/runs`

### 7. Change Requests, Approvals, Reports, Notifications & Automations
- `GET /api/change-requests` | `POST /api/projects/{project_id}/change-requests` | `PATCH /api/change-requests/{cr_id}`
- `POST /api/change-requests/{cr_id}/ai-impact` | `POST /api/change-requests/{cr_id}/decide`
- `GET /api/approvals` | `POST /api/approvals/{approval_id}/decide`
- `GET /api/reports` | `POST /api/reports/generate` | `GET /api/reports/{report_id}/pdf`
- `GET /api/notifications` | `POST /api/notifications/{id}/read` | `POST /api/notifications/read-all`
- `GET / PUT /api/notifications/preferences`
- `GET /api/automations/event-types` | `GET / POST /api/automations/configs` | `PATCH / DELETE /api/automations/configs/{config_id}` | `POST /api/automations/configs/{config_id}/test`
- `GET /api/automations/events` | `POST /api/automations/events/{event_id}/retry` | `GET /api/automations/deliveries`

### 8. Signed Inbound Webhooks (`/api/webhooks`)
- `POST /api/webhooks/github` (`X-Hub-Signature-256`, `X-GitHub-Event`, `X-GitHub-Delivery`)
- `POST /api/webhooks/jira` (`X-Hub-Signature` sha256 or `X-Jira-Webhook-Secret`)
- `POST /api/webhooks/slack` (`X-Slack-Request-Timestamp` within 300s + `X-Slack-Signature` `v0=...`)
- `POST /api/webhooks/google-drive` (`X-Goog-Channel-Token`, `X-Goog-Channel-ID`, `X-Goog-Message-Number`)
- `POST /api/webhooks/n8n/callback` (`X-Reqsora-Secret` header, with legacy `X-DeliveryGuard-Secret` compatibility fallback, idempotent `delivery_id`)
