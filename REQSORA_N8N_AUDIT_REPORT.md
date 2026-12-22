# REQSORA — n8n Workflow Audit, Repair & Static Validation Report

**Generated:** 2026-12-22  
**Source Exports (Preserved Unchanged):** `n8n workflows/` (16 JSON files)  
**Repaired Output Folder:** `n8n workflows - REPAIRED/` (16 JSON files)  
**Authoritative Contract:** `docs/N8N_INTEGRATION_CONTRACT.md` & live FastAPI code (`backend/app/api/routes/n8n_internal.py`, `backend/app/api/routes/webhooks.py`, `backend/app/schemas/n8n_integration.py`, `backend/app/schemas/governance.py`)  
**Backend Database:** Untouched (`deliveryguard_db`, Alembic head `0005_audit_fixes_p0_p3`). No backend edits or migrations were required.  
**Workflow Activation State:** All 16 repaired workflows remain **`active: false`**.

---

## Executive Summary

All **16 exported n8n workflows** (12 main workflows + 4 supporting sub-workflows) were audited against the actual REQSORA FastAPI routes and Pydantic schemas, repaired into `n8n workflows - REPAIRED/`, and statically validated with **0 errors**.

The audit identified **critical runtime blockers** across the original exports that would have caused 100% failure upon execution:

1. **Singular `automation_enabled` typo (WF-01, WF-02, WF-04, WF-05, WF-06, WF-07, WF-08)** — Backend returns `automations_enabled` (plural). Every one of these 7 workflows always exited with `settings_unavailable`.
2. **Missing envelope fields in schedulers (WF-03, WF-10)** — `mkEnvelope()` emitted `event_version: 1` and `occurred_at`, omitting `schema_version: '1.0'` and `timestamp`, causing `SUB - Validate and Reserve Event` to reject **100%** of scheduled deadline and report events.
3. **Pydantic `422 Unprocessable Entity` payload mismatches:**
   - **SUB - Error Reporting:** sent `error_message` instead of required `message`.
   - **WF-02 Approval Automation:** omitted required `activity_type` and `summary` on `POST /approvals/{id}/activities`.
   - **WF-04 Scope Change Detection:** omitted required `title` and sent unvalidated non-contract fields on `POST /scope-changes/review-request`.
   - **WF-05 Risk Detection and Escalation:** omitted required `overall_risk_score`, sent lowercase `risk_level`, and omitted required `reason` on `POST /risks/escalations`.
   - **WF-06 Document Intelligence:** rejected 100% of documents with `document_limits_unavailable` (expected top-level `document_limits` on `/settings`) and sent lowercase `'extracted'|'needs_ocr'|...` instead of `'COMPLETED'|'FAILED'`.
   - **WF-10 Scheduled Project Reporting:** omitted required `title` and sent raw wrapper object instead of `ServiceReportStoreRequest` (`report_type`, `title`, `summary_json`, `source_references`, `content_format`).
4. **Silently dropped ingestion payloads (WF-07, WF-08)** — Sent legacy flat objects instead of `pull_requests[]`/`events[]` (WF-07) and `issues[]`/`status` (WF-08), and never fetched `/github/mappings` or `/jira/mappings`.
5. **WF-03 null coercion bug** — `Number(null)` evaluates to `0` in JavaScript, causing projects with `target_date: null` to emit false `project_due_today` reminders.
6. **WF-11 schedule bug** — `Every 5 Minutes` omitted `minutesInterval: 5`, causing n8n to run it every 1 minute.
7. **Reservation outage HTTP status bug (SUB - Validate and Reserve Event)** — Network/backend errors were mapped to `reservation_status: 'rejected'`, making parent webhooks return `403` instead of `503`.
8. **Missing `settings.errorWorkflow`** — None of the 14 non-error workflows were wired to `WF-12 Central Error Monitoring` (`9UNd7nKRpsYD86ER`).
9. **WF-10 email notification status misclassification** — Backend returns `action: "RESERVED"` for queued email deliveries; WF-10 previously mapped `RESERVED` to `skipped`.

---

## Per-Workflow Audit & Repair Matrix

| # | Workflow File | ID | Issues Discovered | Corrections Applied | Static Validation |
|---|---|---|---|---|---|
| 1 | `SUB - Error Reporting.json` | `QtMX2Z5Ixq8D1bGN` | `error_message` instead of required `message`; `clean()` missed URL creds, signed URL query params, and REQSORA auth headers; missing `workflow_id`/`node_name`. | Renamed `error_message` → `message`, added `workflow_id`/`node_name`, strengthened `clean()` regex, annotated `X-Reqsora-Service-Key`. Kept `errorWorkflow` unset to prevent recursion. | PASS (4 nodes, 1 HTTP, 0 errors) |
| 2 | `SUB - Record Result Callback.json` | `AQvRM1G1gSjuS1C7` | `clean()` missed URL creds/signed params; `automation_event_id`/`event_row_id` not UUID-validated; both HTTP nodes lacked clear credential separation notes; missing `errorWorkflow`. | Strengthened `clean()`, UUID-validated `event_row_id`/`automation_event_id`, enforced field length caps, annotated separate `X-Reqsora-Secret` (callback) vs `X-Reqsora-Service-Key` (event close), set `errorWorkflow`. | PASS (8 nodes, 2 HTTP, 0 errors) |
| 3 | `SUB - Retry and Recovery Handler.json` | `YUv12K3zBtoCrI7P` | `Format Dispatch Result` dropped `attempt_id` and `attempt_number`; missing `errorWorkflow`. | Added `attempt_id` and `attempt_number` to `Format Dispatch Result`, annotated `X-Reqsora-Service-Key`, set `errorWorkflow`. | PASS (6 nodes, 1 HTTP, 0 errors) |
| 4 | `SUB - Validate and Reserve Event.json` | `taRcsnkVZKnuxUrY` | Rejected scheduler envelopes using `occurred_at`/`event_version: 1`; mapped backend HTTP errors to `rejected` (causing `403` instead of `503`); missing `errorWorkflow`. | Accepted both `timestamp`/`occurred_at` and `schema_version`/`event_version: 1`; mapped reservation HTTP error to `'unavailable'` (`503`); annotated `X-Reqsora-Service-Key`; set `errorWorkflow`. | PASS (6 nodes, 1 HTTP, 0 errors) |
| 5 | `WF-01 Requirement Lifecycle Automation.json` | `4qLeWfim9RHwRb5d` | Singular `automation_enabled`; read top-level policy fields not on `/settings`; did not pass `severity` to WF-09; missing `errorWorkflow`. | Changed to `automations_enabled`; read `notification_policies`, `escalation`, `stakeholder_recipient_ids`, `timezone` from `custom_settings` with `default_channels` fallback; passed `severity` to WF-09; set `errorWorkflow`. | PASS (13 nodes, 1 HTTP, 3 sub, 0 errors) |
| 6 | `WF-02 Approval Automation.json` | `elhUoSvyriKLofZN` | Singular `automation_enabled`; ignored `approval_reminders_enabled`; `POST /approvals/{id}/activities` missed required `activity_type` & `summary`; `Has Record to Store` didn't verify `approval_id`; didn't pass `severity` to WF-09. | Fixed `automations_enabled`, honored `approval_reminders_enabled`, read extended config from `custom_settings`, guarded UUID `approval_id`, mapped body to `ApprovalActivityCreateRequest`, passed `severity` to WF-09, set `errorWorkflow`. | PASS (15 nodes, 2 HTTP, 3 sub, 0 errors) |
| 7 | `WF-03 Deadline Monitoring.json` | `S5Q0Iv1hWOeEvwNx` | `mkEnvelope` omitted `schema_version` & `timestamp`; `Number(null) === 0` caused false `project_due_today` for projects without `target_date`; `upcoming_tasks` due within 1 day had no bucket; missing `errorWorkflow`. | Added `schema_version: '1.0'` and `timestamp`; guarded `days_remaining === null`; added `tasks_due_soon` bucket from `upcoming_tasks`; verified project-level `upcoming_tasks` & `overdue_tasks` handling; set `errorWorkflow`. | PASS (10 nodes, 2 HTTP, 3 sub, 0 errors) |
| 8 | `WF-04 Scope Change Detection.json` | `Qv8C58GNs3C3zAXf` | Singular `automation_enabled`; ignored `scope_change_review_enabled`; `POST /scope-changes/review-request` missed required `title` and sent unvalidated fields; non-UUID `affected_requirement_ids` risk; didn't pass `severity` to WF-09. | Fixed `automations_enabled` & `scope_change_review_enabled`, read `custom_settings`, filtered `affected_requirement_ids` to UUIDs, mapped payload to `ScopeChangeReviewSubmitRequest`, passed `severity` to WF-09, set `errorWorkflow`. | PASS (15 nodes, 2 HTTP, 3 sub, 0 errors) |
| 9 | `WF-05 Risk Detection and Escalation.json` | `rbeCnksQoRVF1lqf` | Singular `automation_enabled`; ignored `risk_escalation_enabled`/`risk_escalation_threshold`; `POST /risks/assessments` missed `overall_risk_score` and sent lowercase `risk_level`; `POST /risks/escalations` missed `reason`; didn't check backend `should_escalate`. | Fixed `automations_enabled`, honored threshold/toggle, mapped both endpoints to exact Pydantic schemas with UPPERCASE enums and `automation_event_id`, wired `Should Escalate` to backend `should_escalate` and `!$json.error`, passed `severity` to WF-09, set `errorWorkflow`. | PASS (17 nodes, 3 HTTP, 3 sub, 0 errors) |
| 10 | `WF-06 Document Intelligence.json` | `re8P1ZJ5OG0A6BJB` | Rejected 100% of docs with `document_limits_unavailable`; singular `automation_enabled`; ignored `document_extraction_enabled`; sent `'extracted'|'needs_ocr'|...` instead of `'COMPLETED'|'FAILED'`; missing `errorWorkflow`. | Fixed `automations_enabled` & `document_extraction_enabled`, read `document_limits` from `custom_settings` (default 20 MB, `application/pdf` & `text/plain`), mapped to `DocumentExtractionResultRequest` (`COMPLETED|FAILED`, `extracted_text`, `chunks[]`, `requirement_suggestions[]`, `error_message`), preserved `extraction_outcome` in callback details, set `errorWorkflow`. | PASS (18 nodes, 3 HTTP, 2 sub, 0 errors) |
| 11 | `WF-07 GitHub Activity Automation.json` | `acuQz9kB002n32Xn` | Singular `automation_enabled`; ignored `github_sync_enabled`; expected `repository_mapping` on `/settings`; `POST /github/activity` sent flat payload lacking `pull_requests[]` & `events[]`; didn't pass `severity` to WF-09. | Inserted `Load GitHub Mappings` (`GET /projects/{id}/github/mappings`, `alwaysOutputData: true`), handled mapping HTTP errors cleanly, fixed `automations_enabled`/`github_sync_enabled`, mapped exact `GitHubActivityIngestRequest`, passed `severity` to WF-09, set `errorWorkflow`. | PASS (16 nodes, 3 HTTP, 3 sub, 0 errors) |
| 12 | `WF-08 Jira Synchronization.json` | `Zv6Rk0Yc060P0yUi` | Singular `automation_enabled`; ignored `jira_sync_enabled`; expected `jira_mapping` on `/settings`; `POST /jira/sync-results` sent flat payload lacking `issues[]` and used `sync_status` instead of `status`; didn't pass `severity` to WF-09. | Inserted `Load Jira Mappings` (`GET /projects/{id}/jira/mappings`, `alwaysOutputData: true`), handled mapping HTTP errors cleanly, fixed `automations_enabled`/`jira_sync_enabled`, mapped exact `JiraSyncIngestRequest`, passed `severity` to WF-09, set `errorWorkflow`. | PASS (16 nodes, 3 HTTP, 3 sub, 0 errors) |
| 13 | `WF-09 Notification Router.json` | `Xoha9QGwXOLEhAcG` | Stale `// UNVERIFIED` comment on `authorized[]`; Slack `provider_response_id` read only `message_timestamp`; missing `errorWorkflow` and credential notes. | Verified `authorized[]` (`{user_id, email, full_name, role}`), broadened Slack `provider_response_id` to `$json.message_timestamp \|\| $json.ts \|\| ''`, verified `Restore Delivery Context` merges `Ready To Send` + reserve output via `mode: "raw"`, kept `teams` rejected as non-contract channel, annotated channel/service credentials, set `errorWorkflow`. | PASS (30 nodes, 4 HTTP, 0 errors) |
| 14 | `WF-10 Scheduled Project Reporting.json` | `mbiOfeb17RApkbvE` | `mkEnvelope` omitted `schema_version` & `timestamp`; `POST /projects/{id}/reports` omitted required `title` and sent wrong shape; `Build Result Notified` treated `RESERVED` email deliveries as `skipped`; `Build Result Saved Only` read removed fields; missing `errorWorkflow`. | Added `schema_version: '1.0'` & `timestamp`, mapped to exact `ServiceReportStoreRequest` (`report_type`, `title`, `summary_json`, `source_references`, `content_format`), used `pairedItem` safely, tracked `action === 'RESERVED'` as `'queued'`, cleaned `Build Result Saved Only`, kept `Notify Stakeholders` aligned with `ReportNotifyRequest`, set `errorWorkflow`. | PASS (20 nodes, 5 HTTP, 2 sub, 0 errors) |
| 15 | `WF-11 Retry and Recovery Automation.json` | `qxdbk2a2Qjnjb027` | `Every 5 Minutes` trigger omitted `minutesInterval: 5` (ran every 1 minute); missing `errorWorkflow`. | Added `minutesInterval: 5`, verified `claim → splitOut → dispatch` contract and `attempt_id` preservation, annotated `X-Reqsora-Service-Key`, set `errorWorkflow`. | PASS (7 nodes, 2 HTTP, 1 sub, 0 errors) |
| 16 | `WF-12 Central Error Monitoring.json` | `9UNd7nKRpsYD86ER` | Unsafe nested access on `$json.workflow.id` / `$json.execution.id` / `$json.execution.error`; name-only self-recursion guard. | Added optional chaining and ID-based recursion guard (`9UNd7nKRpsYD86ER`, `QtMX2Z5Ixq8D1bGN`). Kept `errorWorkflow` unset to prevent infinite loops. | PASS (4 nodes, 0 HTTP, 1 sub, 0 errors) |

---

## Backend Endpoints & Schemas Verified

All HTTP Request nodes across the 16 workflows were matched against the **51 registered FastAPI routes** parsed directly from `backend/app/api/routes/n8n_internal.py` and `backend/app/api/routes/webhooks.py`. Required fields were cross-checked directly against all **20 Pydantic request models** in `backend/app/schemas/n8n_integration.py` and `backend/app/schemas/governance.py`:

- `POST /api/internal/n8n/events/reserve` (`EventReserveRequest`) — `X-Reqsora-Service-Key`
- `POST /api/internal/n8n/events/{event_id}/complete` (`EventCompleteRequest`) — `X-Reqsora-Service-Key`
- `POST /api/internal/n8n/events/{event_id}/fail` (`EventFailRequest`) — `X-Reqsora-Service-Key`
- `GET /api/internal/n8n/organizations` — `X-Reqsora-Service-Key`
- `GET /api/internal/n8n/projects` — `X-Reqsora-Service-Key`
- `GET /api/internal/n8n/projects/{project_id}/settings` (`ProjectAutomationSettingsResponse`) — `X-Reqsora-Service-Key`
- `GET /api/internal/n8n/deadlines` (`list[DeadlineProjectItem]`) — `X-Reqsora-Service-Key`
- `POST /api/internal/n8n/approvals/{approval_id}/activities` (`ApprovalActivityCreateRequest`) — `X-Reqsora-Service-Key`
- `POST /api/internal/n8n/projects/{project_id}/scope-changes/review-request` (`ScopeChangeReviewSubmitRequest`) — `X-Reqsora-Service-Key`
- `POST /api/internal/n8n/projects/{project_id}/risks/assessments` (`RiskAssessmentSubmitRequest`) — `X-Reqsora-Service-Key`
- `POST /api/internal/n8n/projects/{project_id}/risks/escalations` (`RiskEscalationCreateRequest`) — `X-Reqsora-Service-Key`
- `GET /api/internal/n8n/documents/{document_id}/content` — `X-Reqsora-Service-Key`
- `POST /api/internal/n8n/documents/{document_id}/extraction-results` (`DocumentExtractionResultRequest`) — `X-Reqsora-Service-Key`
- `GET /api/internal/n8n/projects/{project_id}/github/mappings` — `X-Reqsora-Service-Key`
- `POST /api/internal/n8n/projects/{project_id}/github/activity` (`GitHubActivityIngestRequest`) — `X-Reqsora-Service-Key`
- `GET /api/internal/n8n/projects/{project_id}/jira/mappings` — `X-Reqsora-Service-Key`
- `POST /api/internal/n8n/projects/{project_id}/jira/sync-results` (`JiraSyncIngestRequest`) — `X-Reqsora-Service-Key`
- `POST /api/internal/n8n/notifications/authorize-recipients` (`RecipientAuthorizeRequest`) — `X-Reqsora-Service-Key`
- `POST /api/internal/n8n/notifications/deliveries/reserve` (`NotificationDeliveryReserveRequest`) — `X-Reqsora-Service-Key`
- `POST /api/internal/n8n/notifications/deliveries/{delivery_id}/complete` (`NotificationDeliveryCompleteRequest`) — `X-Reqsora-Service-Key`
- `POST /api/internal/n8n/notifications/in-app` (`ServiceNotificationCreateRequest`) — `X-Reqsora-Service-Key`
- `GET /api/internal/n8n/projects/{project_id}/reporting-data` — `X-Reqsora-Service-Key`
- `POST /api/internal/n8n/projects/{project_id}/reports` (`ServiceReportStoreRequest`) — `X-Reqsora-Service-Key`
- `POST /api/internal/n8n/projects/{project_id}/reports/{report_id}/notify` (`ReportNotifyRequest`) — `X-Reqsora-Service-Key`
- `POST /api/internal/n8n/retry-queue/claim` (`RetryQueueClaimRequest`) — `X-Reqsora-Service-Key`
- `POST /api/internal/n8n/retry-queue/{event_id}/dispatch` (`RetryDispatchRequest`) — `X-Reqsora-Service-Key`
- `POST /api/internal/n8n/errors` (`AutomationErrorReportRequest`) — `X-Reqsora-Service-Key`
- `POST /api/webhooks/n8n/callback` (`N8nInboundCallbackRequest`) — `X-Reqsora-Secret` (distinct credential!)

---

## Required n8n Credentials & Manual Configuration

Workflow exports intentionally contain **no credentials and no real secrets**. After importing into n8n Cloud, configure and bind:

1. **Credential 1 — `REQSORA Service API Key` (`httpTemplatedCustomAuth` / Header Auth)**
   - Header: `X-Reqsora-Service-Key`
   - Value: matches backend `N8N_INBOUND_SERVICE_KEY`
   - Used on **every** `/api/internal/n8n/*` HTTP Request node (see node `notes`).
2. **Credential 2 — `REQSORA Callback Secret` (`httpTemplatedCustomAuth` / Header Auth)**
   - Header: `X-Reqsora-Secret`
   - Value: matches backend `N8N_CALLBACK_SECRET`
   - Used **only** on `SUB - Record Result Callback` → `POST Callback to REQSORA` (`/api/webhooks/n8n/callback`). **Never reuse Credential 1 here.**
3. **Credential 3 — `REQSORA Inbound Webhook Secret` (`headerAuth`)**
   - Matches the `auth_header_name` & `shared_secret` configured per REQSORA `AutomationConfig` (default header `X-Reqsora-Signature`).
   - Used on webhook triggers in `WF-01`, `WF-02`, `WF-04`, `WF-05`, `WF-06`, `WF-07`, `WF-08`.
4. **Optional Channel Credentials (WF-09 Notification Router only):**
   - SMTP (`emailSend`) + set `from_email` in `Delivery Config` node.
   - Slack OAuth2 (`slack`) + set `slack_channel_id` in `Delivery Config` node.
   - Microsoft Teams is **not** a contract channel (`IN_APP`, `EMAIL`, `SLACK`, `WEBHOOK` only) and is skipped cleanly without calling delivery reserve.
5. **Base URL Replacement:**
   - Replace `https://REPLACE_WITH_REQSORA_API_BASE_URL` in `Prepare Event and Config` / `Prepare Config` / `Report Config` / `Prepare Error Context` with your deployed HTTPS REQSORA backend URL (no trailing slash).

---

## Remaining Unresolved / External Items

- **Microsoft Teams notification channel:** Not supported by backend enum (`IN_APP|EMAIL|SLACK|WEBHOOK`). Kept cleanly skipped in `WF-09`.
- **DOCX text extraction in WF-06:** `Extract PDF Text` and `Extract Plain Text` are implemented; DOCX is explicitly marked `unsupported` (`docx_extraction_not_implemented`) until an extraction node/service is added.
- **Project-level custom policies (`custom_settings`):** `WF-01`, `WF-02`, `WF-04`, `WF-05`, `WF-06`, `WF-07`, `WF-08` safely fall back to top-level `default_channels` and sensible defaults (e.g., 20 MB document limit) when `custom_settings` is empty. Configure optional `notification_policies`, `escalation`, `stakeholder_recipient_ids`, `authorized_approver_ids`, `risk_policy`, `github_policy`, `jira_policy`, or `document_limits` under `ProjectAutomationSettings.custom_settings` as needed.
- **WF-09 email delivery after WF-10 `/reports/{report_id}/notify`:** Backend atomically reserves `EMAIL` deliveries (`action: "RESERVED"`) and creates `IN_APP` notifications (`action: "NOTIFIED"`). Sending reserved email rows via n8n SMTP requires either calling WF-09 or adding a separate delivery-poller trigger if desired.

---

## Validation Status: Static vs. Runtime

| Check Type | Executed? | Result |
|---|---|---|
| JSON parsing & required top-level fields | **Yes (Static)** | **16/16 PASS** |
| Unique node IDs & names, no dangling/orphan nodes | **Yes (Static)** | **16/16 PASS** |
| Sub-workflow ID reference integrity | **Yes (Static)** | **16/16 PASS** |
| `$('Node Name')` expression reference integrity | **Yes (Static)** | **16/16 PASS** |
| Node.js syntax check (`node --check`) on all `jsCode` & `={{ ... }}` expressions | **Yes (Static)** | **16/16 PASS** |
| HTTP method & path match against 51 FastAPI routes | **Yes (Static)** | **16/16 PASS** |
| Pydantic required-field check against 20 request models | **Yes (Static)** | **PASS** |
| Secret scan & obsolete `automation_enabled` check | **Yes (Static)** | **16/16 PASS** |
| `errorWorkflow` & recursion-guard check | **Yes (Static)** | **16/16 PASS** |
| Backend integration suite on PostgreSQL `reqsora_test` | **Yes (Prior step)** | **37/37 PASS** |
| **Live n8n Cloud import & execution test** | **No (Not authorized / credentials & public URL not configured)** | **Pending user import** |

> Static validation confirms structural, syntactic, and backend-contract alignment. **Live n8n Cloud runtime testing has NOT been performed** and must be executed in a staging environment after credentials and the public HTTPS backend URL are configured.
