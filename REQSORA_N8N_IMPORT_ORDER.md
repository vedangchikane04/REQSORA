# REQSORA — n8n Cloud Import Order & Configuration Guide

All import-ready workflow JSON files are located in **`n8n workflows - REPAIRED/`**.  
All workflows import with **`active: false`**. Do **not** activate any workflow until credentials, `api_base_url`, and staging tests are complete.

---

## Step 1 — Create Required Credentials in n8n Cloud (Before Importing)

Create these **three separate** credentials (do not reuse secrets across them):

| Credential Name (Suggested) | Type | Header / Value |
|---|---|---|
| `REQSORA Service API Key` | Header Auth / Custom Auth | `X-Reqsora-Service-Key: <N8N_INBOUND_SERVICE_KEY>` |
| `REQSORA Callback Secret` | Header Auth / Custom Auth | `X-Reqsora-Secret: <N8N_CALLBACK_SECRET>` |
| `REQSORA Inbound Webhook Secret` | Header Auth | `<auth_header_name>: <shared_secret>` matching REQSORA `AutomationConfig` |

Optional (for `WF-09 Notification Router` external channels):
- **SMTP credential** (for `Send Email`)
- **Slack OAuth2 credential** (for `Send Slack Message`)

---

## Step 2 — Import Supporting Sub-Workflows First

Import in this exact order so all sub-workflow IDs resolve cleanly:

1. **`SUB - Error Reporting.json`** (`QtMX2Z5Ixq8D1bGN`)
   - Bind **`REQSORA Service API Key`** to `Report Error to REQSORA`.
   - Do **NOT** set an Error Workflow on this workflow (prevents infinite recursion).
2. **`SUB - Validate and Reserve Event.json`** (`taRcsnkVZKnuxUrY`)
   - Bind **`REQSORA Service API Key`** to `Reserve Event (Atomic)`.
3. **`SUB - Record Result Callback.json`** (`AQvRM1G1gSjuS1C7`)
   - Bind **`REQSORA Callback Secret`** (`X-Reqsora-Secret`) to `POST Callback to REQSORA`.
   - Bind **`REQSORA Service API Key`** (`X-Reqsora-Service-Key`) to `Close Event in REQSORA`.
4. **`SUB - Retry and Recovery Handler.json`** (`YUv12K3zBtoCrI7P`)
   - Bind **`REQSORA Service API Key`** to `Dispatch Retry in REQSORA`.

---

## Step 3 — Import Central Error Workflow & Notification Router

5. **`WF-12 Central Error Monitoring.json`** (`9UNd7nKRpsYD86ER`)
   - Replace `https://REPLACE_WITH_REQSORA_API_BASE_URL` in `Prepare Error Context`.
   - Verify `Error Reporting` points to your imported **`SUB - Error Reporting`** (`QtMX2Z5Ixq8D1bGN`).
   - Do **NOT** set `WF-12` as its own Error Workflow.
6. **`WF-09 Notification Router.json`** (`Xoha9QGwXOLEhAcG`)
   - Bind **`REQSORA Service API Key`** to:
     - `Authorize Recipients`
     - `Reserve Delivery (Dedupe)`
     - `Create In-App Notification`
     - `Complete Delivery in REQSORA`
   - Optionally bind SMTP / Slack credentials and fill `from_email` / `slack_channel_id` in `Delivery Config`.
   - Leave Microsoft Teams unconfigured (not a contract channel; skipped automatically).

---

## Step 4 — Import Main Workflows

For each workflow below, replace `https://REPLACE_WITH_REQSORA_API_BASE_URL` with your HTTPS backend URL (no trailing slash), verify sub-workflow links, and confirm **`Error Workflow`** is set to **`WF-12 Central Error Monitoring`** (`9UNd7nKRpsYD86ER`).

| Order | Workflow File | ID | Auth Bindings Required |
|---|---|---|---|
| 7 | `WF-01 Requirement Lifecycle Automation.json` | `4qLeWfim9RHwRb5d` | Webhook: `REQSORA Inbound Webhook Secret`; HTTP: `REQSORA Service API Key` |
| 8 | `WF-02 Approval Automation.json` | `elhUoSvyriKLofZN` | Webhook: `REQSORA Inbound Webhook Secret`; HTTP (2): `REQSORA Service API Key` |
| 9 | `WF-03 Deadline Monitoring.json` | `S5Q0Iv1hWOeEvwNx` | Schedule (30m); HTTP (2): `REQSORA Service API Key` |
| 10 | `WF-04 Scope Change Detection.json` | `Qv8C58GNs3C3zAXf` | Webhook: `REQSORA Inbound Webhook Secret`; HTTP (2): `REQSORA Service API Key` |
| 11 | `WF-05 Risk Detection and Escalation.json` | `rbeCnksQoRVF1lqf` | Webhook: `REQSORA Inbound Webhook Secret`; HTTP (3): `REQSORA Service API Key` |
| 12 | `WF-06 Document Intelligence.json` | `re8P1ZJ5OG0A6BJB` | Webhook: `REQSORA Inbound Webhook Secret`; HTTP (3): `REQSORA Service API Key` |
| 13 | `WF-07 GitHub Activity Automation.json` | `acuQz9kB002n32Xn` | Webhook: `REQSORA Inbound Webhook Secret`; HTTP (3): `REQSORA Service API Key` |
| 14 | `WF-08 Jira Synchronization.json` | `Zv6Rk0Yc060P0yUi` | Webhook: `REQSORA Inbound Webhook Secret`; HTTP (3): `REQSORA Service API Key` |
| 15 | `WF-10 Scheduled Project Reporting.json` | `mbiOfeb17RApkbvE` | Schedule (Daily/Weekly/Monthly 08:00); HTTP (5): `REQSORA Service API Key` |
| 16 | `WF-11 Retry and Recovery Automation.json` | `qxdbk2a2Qjnjb027` | Schedule (5m); HTTP (2): `REQSORA Service API Key` |

> **Important Note on n8n Cloud Workflow IDs:** When n8n Cloud imports JSON files, it may assign new workflow IDs depending on your instance settings. After importing, open each workflow and double-check that every `Execute Workflow` node points to the actual imported ID of `SUB - Validate and Reserve Event`, `SUB - Record Result Callback`, `SUB - Retry and Recovery Handler`, `SUB - Error Reporting`, and `WF-09 Notification Router`, and that Workflow Settings → **Error Workflow** points to your imported `WF-12 Central Error Monitoring`.

---

## Step 5 — Controlled Activation & Smoke Testing Order

After binding credentials and updating `api_base_url`:

1. Activate `WF-12` and test `SUB - Error Reporting` manually against staging (`GET /api/internal/n8n/errors?organization_id=...` confirms sanitized row recorded).
2. Activate `WF-09 Notification Router` and test an `IN_APP`-only payload against a test user.
3. Smoke-test one webhook workflow (`WF-01`) with a valid signed payload and verify:
   - Event reserved in `automation_events`.
   - Callback accepted (`200`) at `/api/webhooks/n8n/callback`.
   - Duplicate event returns `200` (`already_processed`) without duplicate notification.
4. Smoke-test `WF-03` (deadlines), `WF-10` (reporting), and `WF-11` (retry queue) manually before enabling their schedules.
5. Register the webhook URLs in REQSORA `AutomationConfig` (`POST /api/automations`) using your outbound shared secret (`REQSORA Inbound Webhook Secret`).
