# REQSORA — AI Requirement & Delivery Intelligence Platform

> **Requirements aligned with reality.**

REQSORA connects project requirements, formal SOW/BRD/SRS specifications, and engineering activity across GitHub, Jira Cloud, Slack, and Google Drive to detect scope drift, evidence gaps, and delivery risks early.

> **Automation Boundary:** REQSORA implements the complete outbound event/outbox engine, signed webhook dispatcher, retry/dead-letter queue, inbound callback verification, and n8n configuration UI inside code. Actual n8n workflows are intentionally excluded from this repository so they can be authored manually in n8n Cloud and connected via `docs/N8N_SETUP.md`.

---

## Core Capabilities

- **Multi-Tenant Core SaaS:** Registration, Argon2id + JWT authentication, profile & password management, organization onboarding/switching, 5-role RBAC (`OWNER`, `ADMIN`, `PROJECT_MANAGER`, `MEMBER`, `VIEWER`), projects, requirements approval workflows, and immutable PostgreSQL audit logs.
- **External Integrations (OAuth / App + Signed Webhooks):**
  - **GitHub App:** RS256 App JWT, installation callback verification, repo mapping, PR/review/commit/branch/CI sync (without cloning), `X-Hub-Signature-256` webhooks.
  - **Jira Cloud:** OAuth 2.0 (3LO) with Fernet-encrypted token storage/refresh, site/project discovery, JQL incremental sync, signed webhooks.
  - **Slack:** OAuth v2 workspace connection, channel/thread sync, `X-Slack-Signature` webhook verification (strictly treated as discussion signals, never formal scope approval).
  - **Google Drive:** OAuth 2.0 folder mapping, automatic export/download into Document Pipeline, `X-Goog-Channel-Token` push notifications.
- **Document Intelligence Pipeline:** Validated uploads (`.pdf`, `.docx`, `.xlsx`, `.csv`, `.txt`, `.md`), text extraction with page/section attribution, document classification, versioning, retryable job history, chunking, configurable embeddings (`gemini`, `openai`, `local_hash`), and vector/hybrid semantic search.
- **AI Intelligence Engine:** Modular provider abstraction (`gemini`, `openai`, `openai_compatible`, `deterministic` fallback), requirement analysis with non-destructive suggestion review, evidence correlation & traceability matrix, scope drift detection with dismissal/confirmation review, and 9-factor weighted risk scoring with trend history.
- **Change Requests, Approvals, Reports & Notifications:** Impact assessment (manual + advisory AI), human-only approval routing, ReportLab PDF executive report export, in-app notifications with duplicate prevention and preference muting, plus email provider abstraction (`disabled`, `console`, `smtp`).
- **n8n Automation Infrastructure:** Organization/project webhook mappings, HMAC-signed outbox event dispatch across 12+ event types, idempotency keys, exponential backoff retries, dead-letter tracking, manual retries, and authenticated inbound callbacks.

---

## Tech Stack

- **Frontend:** React 19, TypeScript, Vite 6, Tailwind CSS, shadcn/ui-pattern components, Lucide React, React Router, TanStack Query, React Hook Form, Zod, Axios
- **Backend:** Python 3.13, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, PostgreSQL (`psycopg` v3), `PyJWT[crypto]`, `cryptography` (Fernet), `pwdlib[argon2]`, `pypdf`, `python-docx`, `openpyxl`, `reportlab`

---

## Local Setup (Windows PowerShell — No Docker Required)

1. **PostgreSQL database:** Create `reqsora_db` (PostgreSQL 15+). (If upgrading an existing local `deliveryguard_db` database without data loss, see `docs/DATABASE.md`.)
2. **Environment variables:** Copy `.env.example` to `backend/.env` and set `DATABASE_URL`, `JWT_SECRET_KEY`, `INTEGRATION_ENCRYPTION_KEY`, and any integration/AI credentials you wish to enable.
3. **Backend install & migrations:**
   ```powershell
   cd backend
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   alembic upgrade head
   uvicorn app.main:app --reload --port 8000
   ```
4. **Frontend install & dev server:**
   ```powershell
   cd frontend
   npm install
   npm run dev
   ```

---

## Verification Commands

```powershell
# Backend (uses isolated in-memory SQLite by default; does not wipe your live Postgres DB)
cd backend
.\.venv\Scripts\pytest.exe -v

# Frontend
cd frontend
npm test
npm run build
```

---

## Documentation Index

- [`REQSORA_COMPLETION_CHECKLIST.md`](./REQSORA_COMPLETION_CHECKLIST.md) — Line-by-line audit of code completion vs external config
- [`DEVELOPMENT_STATUS.md`](./DEVELOPMENT_STATUS.md) — Current implementation & verification log
- [`decisions.md`](./decisions.md) — Architecture, pgvector trade-offs, encryption & outbox decisions
- [`docs/ARCHITECTURE.md`](./docs/ARCHITECTURE.md) — System & module architecture
- [`docs/DATABASE.md`](./docs/DATABASE.md) — Complete 46-table relational schema & Alembic migrations
- [`docs/API.md`](./docs/API.md) — Full 128-endpoint REST API & webhook reference
- [`docs/SECURITY.md`](./docs/SECURITY.md) — Multi-tenancy, RBAC, token encryption, webhook verification
- [`docs/GITHUB_APP_SETUP.md`](./docs/GITHUB_APP_SETUP.md) | [`docs/JIRA_SETUP.md`](./docs/JIRA_SETUP.md) | [`docs/SLACK_SETUP.md`](./docs/SLACK_SETUP.md) | [`docs/GOOGLE_DRIVE_SETUP.md`](./docs/GOOGLE_DRIVE_SETUP.md)
- [`docs/AI_PROVIDER_SETUP.md`](./docs/AI_PROVIDER_SETUP.md) | [`docs/N8N_SETUP.md`](./docs/N8N_SETUP.md) | [`docs/DEPLOYMENT_GUIDE.md`](./docs/DEPLOYMENT_GUIDE.md)
