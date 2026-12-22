# REQSORA Deployment Guide

REQSORA runs cleanly without Docker on standard managed cloud/VM infrastructure.

---

## 1. Recommended Production Topology

| Component | Recommended Hosting | Notes |
| --- | --- | --- |
| **Frontend SPA** (`frontend/dist`) | Cloudflare Pages, Vercel, Nginx, or S3+CloudFront | Built via `npm run build`; set `VITE_API_BASE_URL=https://api.yourdomain.com/api` |
| **Backend API** (`backend/app/main.py`) | Railway, Render, Fly.io, AWS ECS/App Runner, or Ubuntu/Windows VM + Uvicorn/Gunicorn | HTTPS termination required for OAuth callbacks & signed webhooks |
| **PostgreSQL** (`reqsora_db`) | AWS RDS, Supabase/Neon PostgreSQL, Render Postgres, or managed Postgres 15+ | Run `alembic upgrade head` in release step |
| **Document Storage** | Persistent volume mounted at `backend/storage/` (or S3 adapter extension) | Excluded from Git |

---

## 2. Production Environment Hardening Checklist
1. Generate unique 48+ byte random values for `JWT_SECRET_KEY` and `INTEGRATION_ENCRYPTION_KEY`.
2. Set `APP_ENV=production`, `DEBUG=false`.
3. Restrict `CORS_ORIGINS` strictly to your HTTPS frontend domain.
4. Set `FRONTEND_APP_URL` and `BACKEND_PUBLIC_URL` to HTTPS URLs.
5. Configure vendor webhook secrets (`GITHUB_WEBHOOK_SECRET`, `JIRA_WEBHOOK_SECRET`, `SLACK_SIGNING_SECRET`, `GOOGLE_DRIVE_WEBHOOK_TOKEN`, `N8N_CALLBACK_SECRET`).
6. Configure `EMAIL_PROVIDER=smtp` with TLS for outbound executive alerts.

---

## 3. Release Commands
```bash
# Backend
cd backend
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4

# Frontend
cd frontend
npm ci
npm run build
```
