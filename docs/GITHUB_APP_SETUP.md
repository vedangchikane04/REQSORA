# GitHub App Setup Guide (REQSORA)

REQSORA integrates with GitHub via a **GitHub App** (never personal access tokens or repository cloning). The backend authenticates using short-lived **RS256 App JWTs** exchanged for 1-hour installation access tokens in memory, and verifies incoming webhooks using **HMAC-SHA256 (`X-Hub-Signature-256`)**.

---

## 1. Create the GitHub App

1. Navigate to **GitHub -> Settings -> Developer settings -> GitHub Apps -> New GitHub App** (or under your GitHub Organization settings).
2. Configure basic details:
   - **GitHub App name:** e.g. `REQSORA Dev` (note the URL slug, e.g. `reqsora-dev`).
   - **Homepage URL:** `http://localhost:5173` (or your deployed frontend URL).
   - **Callback URL:** `http://localhost:5173/app/integrations/github/callback`
   - **Setup URL (optional / recommended):** `http://localhost:5173/app/integrations/github/callback`
     *(Alternatively, you can point Setup URL to the backend redirect endpoint `http://localhost:8000/api/integrations/github/callback`.)*
   - **Redirect on update:** Checked (recommended so repo selection updates return to REQSORA).
   - **Webhook:**
     - **Active:** Checked
     - **Webhook URL:** Public HTTPS endpoint forwarding to `POST /api/webhooks/github` (for local development, use a tunnel such as `ngrok` or `cloudflared` pointing to `http://127.0.0.1:8000/api/webhooks/github`).
     - **Webhook secret:** Generate a strong random secret:
       ```powershell
       python -c "import secrets; print(secrets.token_hex(32))"
       ```

---

## 2. Least-Privilege Repository Permissions

Grant **Read-only** permissions (REQSORA only reads metadata & development evidence):

- **Repository permissions:**
  - **Checks:** `Read-only` (CI check runs & statuses)
  - **Commit statuses:** `Read-only`
  - **Contents:** `Read-only` (branches & commit metadata via REST API — repositories are never cloned)
  - **Metadata:** `Read-only` (mandatory)
  - **Pull requests:** `Read-only` (PRs & PR reviews)
- **Organization permissions:**
  - Not required for Phase 2.1.

---

## 3. Subscribe to Webhook Events

Check the following events under **Subscribe to events**:
- `Push`
- `Pull request`
- `Pull request review`
- `Check run`
- `Status`
- `Create` and `Delete` (branch creation/deletion)
- `Installation` / `Installation repositories` (sent automatically for GitHub Apps)

---

## 4. Generate Private Key & Configure `backend/.env`

1. In your GitHub App settings page, click **Generate a private key** to download the `.pem` file.
2. Keep the `.pem` file **outside** the Git repository (e.g. `C:\Users\<you>\.secrets\reqsora.pem`) or format it as a single-line `\n`-escaped value in `backend/.env` (which is excluded by `.gitignore`).
3. Populate `backend/.env`:

```env
FRONTEND_APP_URL=http://localhost:5173
GITHUB_APP_ID=123456
GITHUB_APP_SLUG=reqsora-dev
GITHUB_APP_PRIVATE_KEY_PATH=C:/Users/admin/.secrets/reqsora.pem
# Or inline single-line PEM:
# GITHUB_APP_PRIVATE_KEY="-----BEGIN RSA PRIVATE KEY-----\n...\n-----END RSA PRIVATE KEY-----"
GITHUB_WEBHOOK_SECRET=your_generated_webhook_secret
# Optional if "Request user authorization (OAuth) during installation" is enabled:
GITHUB_CLIENT_ID=
GITHUB_CLIENT_SECRET=
```

4. Restart the FastAPI backend (`uvicorn app.main:app --reload`) after editing `backend/.env`.

---

## 5. Connecting & Mapping in REQSORA

1. Sign in to REQSORA as an organization **Owner** or **Admin**.
2. Open **Integrations** (`/app/integrations`) and click **Connect GitHub**.
3. Select the GitHub account/organization and repositories, then authorize installation.
4. Once redirected back to REQSORA, open **Integrations** (or any **Project -> Integrations** tab) to **Map & Sync** a repository to a REQSORA project.
5. View collected PRs, reviews, commits, branches, and CI checks under **Project -> Development Activity** or `/app/development-activity`.
