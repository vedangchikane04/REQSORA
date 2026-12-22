# n8n Automation Integration Guide

REQSORA implements the complete **Automation Outbox, Service-to-Service API & Inbound Callback Infrastructure** for connecting externally managed n8n Cloud (or self-hosted n8n) workflows. **Actual n8n workflows are not created in this repository.**

For the full per-endpoint contract covering all 12 main workflows (`WF-01`–`WF-12`) and 4 supporting sub-workflows (`SWF-01`–`SWF-04`), see [N8N_INTEGRATION_CONTRACT.md](N8N_INTEGRATION_CONTRACT.md).

---

## 1. Environment Configuration (`backend/.env`)

Keep **inbound** (`n8n -> REQSORA`) and **outbound** (`REQSORA -> n8n`) credentials strictly separate:

```env
N8N_DEFAULT_BASE_URL=https://your-workspace.app.n8n.cloud
# Inbound (n8n -> REQSORA)
N8N_INBOUND_SERVICE_KEY=<generate-strong-random-key>
N8N_CALLBACK_SECRET=<generate-separate-strong-random-secret>
ALLOW_LEGACY_CALLBACK_HEADER=false
# Outbound (REQSORA -> n8n)
N8N_OUTBOUND_API_KEY=<generate-separate-outbound-key>
N8N_OUTBOUND_SIGNING_SECRET=<generate-separate-signing-secret>
# Timeouts, leasing & unified retry backoff
N8N_OUTBOUND_TIMEOUT_SECONDS=15
N8N_MAX_RETRIES=3
N8N_EVENT_LEASE_SECONDS=300
N8N_RETRY_BASE_BACKOFF_SECONDS=60
N8N_RETRY_MAX_BACKOFF_SECONDS=3600
REPORT_STORAGE_DIR=
```

---

## 2. Authentication Model

| Direction | Header(s) | Env Variable | Fail-Closed |
| --- | --- | --- | --- |
| **n8n → REQSORA Service API (`/api/internal/n8n/*`)** | `X-Reqsora-Service-Key` | `N8N_INBOUND_SERVICE_KEY` | `503` if unset, `401` if invalid |
| **n8n → REQSORA Callback (`/api/webhooks/n8n/callback`)** | `X-Reqsora-Secret` *(legacy `X-DeliveryGuard-Secret` disabled unless `ALLOW_LEGACY_CALLBACK_HEADER=true`)* | `N8N_CALLBACK_SECRET` | `503` if unset, `401` if invalid |
| **REQSORA → n8n Outbound Webhooks** | `X-Reqsora-Outbound-Key`, `X-Reqsora-Signature` (HMAC-SHA256), `X-Reqsora-Idempotency-Key`, `X-Reqsora-Event` | `N8N_OUTBOUND_API_KEY`, per-config Fernet-encrypted secret, fallback `N8N_OUTBOUND_SIGNING_SECRET` | Never falls back to inbound keys or `JWT_SECRET_KEY` |

---

## 3. Supported Outbound Event Types (`GET /api/automations/event-types`)

All 12 domain events are now emitted deterministically by the backend:
- `SCOPE_DRIFT_DETECTED`
- `HIGH_RISK_DETECTED`
- `CRITICAL_RISK_DETECTED`
- `EVIDENCE_MISSING`
- `CHANGE_REQUEST_SUBMITTED`
- `APPROVAL_REQUIRED`
- `APPROVAL_COMPLETED`
- `PROJECT_HEALTH_CHANGED`
- `DEADLINE_APPROACHING` *(via `POST /api/internal/n8n/deadlines/emit-events`)*
- `INTEGRATION_SYNC_FAILED`
- `BLOCKER_CREATED`
- `BLOCKER_RESOLVED`
- `*` (wildcard subscriber)

---

## 4. Unified Retry, Backoff & Dead-Letter Behavior
- Both outbound webhook dispatch (`AutomationService`) and the n8n retry queue (`N8nIntegrationService`) share a single capped exponential backoff helper (`calculate_backoff_seconds`): `min(N8N_RETRY_MAX_BACKOFF_SECONDS, N8N_RETRY_BASE_BACKOFF_SECONDS * 2^(attempt - 1))` seconds.
- `AutomationEvent.max_attempts` respects `ProjectAutomationSettings.max_retry_attempts` and matching `AutomationConfig.max_retries`.
- Terminal states (`DELIVERED`, `DEAD_LETTER`, `SKIPPED`) are protected against accidental re-dispatch or retry mutation.
- Operators can requeue dead-letter events via `POST /api/automations/dead-letter/{event_id}/requeue` (preserving monotonic `attempt_number` in `automation_retry_attempts`).

---

## 5. Inbound Callback Endpoint (`POST /api/webhooks/n8n/callback`)

**Required Header:** `X-Reqsora-Secret: <N8N_CALLBACK_SECRET>`

Supported `callback_type` values:
- `APPROVAL_DECISION` — Status strictly restricted to `APPROVED` or `REJECTED`; refuses to overwrite already-decided approvals or change requests (`409`).
- `CORRECTIVE_ACTION_UPDATE`
- `SCOPE_CHANGE_REVIEW`
- `RISK_ESCALATION`
- `DOCUMENT_EXTRACTION_COMPLETED`
- `REPORT_GENERATED`
- `SYNC_COMPLETED`
- `WORKFLOW_RESULT`
- `NOTIFICATION_RESULT`
- `AUTOMATION_STATUS`

Reusing a `delivery_id` with the **same** payload SHA-256 returns `200 {"status": "duplicate", "processed": false}`; reusing it with a **different** payload returns **`409 Conflict`**.
