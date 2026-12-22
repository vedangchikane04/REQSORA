# Google Drive OAuth 2.0 Integration Setup Guide

## 1. Create Google Cloud OAuth Credentials
1. Open Google Cloud Console (`https://console.cloud.google.com/`), create or select a project.
2. Enable the **Google Drive API**.
3. Configure the **OAuth consent screen** and add least-privilege read scopes:
   - `https://www.googleapis.com/auth/drive.readonly`
   - `https://www.googleapis.com/auth/userinfo.email`
4. Create **OAuth 2.0 Client ID** (Web application) with authorized redirect URI:
   - `http://localhost:5173/app/integrations/google-drive/callback`

## 2. Configure Environment Variables (`backend/.env`)
```env
GOOGLE_CLIENT_ID=<your_google_client_id>
GOOGLE_CLIENT_SECRET=<your_google_client_secret>
GOOGLE_REDIRECT_URI=http://localhost:5173/app/integrations/google-drive/callback
GOOGLE_DRIVE_WEBHOOK_TOKEN=<optional-random-channel-token>
```

## 3. Sync & Document Intelligence Behavior
- Mapping a Google Drive folder in **Project → Connectors → Google Drive** triggers recursive file ingestion for supported formats (`.pdf`, `.docx`, `.xlsx`, `.csv`, `.txt`, `.md`).
- Native **Google Docs** and **Google Sheets** are exported via Google Drive API into `.docx` and `.xlsx`, hashed for deduplication/versioning, extracted, classified (`SOW`, `BRD`, `SRS`, `CONTRACT`, etc.), chunked, and indexed into `document_chunks`.
- Optional push notifications can target `POST /api/webhooks/google-drive` verified via `X-Goog-Channel-Token`.
