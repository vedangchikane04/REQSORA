# REQSORA ↔ n8n Cloud Complete Backend Integration Contract

> **Scope:** Authoritative API contract connecting REQSORA's FastAPI/PostgreSQL backend to the **12 main workflows** and **4 supporting sub-workflows** drafted in n8n Cloud.
>
> **Important:** Actual n8n workflows live in n8n Cloud — none are created in this repository. External credentials and the public backend URL are **not** pre-configured and must be supplied before live testing.

---

## 1. Authentication & Credential Separation

REQSORA enforces **strict separation** between inbound and outbound credentials:

| Direction | Mechanism | Header(s) | Env Variable | Fail-Closed Behavior |
| --- | --- | --- | --- | --- |
| **n8n → REQSORA (Service API)** | Dedicated static API key (constant-time `hmac.compare_digest`) | `X-Reqsora-Service-Key` | `N8N_INBOUND_SERVICE_KEY` | `503` if unset; `401` if invalid/missing |
| **n8n → REQSORA (Callback Webhook)** | Dedicated callback shared secret (constant-time `hmac.compare_digest`) | `X-Reqsora-Secret` *(deprecated `X-DeliveryGuard-Secret` rejected unless `ALLOW_LEGACY_CALLBACK_HEADER=true`)* | `N8N_CALLBACK_SECRET` | `503` if unset; `401` if invalid/missing |
| **REQSORA → n8n (Outbound Trigger)** | Optional API key + HMAC-SHA256 payload signature | `X-Reqsora-Outbound-Key`, `X-Reqsora-Signature` (or custom `auth_header_name`), `X-Reqsora-Idempotency-Key`, `X-Reqsora-Event` | `N8N_OUTBOUND_API_KEY`, per-config Fernet-encrypted `shared_secret_enc`, fallback `N8N_OUTBOUND_SIGNING_SECRET` | Never falls back to inbound keys or `JWT_SECRET_KEY` |
| **User / UI → REQSORA** | Argon2id login + JWT Bearer + RBAC | `Authorization: Bearer <jwt>`, `X-Organization-ID: <uuid>` | `JWT_SECRET_KEY` | `401` / `403` |

Optional tracing headers accepted on all `/api/internal/n8n/*` calls:
- `X-N8N-Workflow`: Draft workflow name (stored on leases, attempts, audit rows)
- `X-N8N-Execution-ID`: n8n execution identifier
- `X-Correlation-ID`: Cross-workflow correlation identifier
- `X-Worker-ID`: Explicit lease owner identifier

### Response Identifier Reference (Exact Top-Level Field Names)

> **Important for n8n `$json.*` expressions:** Not every endpoint uses `id`. Use the exact field below:

| Endpoint(s) | Primary ID Field | Duplicate Indicator |
| --- | --- | --- |
| `POST /events/reserve` | `event_id` | `reserved`, `duplicate`, `reason` |
| `POST /outbox/claim`, `GET /retry-queue`, `GET /dead-letter`, `POST /events/{event_id}/complete` | `id` | — |
| `POST /events/{event_id}/fail`, `POST /retry-queue/{event_id}/result` | `event_id`, `attempt_id` | — |
| `POST /notifications/deliveries/reserve` | `delivery_id` | `reserved`, `duplicate`, `authorized` |
| `POST /notifications/deliveries/{delivery_id}/complete`, `GET /notifications/deliveries` | `id` | — |
| `POST /notifications/in-app` | `notification_id` | `created`, `duplicate`, `skipped_reason` |
| `POST /projects/{project_id}/approvals` | `id` | `duplicate` |
| `POST /approvals/{approval_id}/activities` | `id` | `duplicate` |
| `POST /projects/{project_id}/scope-changes/review-request` | `scope_change_id`, `approval_id` | `created`, `duplicate` |
| `POST /projects/{project_id}/risks/assessments` | `risk_history_id` | `duplicate` |
| `POST /projects/{project_id}/risks/escalations` | `id` | `duplicate` |
| `GET /projects/{project_id}/jira/mappings`, `GET /projects/{project_id}/github/mappings` | `mapping_id` | — |
| `GET /documents/pending`, `GET /documents/{document_id}` | `document_id` (pending) / `id` (detail) | — |
| `POST /projects/{project_id}/reports` | `report_id` | `duplicate`, `has_stored_artifact` |
| `POST /errors` | `id` | `occurrence_count` (org-scoped `dedup_key`) |

> **Tenant parameter placement:** Service API **GET** endpoints pass `organization_id` as a **query parameter** (`?organization_id=<uuid>`); **POST** endpoints pass `organization_id` in the **JSON body**. (Service endpoints do **not** read `X-Organization-ID` header.)

---

## 2. Workflow Inventory (12 Main + 4 Supporting Sub-Workflows)

Draft workflow IDs/URLs are configured in n8n Cloud and linked via **Automations → Add Webhook Mapping** (`POST /api/automations/configs`).

### 12 Main Workflows

| Code | Workflow Purpose | Primary Trigger Event / Schedule | Primary Endpoints Called |
| --- | --- | --- | --- |
| **WF-01** | Scope-Change Detection & Review Escalation | `SCOPE_DRIFT_DETECTED` | `SWF-01`, `GET /internal/n8n/projects/{project_id}/settings`, `GET /internal/n8n/projects/{project_id}/scope-changes/pending`, `POST /internal/n8n/projects/{project_id}/scope-changes/review-request`, `SWF-02`, `SWF-04` |
| **WF-02** | Risk Assessment & Escalation Router | `HIGH_RISK_DETECTED`, `CRITICAL_RISK_DETECTED` | `SWF-01`, `GET /internal/n8n/projects/{project_id}/settings`, `POST /internal/n8n/projects/{project_id}/risks/assessments`, `POST /internal/n8n/projects/{project_id}/risks/escalations`, `SWF-02`, `SWF-04` |
| **WF-03** | Approval Request & Reminder Orchestrator | `APPROVAL_REQUIRED`, schedule | `SWF-01`, `GET /internal/n8n/approvals/pending`, `POST /internal/n8n/projects/{project_id}/approvals`, `POST /internal/n8n/approvals/{approval_id}/activities`, `SWF-02`, `SWF-04` |
| **WF-04** | Project Deadline & SLA Monitor | Schedule / `DEADLINE_APPROACHING` | `SWF-01`, `GET /internal/n8n/deadlines`, `GET /internal/n8n/projects/{project_id}/deadlines`, `SWF-02`, `SWF-04` |
| **WF-05** | Document Ingestion & Extraction Orchestrator | Document upload / Drive sync trigger | `SWF-01`, `GET /internal/n8n/projects/{project_id}/settings`, `GET /internal/n8n/documents/{document_id}`, `GET /internal/n8n/documents/{document_id}/content`, `POST /internal/n8n/documents/{document_id}/extraction-results`, `SWF-04` |
| **WF-06** | GitHub Activity Ingestion & Correlation | GitHub webhook / schedule | `SWF-01`, `GET /internal/n8n/projects/{project_id}/settings`, `POST /internal/n8n/projects/{project_id}/github/activity`, `SWF-04` |
| **WF-07** | Jira Project Sync & Mapping Orchestrator | Schedule / Jira webhook | `SWF-01`, `GET /internal/n8n/projects/{project_id}/settings`, `GET /internal/n8n/projects/{project_id}/jira/mappings`, `POST /internal/n8n/projects/{project_id}/jira/sync-results`, `SWF-04` |
| **WF-08** | Automated Project Health & Executive Reporting | Schedule / manual trigger | `SWF-01`, `GET /internal/n8n/projects/{project_id}/settings`, `GET /internal/n8n/projects/{project_id}/reporting-data`, `POST /internal/n8n/projects/{project_id}/reports`, `SWF-02`, `SWF-04` |
| **WF-09** | Multi-Channel Notification Dispatcher | `POST /outbox/claim` / event triggers | `SWF-02`, `POST /internal/n8n/notifications/in-app`, `POST /internal/n8n/notifications/deliveries/{delivery_id}/complete`, `SWF-04` |
| **WF-10** | Change Request Submission & Governance Router | `CHANGE_REQUEST_SUBMITTED`, `APPROVAL_COMPLETED` | `SWF-01`, `POST /internal/n8n/projects/{project_id}/approvals`, `POST /internal/n8n/approvals/{approval_id}/activities`, `SWF-02`, `POST /webhooks/n8n/callback` |
| **WF-11** | Integration Sync Failure & Recovery Monitor | `INTEGRATION_SYNC_FAILED` | `SWF-01`, `SWF-03`, `SWF-02`, `SWF-04` |
| **WF-12** | Blocker Lifecycle & Delivery Escalation | `BLOCKER_CREATED`, `BLOCKER_RESOLVED`, `PROJECT_HEALTH_CHANGED` | `SWF-01`, `POST /internal/n8n/projects/{project_id}/risks/escalations`, `SWF-02`, `SWF-04` |

### 4 Supporting Sub-Workflows

| Code | Sub-Workflow Purpose | Endpoints Called |
| --- | --- | --- |
| **SWF-01** | Atomic Event Reservation & Idempotency Guard | `POST /internal/n8n/events/reserve`, `POST /internal/n8n/outbox/claim`, `POST /internal/n8n/events/{event_id}/complete`, `POST /internal/n8n/events/{event_id}/fail` |
| **SWF-02** | Authorized Recipient Resolution & Notification Delivery Reservation | `POST /internal/n8n/notifications/authorize-recipients`, `POST /internal/n8n/notifications/deliveries/reserve`, `POST /internal/n8n/notifications/deliveries/{delivery_id}/complete`, `POST /internal/n8n/notifications/in-app` |
| **SWF-03** | Centralized Error Reporting & Retry Queue Handler | `GET /internal/n8n/retry-queue`, `POST /internal/n8n/retry-queue/{event_id}/result`, `GET /internal/n8n/dead-letter`, `GET /internal/n8n/events/{event_id}/attempts`, `POST /internal/n8n/errors` |
| **SWF-04** | Secure REQSORA Callback & Audit Recorder | `POST /webhooks/n8n/callback` |

---

## 3. Complete Endpoint Contract

All paths below are prefixed with `/api`.

### 3.1 Atomic Event Reservation & Outbox

#### `POST /api/internal/n8n/events/reserve`
- **Auth:** `X-Reqsora-Service-Key`
- **Tenant/Project Authz:** Validates `organization_id` exists (`404`); if `project_id` provided, verifies `project.organization_id == organization_id` (`403`/`404`).
- **Request:** `EventReserveRequest` (`organization_id`, `project_id?`, `event_type`, `idempotency_key`, `entity_type?`, `entity_id?`, `source_workflow?`, `correlation_id?`, `payload`, `max_attempts=3`, `lease_seconds=300`).
- **Response (`200`):** `EventReserveResponse` (`reserved`, `duplicate`, `reason`, `event_id`, `status`, `retry_count`, `max_attempts`, `locked_by`, `lease_expires_at`).
- **DB Ops:** Atomic `INSERT` inside savepoint against `uq_automation_events_org_idem`. On `IntegrityError`, executes conditional `UPDATE` reclaiming only `PENDING`/`RETRYING`/expired-`RESERVED` rows where `retry_count < max_attempts`.
- **Idempotency:** Guaranteed by DB unique constraint `(organization_id, idempotency_key)` + conditional lease `UPDATE`.
- **Errors:** `401`, `403`, `404`, `409`, `422`, `503`.
- **Callers:** `SWF-01` (invoked by `WF-01`–`WF-08`, `WF-10`–`WF-12`).

#### `POST /api/internal/n8n/events/{event_id}/complete`
- **Auth:** `X-Reqsora-Service-Key`
- **Tenant Authz:** Matches `automation_events.id` + `organization_id`.
- **Request:** `EventCompleteRequest` (`organization_id`, `status`: `DELIVERED|COMPLETED|SKIPPED`, `workflow_name?`, `execution_id?`, `notes?`).
- **Response (`200`):** `OutboxEventItem`.
- **DB Ops:** Marks event complete, clears lease, appends `automation_retry_attempts` row with `status="SUCCEEDED"`.
- **Idempotency:** Repeated completion transitions remain terminal (`DELIVERED`/`SKIPPED`).
- **Errors:** `401`, `404`, `422`, `503`.
- **Callers:** `SWF-01`.

#### `POST /api/internal/n8n/events/{event_id}/fail`
- **Auth:** `X-Reqsora-Service-Key`
- **Tenant Authz:** Matches `automation_events.id` + `organization_id`.
- **Request:** `EventFailRequest` (`organization_id`, `error_code`, `error_message`, `workflow_name?`, `execution_id?`, `retryable=true`).
- **Response (`200`):** `RetryResultResponse`.
- **DB Ops:** Sanitizes error, increments `retry_count`, inserts `automation_retry_attempts`, applies exponential backoff (`base * 2^(attempt-1)` capped at `N8N_RETRY_MAX_BACKOFF_SECONDS`), transitions to `DEAD_LETTER` when `retryable=false` or `retry_count >= max_attempts`.
- **Idempotency:** Always records distinct attempt number.
- **Errors:** `401`, `404`, `422`, `503`.
- **Callers:** `SWF-01`, `SWF-03`.

#### `POST /api/internal/n8n/outbox/claim`
- **Auth:** `X-Reqsora-Service-Key`
- **Tenant Authz:** Optional `organization_id` filter; strictly scopes returned rows if supplied.
- **Request:** `OutboxClaimRequest` (`organization_id?`, `limit=20`, `lease_seconds=300`, `event_types?`).
- **Response (`200`):** `list[OutboxEventItem]`.
- **DB Ops:** Selects `PENDING`, due `RETRYING`, or expired `RESERVED` events and atomically claims each via conditional `UPDATE`.
- **Idempotency:** Only one concurrent dispatcher receives `rowcount == 1` per event.
- **Errors:** `401`, `422`, `503`.
- **Callers:** `SWF-01`, `WF-09`.

---

### 3.2 Secure n8n Callback Handling

#### `POST /api/webhooks/n8n/callback`
- **Auth:** `X-Reqsora-Secret` matching `N8N_CALLBACK_SECRET` (deprecated `X-DeliveryGuard-Secret` rejected unless `ALLOW_LEGACY_CALLBACK_HEADER=true`).
- **Tenant/Project Authz:** Pre-validates `project_id`, `automation_event_id`, and referenced entity (`approval`, `corrective_action`, `scope_change`, `risk_escalation`, `document`, `report`, `integration_sync_log`) belong to `organization_id` **before** inserting ledger row.
- **Governance:**
  - `APPROVAL_DECISION` strictly requires `status` in `{"APPROVED", "REJECTED"}` (`422` otherwise) and refuses to overwrite non-`PENDING` approvals or already-decided change requests (`409`).
  - Reusing `delivery_id` with a **different** payload SHA-256 hash returns **`409 Conflict`**.
- **Request:** `N8nInboundCallbackRequest` (`delivery_id`, `organization_id`, `project_id?`, `automation_event_id?`, `callback_type`, `entity_id?`, `status`, `notes?`, `workflow_name?`, `execution_id?`, `error_code?`, `metadata`). All 10 `callback_type` values now have explicit handlers: `APPROVAL_DECISION`, `CORRECTIVE_ACTION_UPDATE`, `SCOPE_CHANGE_REVIEW`, `RISK_ESCALATION`, `DOCUMENT_EXTRACTION_COMPLETED`, `REPORT_GENERATED`, `SYNC_COMPLETED`, `WORKFLOW_RESULT`, `NOTIFICATION_RESULT`, `AUTOMATION_STATUS`.
- **Response (`200`):** `{"status": "processed"|"duplicate", "delivery_id": str, "processed": bool}`.
- **DB Ops:** Atomic insert into `inbound_webhook_events` (`provider='N8N'`, savepoint catching `IntegrityError`), updates target entity + `approval_activities` + linked non-terminal `automation_events`, writes sanitized `audit_logs`.
- **Idempotency:** Unique constraint `uq_inbound_webhook_provider_delivery` on `(provider, delivery_id)` + SHA-256 `payload_hash` check.
- **Errors:** `401`, `403`, `404`, `409`, `422`, `503`.
- **Callers:** `SWF-04`, `WF-10`.

---

### 3.3 Project Automation Settings

#### `GET /api/internal/n8n/projects/{project_id}/settings?organization_id={org_id}`
- **Auth:** `X-Reqsora-Service-Key`
- **Tenant/Project Authz:** Verifies `project.organization_id == organization_id`.
- **Response (`200`):** `ProjectAutomationSettingsResponse` (returns safe defaults if no custom row exists).
- **DB Ops:** Read-only lookup on `project_automation_settings`.
- **Idempotency:** Safe read.
- **Errors:** `401`, `403`, `404`, `503`.
- **Callers:** `WF-01`, `WF-02`, `WF-05`, `WF-06`, `WF-07`, `WF-08`.

#### `GET /api/automations/projects/{project_id}/settings` & `PUT /api/automations/projects/{project_id}/settings`
- **Auth:** JWT Bearer + `X-Organization-ID`; RBAC `automation:read` (`GET`) / `automation:manage` (`PUT`).
- **Tenant/Project Authz:** Enforced via `require_active_org_permission` + `_require_project_in_org`.
- **Request (`PUT`):** `ProjectAutomationSettingsUpdate` (partial update; `custom_settings` sanitized).
- **Response (`200`):** `ProjectAutomationSettingsResponse`.
- **DB Ops:** Upserts `project_automation_settings` and writes `audit_logs`.
- **Errors:** `401`, `403`, `404`, `422`.

---

### 3.4 Notification Authorization, Atomic Delivery Reservation & In-App History

#### `POST /api/internal/n8n/notifications/authorize-recipients`
- **Auth:** `X-Reqsora-Service-Key`
- **Tenant/Project Authz:** Verifies org exists and optional `project_id` belongs to org. Only users with `organization_members` membership in `organization_id` are ever returned; cross-tenant/non-members appear in `excluded` with reason `"not_authorized_member"` (no email/name leaked).
- **Request:** `RecipientAuthorizeRequest` (`organization_id`, `project_id?`, `event_type`, `channel`, `severity`, `candidate_user_ids?`, `roles?`).
- **Response (`200`):** `RecipientAuthorizeResponse` (`authorized[]`, `excluded[]`).
- **DB Ops:** Read-only join `organization_members` + `users` + `notification_preferences`.
- **Errors:** `401`, `403`, `404`, `422`, `503`.
- **Callers:** `SWF-02`.

#### `POST /api/internal/n8n/notifications/deliveries/reserve`
- **Auth:** `X-Reqsora-Service-Key`
- **Tenant/Project Authz:** Checks org membership + notification preferences (channel enabled, not muted, severity >= `min_severity`).
- **Request:** `NotificationDeliveryReserveRequest` (`organization_id`, `project_id?`, `user_id`, `channel`, `event_type`, `severity`, `idempotency_key`, `source_workflow?`, `metadata`).
- **Response (`200`):** `NotificationDeliveryReserveResponse` (`reserved`, `duplicate`, `authorized`, `reason`, `delivery_id`, `status`).
- **DB Ops:** Atomic `INSERT` inside savepoint against `uq_notif_deliveries_idem`.
- **Idempotency:** Guaranteed by unique `notification_deliveries.idempotency_key`.
- **Errors:** `401`, `403`, `404`, `422`, `503`.
- **Callers:** `SWF-02`, `WF-09`.

#### `POST /api/internal/n8n/notifications/deliveries/{delivery_id}/complete`
- **Auth:** `X-Reqsora-Service-Key`
- **Tenant Authz:** Matches `delivery_id` + `organization_id`.
- **Request:** `NotificationDeliveryCompleteRequest` (`organization_id`, `status`: `SENT|FAILED|SKIPPED`, `provider_message_id?`, `error_message?`, `notification_id?`, `metadata`).
- **Response (`200`):** `NotificationDeliveryResponse`.
- **DB Ops:** Updates delivery status, sanitized error, `sent_at`, links `notification_id` if same org.
- **Errors:** `401`, `404`, `422`, `503`.
- **Callers:** `SWF-02`, `WF-09`.

#### `POST /api/internal/n8n/notifications/in-app`
- **Auth:** `X-Reqsora-Service-Key`
- **Tenant Authz:** Requires `user_id` to be member of `organization_id` (`403` otherwise); honors `in_app_enabled`, `muted_event_types`, `min_severity`.
- **Request:** `ServiceNotificationCreateRequest` (`organization_id`, `project_id?`, `user_id`, `event_type`, `title`, `message`, `severity`, `entity_type?`, `entity_id?`, `dedup_key`, `source_workflow?`).
- **Response (`200`):** `ServiceNotificationCreateResponse` (`created`, `duplicate`, `skipped_reason?`, `notification_id?`).
- **Idempotency:** Unique constraint `uq_notifications_user_dedup` on `(user_id, dedup_key)`.
- **Errors:** `401`, `403`, `404`, `422`, `503`.
- **Callers:** `SWF-02`, `WF-09`.

#### `GET /api/internal/n8n/notifications/deliveries?organization_id={org_id}&user_id={uid?}&limit=50`
- **Auth:** `X-Reqsora-Service-Key` | **Response:** `list[NotificationDeliveryResponse]` | **Callers:** `SWF-02`.

#### `GET /api/notifications/deliveries?limit=50`
- **Auth:** JWT Bearer + `X-Organization-ID` (returns only the authenticated user's own delivery history in the active org).

---

### 3.5 Approval Activity & Review Requests

- `GET /api/internal/n8n/approvals/pending?organization_id={org_id}&project_id={pid?}&min_age_hours=0` — Lists pending approvals with computed `age_hours`. (**Callers:** `WF-03`)
- `POST /api/internal/n8n/projects/{project_id}/approvals` — Creates `approvals` + initial `approval_activities` (`REQUESTED`), idempotent via optional `idempotency_key` (`uq_approval_activities_org_idem`). (**Callers:** `WF-03`, `WF-10`)
- `POST /api/internal/n8n/approvals/{approval_id}/activities` — Appends immutable reminder/escalation/notification activity, idempotent via optional `idempotency_key`. (**Callers:** `WF-03`, `WF-10`)
- `GET /api/automations/approvals/{approval_id}/activities` — JWT Bearer + `approval:read`. Returns activity timeline for org-scoped approval.

---

### 3.6 Deadline Monitoring Data

- `GET /api/internal/n8n/deadlines?organization_id={org_id}&window_days={1..90?}` — Returns active non-completed projects with upcoming/overdue target dates or tasks, respecting `project_automation_settings.deadline_monitoring_enabled` and `deadline_warning_days`. (**Callers:** `WF-04`)
- `GET /api/internal/n8n/projects/{project_id}/deadlines?organization_id={org_id}&window_days={1..90?}` — Single-project deadline snapshot. (**Callers:** `WF-04`)

---

### 3.7 Scope-Change Review Requests

- `GET /api/internal/n8n/projects/{project_id}/scope-changes/pending?organization_id={org_id}` — Pending `scope_changes` awaiting human review. (**Callers:** `WF-01`)
- `POST /api/internal/n8n/projects/{project_id}/scope-changes/review-request` — Creates or references `scope_changes` row, optionally opens `approvals` (`approval_type="SCOPE_CHANGE_REVIEW"`) + `approval_activities`, idempotent via `idempotency_key`. **Never** auto-approves or modifies `APPROVED` requirements. (**Callers:** `WF-01`)

---

### 3.8 Risk Assessment & Escalation History

- `POST /api/internal/n8n/projects/{project_id}/risks/assessments` — Records `risk_history` snapshot + `risk_detections` rows (validating optional `requirement_id` belongs to project/org). Returns `should_escalate` compared to `project_automation_settings.risk_escalation_threshold`. (**Callers:** `WF-02`)
- `POST /api/internal/n8n/projects/{project_id}/risks/escalations` — Records `risk_escalations` entry (idempotent via `uq_risk_escalations_org_idem`). (**Callers:** `WF-02`, `WF-12`)
- `GET /api/internal/n8n/projects/{project_id}/risks/escalations?organization_id={org_id}` — Lists project escalation history. (**Callers:** `WF-02`)
- `GET /api/automations/projects/{project_id}/risk-escalations` — JWT Bearer + `intelligence:read`.
- `POST /api/automations/risk-escalations/{escalation_id}/acknowledge` — JWT Bearer + `intelligence:review`.

---

### 3.9 Secure Document Retrieval & Extraction Result Submission

- `GET /api/internal/n8n/documents/{document_id}?organization_id={org_id}` — Returns safe metadata (`ServiceDocumentMetadataResponse`, no filesystem paths, no raw content). (**Callers:** `WF-05`)
- `GET /api/internal/n8n/documents/{document_id}/content?organization_id={org_id}` — Verifies tenant ownership, checks `document_extraction_enabled`, validates path strictly inside `STORAGE_ROOT` (prevents path traversal), returns binary stream with `X-Content-Type-Options: nosniff`. (**Callers:** `WF-05`)
- `POST /api/internal/n8n/documents/{document_id}/extraction-results` — Stores extracted text, page count, chunks (deduplicated by `chunk_index`), `document_processing_jobs`, and reviewable `requirement_ai_suggestions` (NEVER modifies `APPROVED` requirements). Idempotent via `idempotency_key` tracked on `document_versions.metadata_json`. (**Callers:** `WF-05`)

---

### 3.10 GitHub Activity Recording

- `POST /api/internal/n8n/projects/{project_id}/github/activity` — Upserts `pull_requests` (`uq_pull_requests_project_repo_num`), inserts `development_events` idempotently (`uq_dev_events_project_provider_type_ext`), sanitizes payloads, logs `integration_sync_logs` (`sync_mode="N8N_WORKFLOW"`). (**Callers:** `WF-06`)

---

### 3.11 Jira Mappings & Synchronization

- `GET /api/internal/n8n/projects/{project_id}/jira/mappings?organization_id={org_id}` — Lists project Jira mappings with site metadata. **Explicitly excludes OAuth tokens.** (**Callers:** `WF-07`)
- `POST /api/internal/n8n/projects/{project_id}/jira/sync-results` — Upserts `jira_issues` (`uq_jira_issues_project_key`) and mirrored `project_tasks`, updates mapping `last_synced_at`/`last_sync_status` + sanitized error, logs `integration_sync_logs`. (**Callers:** `WF-07`)

---

### 3.12 Project Reporting Data & Report Storage

- `GET /api/internal/n8n/projects/{project_id}/reporting-data?organization_id={org_id}` — Live DB aggregates (requirements, verified count, evidence coverage, open scope drifts, risks, pending approvals, synced PRs/Jira/docs/events) + `source_references`. Excludes private document content and secrets. (**Callers:** `WF-08`)
- `POST /api/internal/n8n/projects/{project_id}/reports` — Stores `generated_reports` row (idempotent via `uq_generated_reports_org_idem`) and optional artifact text under `REPORT_STORAGE_DIR` (path-traversal protected). (**Callers:** `WF-08`)

---

### 3.13 Retry Queue, Backoff, Attempt History & Dead-Letter

- `GET /api/internal/n8n/retry-queue?organization_id={org_id?}&limit=25&claim=false` — Lists (or atomically leases when `claim=true`) due `RETRYING` events with `retry_count < max_attempts`. (**Callers:** `SWF-03`)
- `POST /api/internal/n8n/retry-queue/{event_id}/result` — Records attempt outcome (`automation_retry_attempts`), applies exponential backoff, transitions to `DEAD_LETTER` when `retry_count >= max_attempts` or `DELIVERED` on success. (**Callers:** `SWF-03`)
- `GET /api/internal/n8n/dead-letter?organization_id={org_id?}&limit=50` — Lists dead-lettered events. (**Callers:** `SWF-03`)
- `GET /api/internal/n8n/events/{event_id}/attempts?organization_id={org_id}` — Lists per-attempt history. (**Callers:** `SWF-03`)
- User-facing JWT endpoints: `GET /api/automations/dead-letter`, `POST /api/automations/dead-letter/{event_id}/requeue`, `GET /api/automations/events/{event_id}/attempts`.

---

### 3.14 Centralized Automation Error Reporting

- `POST /api/internal/n8n/errors` — Sanitizes message and context (strips secrets/tokens/URL passwords/private content), validates `automation_event_id` belongs to `organization_id`, deduplicates via **org-scoped** `(organization_id, dedup_key)` (plus partial unique index for global `organization_id IS NULL` errors), never reads/mutates another tenant's row. (**Callers:** `SWF-03`, all workflows' Error Trigger)
- `GET /api/automations/errors?include_resolved=false&workflow_name={name?}&limit=50` — JWT Bearer + `automation:read`. Strict org scoping.
- `POST /api/automations/errors/{error_id}/resolve` — JWT Bearer + `automation:manage`.

---

### 3.15 Additional Service-to-Service Endpoints (P3)

- `POST /api/internal/n8n/deadlines/emit-events?organization_id={org_id}&window_days={1..90?}` — Emits deterministic `DEADLINE_APPROACHING` outbox events (`idempotency_key=deadline:{project_id}:{YYYY-MM-DD}`) without side effects on GET reads. (**Callers:** `WF-04`)
- `GET /api/internal/n8n/projects/{project_id}/github/mappings?organization_id={org_id}` — Lists project-mapped GitHub repositories (`mapping_id`, `github_repository_id`, `full_name`, `sync_enabled`, sync status). (**Callers:** `WF-06`)
- `GET /api/internal/n8n/documents/pending?organization_id={org_id}&project_id={pid?}&limit=50` — Lists `PENDING`/`FAILED` documents awaiting extraction. (**Callers:** `WF-05`)
- `GET /api/internal/n8n/reports/{report_id}/artifact?organization_id={org_id}` — Downloads stored report artifact (`application/pdf` genuine PDF binary, `.md`, `.html`, `.json`) with `X-Content-Type-Options: nosniff` and path-traversal protection. (**Callers:** `WF-08`)
- `GET /api/internal/n8n/projects/{project_id}/requirements?organization_id={org_id}` — Returns project requirements (with evidence counts) and linked evidence summaries. (**Callers:** `WF-01`, `WF-02`, `WF-08`)
- `GET /api/internal/n8n/notifications/preferences/{user_id}?organization_id={org_id}` — Returns channel/severity/muted preferences for an org member (`403` if non-member). (**Callers:** `SWF-02`, `WF-09`)

---

### 3.16 Organization Resolution, Project Listing, Retry Claim/Dispatch, Report Notifications & Error Queries

All endpoints below require `X-Reqsora-Service-Key` (`N8N_INBOUND_SERVICE_KEY`). Fail-closed: `503` if unset, `401` if invalid/missing.

#### Notification Enums (Authoritative)
- **Channels (`channel` / `channels[]`):** `IN_APP` | `EMAIL` | `SLACK` | `WEBHOOK`
- **Severities (`severity` / `min_severity`):** `INFO` | `WARNING` | `HIGH` | `CRITICAL`
  - Error log severities (`/errors`): `WARNING` | `ERROR` | `CRITICAL`
- **Risk levels & severities:** `LOW` | `MEDIUM` | `HIGH` | `CRITICAL`

#### `GET /api/internal/n8n/organizations`
- **Query:** `with_active_projects_only: bool = false`, `limit: int = 100` (`1..500`).
- **Response (`200`):** `list[ServiceOrganizationItem]`
```json
[
  {
    "organization_id": "a68cbdf8-b169-4bc5-9799-c84f033d39fc",
    "name": "Acme Corp",
    "slug": "acme-corp",
    "active_project_count": 3,
    "automations_enabled_project_count": 2,
    "created_at": "2026-12-17T10:00:00+00:00"
  }
]
```
- **Errors:** `401`, `422`, `503`. **Idempotency:** Safe read.

#### `GET /api/internal/n8n/projects?organization_id={org_id}`
- **Query:** `organization_id` (required UUID), `status` (optional, e.g. `ACTIVE`), `include_completed: bool = false`, `limit: int = 100` (`1..500`).
- **Tenant Isolation:** Strictly returns projects where `project.organization_id == organization_id`. Returns `404` if organization does not exist.
- **Response (`200`):** `list[ServiceProjectItem]`
```json
[
  {
    "project_id": "7ae75d4f-6b51-4729-afc0-ac0f6dfe92dd",
    "organization_id": "a68cbdf8-b169-4bc5-9799-c84f033d39fc",
    "name": "Billing Revamp",
    "description": "Core billing service migration",
    "status": "ACTIVE",
    "priority": "HIGH",
    "start_date": "2026-12-01",
    "target_date": "2027-01-15",
    "automations_enabled": true,
    "deadline_monitoring_enabled": true,
    "risk_escalation_enabled": true,
    "reporting_enabled": true,
    "created_at": "2026-12-01T08:00:00+00:00",
    "updated_at": "2026-12-18T12:00:00+00:00"
  }
]
```
- **Errors:** `401`, `404`, `422`, `503`. **Idempotency:** Safe read.

#### `POST /api/internal/n8n/retry-queue/claim`
- **Request:** `RetryQueueClaimRequest`
```json
{
  "organization_id": "a68cbdf8-b169-4bc5-9799-c84f033d39fc",
  "limit": 25,
  "lease_seconds": 300,
  "event_types": ["CHANGE_REQUEST_SUBMITTED"],
  "workflow_name": "SWF-03",
  "execution_id": "exec-901"
}
```
- **Response (`200`):** `list[RetryQueueClaimItem]` — each claimed row receives a dedicated `attempt_id` (`status="STARTED"` in `automation_retry_attempts`).
```json
[
  {
    "attempt_id": "11111111-2222-3333-4444-555555555555",
    "attempt_number": 2,
    "event_id": "2c8d1f70-9c74-4e54-b614-2c13aa904f2a",
    "organization_id": "a68cbdf8-b169-4bc5-9799-c84f033d39fc",
    "project_id": "7ae75d4f-6b51-4729-afc0-ac0f6dfe92dd",
    "event_type": "CHANGE_REQUEST_SUBMITTED",
    "entity_type": "change_request",
    "entity_id": "f4c761f1-23c1-443a-a731-518ea1b102ab",
    "idempotency_key": "cr:f4c761f1",
    "payload": { "title": "Add SSO" },
    "status": "RESERVED",
    "retry_count": 1,
    "max_attempts": 3,
    "locked_by": "SWF-03:exec-901",
    "lease_expires_at": "2026-12-22T00:25:00+00:00",
    "last_error_code": "UPSTREAM_502",
    "last_error": "Bad gateway"
  }
]
```
- **Errors:** `401`, `422`, `503`. **Idempotency:** Atomic conditional `UPDATE` guarantees only one worker claims each eligible event.

#### `POST /api/internal/n8n/retry-queue/{event_id}/dispatch`
- **Request:** `RetryDispatchRequest`
```json
{
  "organization_id": "a68cbdf8-b169-4bc5-9799-c84f033d39fc",
  "attempt_id": "11111111-2222-3333-4444-555555555555",
  "workflow_name": "SWF-03",
  "execution_id": "exec-901"
}
```
- **Response (`200`):** `RetryDispatchResponse`
```json
{
  "event_id": "2c8d1f70-9c74-4e54-b614-2c13aa904f2a",
  "attempt_id": "11111111-2222-3333-4444-555555555555",
  "attempt_number": 2,
  "event_type": "CHANGE_REQUEST_SUBMITTED",
  "handler": "outbound_webhook",
  "status": "DELIVERED",
  "retry_count": 1,
  "max_attempts": 3,
  "backoff_seconds": null,
  "next_retry_at": null,
  "dead_lettered": false,
  "error_message": null
}
```
- **Handlers:** `outbound_webhook` (re-dispatches through matching enabled `AutomationConfig`), `internal_deadline_check` (`DEADLINE_APPROACHING`), `project_disabled`, or `no_matching_webhook`.
- **Errors:** `401`, `404`, `409` (terminal event `DELIVERED`/`DEAD_LETTER`/`SKIPPED`), `422`, `503`.

#### `POST /api/internal/n8n/retry-queue/{event_id}/result`
- Accepts optional `attempt_id` to finalize the exact `STARTED` attempt row created by `/retry-queue/claim` (instead of inserting a duplicate attempt row). Rejects terminal states with `409 Conflict`.

#### `GET /api/internal/n8n/projects/{project_id}/stakeholders`
- **Query:** `organization_id` (required), `event_type=REPORT_GENERATED`, `channel=EMAIL`, `severity=INFO`, `roles=` (optional comma-separated).
- **Response (`200`):** `list[ProjectStakeholderItem]` (org members only, includes role + full notification channel preferences + `authorized_for_channel` + `skip_reason`).
- **Errors:** `401`, `403`, `404`, `422`, `503`. **Idempotency:** Safe read.

#### `POST /api/internal/n8n/projects/{project_id}/reports/{report_id}/notify`
- **Request:** `ReportNotifyRequest`
```json
{
  "organization_id": "a68cbdf8-b169-4bc5-9799-c84f033d39fc",
  "channels": ["IN_APP", "EMAIL"],
  "severity": "INFO",
  "roles": ["OWNER", "ADMIN", "PROJECT_MANAGER"],
  "message": "Weekly report is ready for review.",
  "source_workflow": "WF-10"
}
```
- **Response (`200`):** `ReportNotifyResponse`
```json
{
  "report_id": "9f11a44c-1f2e-4567-89ab-cdef01234567",
  "project_id": "7ae75d4f-6b51-4729-afc0-ac0f6dfe92dd",
  "organization_id": "a68cbdf8-b169-4bc5-9799-c84f033d39fc",
  "report_title": "Weekly Executive Health",
  "total_authorized": 2,
  "in_app_created": 2,
  "deliveries_reserved": 1,
  "duplicates": 0,
  "skipped": 1,
  "results": [
    {
      "user_id": "aaaa0000-0000-0000-0000-000000000001",
      "email": "owner@acme.io",
      "full_name": "Acme Owner",
      "role": "OWNER",
      "channel": "IN_APP",
      "action": "NOTIFIED",
      "reason": null,
      "notification_id": "bbbb0000-0000-0000-0000-000000000001",
      "delivery_id": null
    }
  ]
}
```
- **Idempotency:** In-app dedup key `report_ready:{report_id}:{user_id}`; delivery reservation key `report_ready:{report_id}:{user_id}:{channel}`. Re-running returns `action: "DUPLICATE"` without creating duplicates.
- **Errors:** `401`, `403`, `404`, `422`, `503`.

#### `GET /api/internal/n8n/errors`
- **Query:** `organization_id` (required), `include_resolved=false`, `workflow_name=`, `severity=` (`WARNING|ERROR|CRITICAL`), `limit=50` (`1..200`).
- **Response (`200`):** `list[AutomationErrorLogResponse]`. Requires **zero** SMTP, Slack, or Teams configuration.
- **Errors:** `401`, `422`, `503`.

---

### 3.17 Exact Response Examples for Core Contracts

#### `GET /api/internal/n8n/deadlines?organization_id={org_id}`
```json
[
  {
    "project_id": "7ae75d4f-6b51-4729-afc0-ac0f6dfe92dd",
    "organization_id": "a68cbdf8-b169-4bc5-9799-c84f033d39fc",
    "project_name": "Billing Revamp",
    "project_status": "ACTIVE",
    "priority": "HIGH",
    "target_date": "2026-12-25",
    "days_remaining": 3,
    "is_overdue": false,
    "deadline_warning_days": 7,
    "upcoming_tasks": [
      {
        "task_id": "33333333-4444-5555-6666-777777777777",
        "external_key": "OPS-1",
        "title": "Finish API hardening",
        "status": "IN_PROGRESS",
        "due_date": "2026-12-24",
        "days_remaining": 2,
        "is_overdue": false,
        "assignee_email": "dev@acme.io"
      }
    ],
    "overdue_tasks": [],
    "pending_approvals_count": 1
  }
]
```

#### `GET /api/internal/n8n/projects/{project_id}/reporting-data?organization_id={org_id}`
```json
{
  "organization_id": "a68cbdf8-b169-4bc5-9799-c84f033d39fc",
  "project_id": "7ae75d4f-6b51-4729-afc0-ac0f6dfe92dd",
  "project_name": "Billing Revamp",
  "project_status": "ACTIVE",
  "priority": "HIGH",
  "target_date": "2026-12-25",
  "generated_at": "2026-12-22T00:00:00+00:00",
  "metrics": {
    "total_requirements": 12,
    "verified_requirements": 8,
    "requirements_with_evidence": 10,
    "requirements_without_evidence": 2,
    "evidence_coverage_pct": 83.3,
    "open_scope_drift_findings": 1,
    "open_risks": 2,
    "critical_risks": 0,
    "pending_approvals": 1,
    "pull_requests_synced": 5,
    "jira_issues_synced": 9,
    "documents_ingested": 3,
    "development_events_total": 44
  },
  "source_references": [
    { "type": "requirement", "code": "REQ-001", "title": "OAuth2 SSO Login" }
  ]
}
```

#### `authorized[]` (inside `POST /api/internal/n8n/notifications/authorize-recipients`)
```json
{
  "user_id": "aaaa0000-0000-0000-0000-000000000001",
  "email": "owner@acme.io",
  "full_name": "Acme Owner",
  "role": "OWNER"
}
```

#### `POST /api/internal/n8n/projects/{project_id}/risks/escalations`
```json
// Request
{
  "organization_id": "a68cbdf8-b169-4bc5-9799-c84f033d39fc",
  "risk_detection_id": null,
  "automation_event_id": null,
  "severity": "HIGH",
  "risk_score": 82.5,
  "escalation_level": 2,
  "channel": "SLACK",
  "target_roles": ["OWNER", "ADMIN", "PROJECT_MANAGER"],
  "reason": "Risk score exceeded project threshold",
  "idempotency_key": "esc:proj-1:2026-12-22",
  "source_workflow": "WF-02"
}
// Response (201)
{
  "id": "88888888-9999-0000-1111-222222222222",
  "organization_id": "a68cbdf8-b169-4bc5-9799-c84f033d39fc",
  "project_id": "7ae75d4f-6b51-4729-afc0-ac0f6dfe92dd",
  "risk_detection_id": null,
  "automation_event_id": null,
  "severity": "HIGH",
  "risk_score": 82.5,
  "escalation_level": 2,
  "channel": "SLACK",
  "target_roles": ["OWNER", "ADMIN", "PROJECT_MANAGER"],
  "reason": "Risk score exceeded project threshold",
  "status": "ESCALATED",
  "idempotency_key": "esc:proj-1:2026-12-22",
  "source_workflow": "WF-02",
  "escalated_at": "2026-12-22T00:00:00+00:00",
  "acknowledged_by": null,
  "acknowledged_at": null,
  "created_at": "2026-12-22T00:00:00+00:00",
  "duplicate": false
}
```

---

## 4. External Configuration Still Required Before Live n8n Testing

1. Public HTTPS backend URL (`BACKEND_PUBLIC_URL`) reachable from n8n Cloud.
2. `N8N_INBOUND_SERVICE_KEY` (strong random secret stored in both `backend/.env` and n8n Credentials for `X-Reqsora-Service-Key`).
3. `N8N_CALLBACK_SECRET` (separate strong random secret for `POST /api/webhooks/n8n/callback`).
4. `N8N_OUTBOUND_API_KEY` / `N8N_OUTBOUND_SIGNING_SECRET` (separate outbound secrets).
5. `N8N_DEFAULT_BASE_URL` and Production Webhook URLs for each active draft workflow registered in **Automations → Add Webhook Mapping**.
6. Optional downstream credentials inside n8n Cloud (Slack, SMTP/Email, Jira Cloud OAuth, GitHub App, AI provider key).
