# Architecture & Engineering Decisions (`decisions.md`)

This document records the key architectural, technology, security, and implementation decisions made for **DeliveryGuard (Phase 1 — Foundation)** and the rationale behind each choice.

---

## 1. Monorepo Layout (`DeliveryGuard/`)
- **Decision:** Keep `frontend/` and `backend/` as cleanly separated subprojects inside `DeliveryGuard/` alongside `docs/`, `.env.example`, `README.md`, `DEVELOPMENT_STATUS.md`, and `decisions.md`.
- **Why:** Enforces clear separation of concerns between the React/TypeScript SPA and the FastAPI/Python API, allows independent dependency management (`package.json` vs `requirements.txt`), and preserves a straightforward path for CI/CD and future worker services (e.g., webhook/AI ingestion workers in Phase 2+).

## 2. Backend Stack & PostgreSQL Driver (`psycopg` v3 + SQLAlchemy 2.0)
- **Decision:** Use SQLAlchemy 2.0 (`Mapped` / `mapped_column` declarative style) with `psycopg` (v3, `postgresql+psycopg://`) and Alembic.
- **Why:** SQLAlchemy 2.0 provides strict typing and clean relationship definitions. `psycopg` v3 is the modern, actively maintained PostgreSQL driver for Python 3.13+ on Windows without requiring legacy C build toolchains (`psycopg2` often fails to compile on Python 3.13 on Windows).

## 3. Cross-Dialect Portable Column Types (`Uuid`, `JSONB` with `JSON` variant)
- **Decision:** Use SQLAlchemy's native `Uuid(as_uuid=True)` and `JSONB().with_variant(JSON(), "sqlite")` for UUID primary/foreign keys and structured metadata columns.
- **Why:** On PostgreSQL, Alembic and SQLAlchemy emit native `UUID` and `JSONB` types with full indexing support. At the same time, keeping a `JSON` variant allows the automated `pytest` suite to run deterministically even on machines where PostgreSQL credentials have not yet been provisioned, while supporting `TEST_DATABASE_URL` to run the exact same tests against live PostgreSQL.

## 4. Password Hashing (`pwdlib` with Argon2id)
- **Decision:** Use `pwdlib[argon2]` (`argon2-cffi` backend) for password hashing instead of legacy `passlib`.
- **Why:** `passlib` is unmaintained and raises deprecation/compatibility issues on Python 3.13+ (`crypt` removal in stdlib) and modern `bcrypt`. `pwdlib` with Argon2id is actively maintained, OWASP-recommended, and specifically built for modern Python/FastAPI applications.

## 5. JWT Bearer Token Auth & Logout Audit Tracking
- **Decision:** Use stateless HS256 JWT access tokens (`Authorization: Bearer <token>`) with configurable expiry (`ACCESS_TOKEN_EXPIRE_MINUTES`) plus an explicit `POST /api/auth/logout` endpoint that records a logout audit event (when an organization context or user token is supplied) and clears client session state.
- **Why:** Meets REST API statelessness and clean SPA integration while preserving an audit trail of authentication events. Designed so an `auth_tokens` revocation list or refresh-token rotation table can be added in Phase 2 without breaking API contracts.

## 6. Multi-Tenant Isolation & Organization Context (`X-Organization-ID` + Path Validation)
- **Decision:** Enforce tenant isolation on the backend in dedicated authorization dependencies (`get_current_membership` / `require_org_role`). Organization-scoped endpoints verify membership via `organization_id` (either path parameter or `X-Organization-ID` header / query param) against `organization_members` in PostgreSQL before querying or mutating any child resource.
- **Why:** Frontend filtering is never a security boundary. Checking membership and role at the FastAPI dependency/service layer ensures cross-tenant data leakage is blocked with `403 Forbidden` / `404 Not Found`.

## 7. RBAC Role Matrix
- **Decision:** Implement the 5 requested roles (`OWNER`, `ADMIN`, `PROJECT_MANAGER`, `MEMBER`, `VIEWER`) with explicit permission checks:
  - `OWNER`, `ADMIN`: manage organization settings, create/update/delete projects, manage requirements, view members & audit logs.
  - `PROJECT_MANAGER`: create/update projects, full requirements CRUD, view organization & audit logs.
  - `MEMBER`: create/update requirements, view projects & audit logs.
  - `VIEWER`: read-only access across organization projects, requirements, dashboard, and activity feeds.
- **Why:** Aligns directly with B2B SaaS delivery teams (executives/owners, admins, PMs, engineers, stakeholders) while keeping permission rules centralized in `app/core/permissions.py`.

## 8. 15-Table Normalized Schema Created Upfront
- **Decision:** Create all 15 normalized SQLAlchemy models and initial Alembic migration now (`users`, `organizations`, `organization_members`, `projects`, `project_requirements`, `scope_versions`, `scope_changes`, `project_tasks`, `development_events`, `pull_requests`, `requirement_evidence`, `risk_detections`, `corrective_actions`, `approvals`, `audit_logs`).
- **Why:** Establishes the complete relational backbone (UUID PKs, FKs, indexes, cascading rules, tenant isolation) so Phase 2+ modules (GitHub/Jira/Slack ingestion, AI verification, n8n approvals) plug directly into existing tables without disruptive schema rewrites.

## 9. Honest Empty States & Zero Fabricated Intelligence Metrics
- **Decision:** Dashboard and Project Detail views calculate metrics strictly from PostgreSQL (`projects`, `project_requirements`, `risk_detections`, `approvals`, `audit_logs`). Modules whose engines belong to Phase 2+ (Scope Changes, Development Activity, Risks, Corrective Actions, Integrations, Reports) render explicit empty/readiness states noting that external integrations and AI analysis are not yet active.
- **Why:** Avoids misleading users with fake charts or fabricated risk counts, establishing trust for an enterprise governance product.

## 10. Frontend Architecture (Vite + React + TypeScript + Tailwind + shadcn/ui patterns)
- **Decision:** Use React 18/19 + TypeScript + Vite, Tailwind CSS with CSS design tokens (`hsl(...)`), Radix/shadcn-style accessible UI primitives in `src/components/ui/`, TanStack Query for server state & cache invalidation, React Hook Form + Zod for schema-validated forms, Axios with a request interceptor for JWT + active `X-Organization-ID`, and Recharts for real database-backed charts.
- **Why:** Matches the mandated stack, gives crisp B2B SaaS visual hierarchy (dark navy/charcoal sidebar `#0F172A` with clean light slate workspace `#F8FAFC` and optional dark mode toggle), and ensures zero mock arrays are used in application views.

## 11. Organization Member Addition Guardrail
- **Decision:** `POST /api/organizations/{organization_id}/members` is gated behind `OWNER`/`ADMIN` permissions and associates an existing registered user by email (returning clear `404` if no user account exists yet, and `409` if already a member), rather than fabricating unverified invite emails without an SMTP server.
- **Why:** Implements real, database-verified membership association without requiring an external email/SMTP service in Phase 1, while remaining ready for email-token invitations in Phase 2.

## 12. Windows Path-Safe Frontend npm Scripts
- **Decision:** Invoke `node ./node_modules/typescript/bin/tsc` and `node ./node_modules/vite/bin/vite.js` directly in `frontend/package.json` scripts (`dev`, `build`, `preview`).
- **Why:** An earlier workspace directory name contained an ampersand (`&`), which caused Windows `cmd.exe` `.bin/*.cmd` shims to misparse paths. Invoking the Node entrypoints directly keeps `npm run dev` and `npm run build` reliable regardless of special characters or spaces in the Windows folder path.
