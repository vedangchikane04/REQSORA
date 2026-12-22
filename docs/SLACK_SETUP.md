# Slack App OAuth v2 & Events API Setup Guide

## 1. Create a Slack App
1. Go to `https://api.slack.com/apps` and click **Create New App → From scratch**.
2. Under **OAuth & Permissions → Scopes (Bot Token Scopes)**, add least-privilege read scopes:
   - `channels:read`
   - `channels:history`
   - `groups:read`
   - `groups:history`
   - `users:read`
3. Under **OAuth & Permissions → Redirect URLs**, add:
   - `http://localhost:5173/app/integrations/slack/callback`

## 2. Configure Environment Variables (`backend/.env`)
```env
SLACK_CLIENT_ID=<your_slack_client_id>
SLACK_CLIENT_SECRET=<your_slack_client_secret>
SLACK_REDIRECT_URI=http://localhost:5173/app/integrations/slack/callback
SLACK_SIGNING_SECRET=<your_slack_signing_secret>
```

## 3. Enable Events API (Optional Real-Time Ingestion)
1. Under **Event Subscriptions**, toggle **Enable Events** on.
2. Request URL: `<BACKEND_PUBLIC_URL>/api/webhooks/slack` (REQSORA automatically handles Slack's signed `url_verification` challenge).
3. Subscribe to bot events: `message.channels`, `message.groups`.
4. Invite the REQSORA bot to only the authorized project channels (`/invite @REQSORA`).

## 4. Governance Policy Note
REQSORA ingests Slack channel messages and thread replies strictly as supporting discussion signals for evidence review and scope drift detection. A Slack message **never** promotes a requirement or change request to `APPROVED`.
