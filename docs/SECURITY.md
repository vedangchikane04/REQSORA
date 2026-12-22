# REQSORA Security Architecture & Controls

1. **Tenant Isolation:** Every organization/project query filters explicitly by `organization_id` after verifying `organization_members` membership for the authenticated JWT user (`app/api/dependencies.py`). Client-supplied organization or project IDs from unauthorized tenants return `403 Forbidden` or `404 Not Found`.
2. **Role-Based Access Control (RBAC):** Five hierarchical roles (`OWNER`, `ADMIN`, `PROJECT_MANAGER`, `MEMBER`, `VIEWER`) enforced server-side via permission tokens (`app/core/permissions.py`). Last-owner protection prevents leaving an organization without an `OWNER`.
3. **Credential Protection & Encryption at Rest:**
   - Passwords hashed using Argon2id (`pwdlib[argon2]`).
   - Third-party OAuth tokens (Jira, Slack, Google Drive) and n8n webhook shared secrets are encrypted with `Fernet` (`app/core/encryption.py`) before database persistence.
   - GitHub App private keys and AI/OAuth client secrets remain backend-only (`backend/.env`), excluded from `.gitignore` and never serialized to frontend schemas.
4. **OAuth CSRF & State Verification:** All OAuth/installation flows (`github`, `jira`, `slack`, `google-drive`) issue short-lived signed JWT state tokens binding `(organization_id, user_id, purpose)` and re-check organization permissions during callback handling.
5. **Inbound Webhook Authentication & Replay/Dedup Defense:**
   - GitHub: constant-time `hmac.compare_digest` on `X-Hub-Signature-256` + `github_webhook_deliveries` unique constraint.
   - Jira: HMAC-SHA256 `X-Hub-Signature` / `X-Jira-Webhook-Secret` + `inbound_webhook_events`.
   - Slack: `X-Slack-Request-Timestamp` freshness check (`<= 300s` replay window) + HMAC-SHA256 `v0` signature verification + event ID dedup.
   - Google Drive: `X-Goog-Channel-Token` constant-time match + channel/message dedup.
   - n8n Callbacks: `X-Reqsora-Secret` (plus legacy `X-DeliveryGuard-Secret` fallback) constant-time match, organization/entity ownership check, and `delivery_id` dedup.
6. **File Upload Validation & Path Safety:** Enforces allowed extension allowlist (`.pdf`, `.docx`, `.xlsx`, `.csv`, `.txt`, `.md`), non-empty checks, configurable MB size limit (`MAX_DOCUMENT_UPLOAD_MB`), sanitized filenames in `backend/storage/`, and `backend/storage/` exclusion from Git.
7. **AI & Chat Governance Guardrails:** AI never silently overwrites `APPROVED` requirements or approves Change Requests; Slack chat messages are strictly informational signals and never mark requirements `APPROVED`.
8. **Audit Logging:** Authentication, RBAC updates, approvals, sync runs, outbound tests, and n8n callbacks are persisted to `audit_logs`.
