# Jira Cloud OAuth 2.0 (3LO) Integration Setup Guide

## 1. Create an Atlassian Developer App
1. Open the Atlassian Developer Console (`https://developer.atlassian.com/console/myapps/`).
2. Create a new **OAuth 2.0 integration** app.
3. Under **Permissions**, add Jira API scopes:
   - `read:jira-work`
   - `read:jira-user`
   - `offline_access` (automatically requested for refresh tokens)
4. Under **Authorization**, configure OAuth 2.0 (3LO) and add the callback URL:
   - Local dev: `http://localhost:5173/app/integrations/jira/callback`
   - (Or backend direct redirect if preferred: set `JIRA_REDIRECT_URI` accordingly.)

## 2. Configure Environment Variables (`backend/.env`)
```env
JIRA_CLIENT_ID=<your_atlassian_client_id>
JIRA_CLIENT_SECRET=<your_atlassian_client_secret>
JIRA_REDIRECT_URI=http://localhost:5173/app/integrations/jira/callback
JIRA_WEBHOOK_SECRET=<generate-a-strong-random-secret>
```

## 3. Webhook Registration (Optional Real-Time Updates)
In your Jira Cloud project or system webhooks settings:
- URL: `<BACKEND_PUBLIC_URL>/api/webhooks/jira`
- Events: `jira:issue_created`, `jira:issue_updated`, `jira:issue_deleted`
- Authentication header: either HMAC-SHA256 `X-Hub-Signature: sha256=<hmac>` or shared header `X-Jira-Webhook-Secret: <JIRA_WEBHOOK_SECRET>`

## 4. Connecting in REQSORA
1. Navigate to **Integrations → Jira Cloud** and click **Connect Jira**.
2. Approve the Atlassian OAuth consent screen.
3. Open a REQSORA **Project → Connectors → Jira** tab, select the Jira site & project key, and click **Map & Sync**.
4. Verify normalized Jira issues appear in the project overview and feed Scope Intelligence / Traceability.
