# DeliveryGuard — Enterprise Project Delivery, Scope & Requirement Intelligence SaaS

**Phase 1: Core SaaS Foundation**

DeliveryGuard helps software development organizations continuously compare promised project requirements against real engineering activity to detect scope creep, missing implementation evidence, and delivery risks early.

> **Phase 1 Scope Note:** This release establishes the complete multi-tenant SaaS foundation—authentication, organization RBAC, project management, requirements management, audit logging, PostgreSQL persistence, public marketing website, and enterprise application workspace. External integrations (GitHub, Jira, Slack), AI extraction/matching, and n8n automation workflows are architecturally prepared at the database and modular service layers and scheduled for Phase 2+.

---

## Tech Stack

- **Frontend:** React, TypeScript, Vite, Tailwind CSS, shadcn/ui-pattern components, Lucide React, React Router, TanStack Query, React Hook Form, Zod, Recharts, Axios
- **Backend:** Python 3.13+, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, PostgreSQL (`psycopg` v3), JWT (`PyJWT`), Argon2id (`pwdlib[argon2]`)

---

## Project Structure

```text
DeliveryGuard/
├── backend/
│   ├── alembic/                 # Database migrations
│   ├── app/
│   │   ├── api/routes/          # REST API endpoints
│   │   ├── core/                # Config, security, logging, RBAC permissions
│   │   ├── middleware/          # Request logging & error handlers
│   │   ├── models/              # SQLAlchemy 2.0 ORM models (15 tables)
│   │   ├── repositories/        # Data access layer
│   │   ├── schemas/             # Pydantic request/response schemas
│   │   ├── services/            # Business logic & audit services
│   │   └── main.py              # FastAPI application entrypoint
│   ├── tests/                   # Pytest backend integration & isolation tests
│   ├── alembic.ini
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/          # Reusable UI primitives, layout, common components
│   │   ├── context/             # Auth & Theme contexts
│   │   ├── features/            # Domain feature modules
│   │   ├── hooks/               # Custom React hooks
│   │   ├── layouts/             # Public & Authenticated App shells
│   │   ├── lib/                 # Axios client, utilities
│   │   ├── pages/               # Public marketing & SaaS application pages
│   │   ├── routes/              # Router & route guards
│   │   ├── services/            # Typed API service modules
│   │   └── types/               # TypeScript interfaces & enums
│   ├── package.json
│   ├── tsconfig.json
│   └── vite.config.ts
├── docs/                        # Architecture & API notes
├── .env.example
├── decisions.md                 # Engineering & architecture decisions log
└── DEVELOPMENT_STATUS.md        # Live completion & verification checklist
```

---

## Local Setup Instructions (Windows PowerShell)

### 1. Prerequisites
- **Node.js** 20+ and **npm** 10+
- **Python** 3.11+ (tested on Python 3.13)
- **PostgreSQL** 15+ (local Windows installation or hosted PostgreSQL instance — Docker is NOT required)

### 2. Configure PostgreSQL
Create a PostgreSQL database (for example, `deliveryguard`) using pgAdmin or `psql`:
```sql
CREATE DATABASE deliveryguard;
```
(Optional for running tests against PostgreSQL:)
```sql
CREATE DATABASE deliveryguard_test;
```

### 3. Configure Environment Variables
Copy `.env.example` into `backend/.env` and `frontend/.env`, then set your real PostgreSQL credentials and JWT secret:
```powershell
Copy-Item .env.example backend\.env
```
Edit `backend\.env` and update `DATABASE_URL` and `JWT_SECRET_KEY`:
```env
DATABASE_URL=postgresql+psycopg://postgres:YOUR_PASSWORD@localhost:5432/deliveryguard
JWT_SECRET_KEY=replace-with-a-secure-random-string
```
Create `frontend\.env` (optional if using defaults):
```env
VITE_API_BASE_URL=http://localhost:8000/api
```

### 4. Backend Setup & Database Migrations
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
alembic upgrade head
```

### 5. Start the FastAPI Backend
```powershell
cd backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
API docs will be available at `http://localhost:8000/docs` (when `DEBUG=true`).

### 6. Frontend Setup & Start (React / Vite)
Open a second PowerShell terminal:
```powershell
cd frontend
npm install
npm run dev
```
The application will run at `http://localhost:5173`.

### 7. Optional Development Seed Data
To populate a demo organization, projects, and requirements for local exploration (never loaded automatically in production):
```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m app.utils.seed_dev
```

### 8. Running Backend Tests
```powershell
cd backend
.\.venv\Scripts\Activate.ps1
pytest -v
```
To run the test suite specifically against PostgreSQL instead of the isolated in-memory test engine:
```powershell
$env:TEST_DATABASE_URL="postgresql+psycopg://postgres:YOUR_PASSWORD@localhost:5432/deliveryguard_test"
pytest -v
```
