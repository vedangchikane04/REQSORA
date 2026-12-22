# Architecture & Engineering Decisions (`decisions.md`)

---

## 1–14. Foundation & GitHub App Decisions (Preserved)
1. **Monorepo Separation:** Independent `backend/` (FastAPI) and `frontend/` (Vite React SPA) inside the REQSORA workspace.
2. **Backend Stack:** SQLAlchemy 2.0 + `psycopg` v3 + Alembic for PostgreSQL 15+ compatibility on Python 3.13 Windows.
3. **Cross-Dialect Column Portability:** `UUID` + `JSONBType` (`JSONB` in Postgres, `JSON` in SQLite) enables running `pytest` fast in-memory or against PostgreSQL via `TEST_DATABASE_URL`.
4. **Argon2id + Stateless JWT Auth:** `pwdlib[argon2]` hashing with HS256 JWT bearer tokens and audit-logged logout.
5. **Strict Backend Tenant Isolation & 5-Role RBAC:** Membership validated on every organization/project endpoint via `app/api/dependencies.py` and `app/core/permissions.py`.
6. **GitHub App Integration (Migration `0002`):** RS256 App JWT, short-lived installation tokens, REST metadata sync (no cloning), and HMAC-SHA256 verified webhooks.

---

## 15. Fernet Encryption for Integration Credentials (`app/core/encryption.py`)
- **Decision:** Encrypt OAuth access tokens, refresh tokens, bot tokens, and outbound n8n shared secrets at rest in PostgreSQL using `cryptography.fernet.Fernet` derived from `INTEGRATION_ENCRYPTION_KEY` (falling back to a SHA-256 derived key from `JWT_SECRET_KEY`).
- **Why:** Prevents raw third-party credentials from sitting in plaintext database dumps and guarantees secrets are never serialized in Pydantic API responses.

## 16. Document Storage & Vector Search Trade-off (`pgvector` Evaluation vs `cosine_python_hybrid`)
- **Decision:** Store embedding vectors in `document_chunks.embedding_vector` using `JSONBType` alongside `embedding_dimensions`, `embedding_provider`, and `embedding_model`, and rank chunks via `cosine_python_hybrid` (0.65 cosine similarity + 0.35 lexical overlap). Keep `VECTOR_SEARCH_BACKEND=auto|pgvector|cosine_python` configurable.
- **Evaluation:** Checked `pg_available_extensions` on the local PostgreSQL 18.4 Windows server (`WHERE name = 'vector'` returned empty — `pgvector` C extension binary is not installed by default on Windows PostgreSQL). Requiring `CREATE EXTENSION vector` in Alembic would break local setup without external C builds or Docker.
- **Trade-off:** Pure-Python cosine similarity scales smoothly up to ~10k chunks per project without C extensions or Docker, while hybrid lexical weighting ensures exact requirement codes (`REQ-101`) rank accurately even when using deterministic `local_hash` embeddings without an external API key. For >100k chunks per project, install `pgvector` in Linux/managed PostgreSQL and add a `vector(N)` HNSW column migration.

## 17. Additive Migration `0003_full_platform`
- **Decision:** Keep `0001_initial_schema` and `0002_github_integration` untouched; deliver all 24 additional tables and new columns (`project_requirements` approval/source fields, `scope_changes` review/confidence fields, `requirement_evidence` multi-connector foreign keys, `risk_detections` scoring/history fields, `approvals` links) in `20261218_0003_full_platform.py`.
- **Why:** Preserves zero-downtime upgrade paths and full reversibility (`alembic downgrade 0002_github_integration`).

## 18. AI Provider Modularity & Human Governance Guardrails (`app/services/ai_provider_service.py`)
- **Decision:** Abstract LLM calls behind `AIProviderClient` supporting `gemini`, `openai`, `openai_compatible`, and a built-in `deterministic` rule/heuristic engine, with JSON schema extraction, timeouts, retries, and `AIAnalysisRun` logging.
- **Guardrail:** AI outputs are written strictly as `RequirementAISuggestion` (`PENDING_REVIEW`), candidate `RequirementEvidence`, candidate `ScopeChange` findings, or advisory `ai_impact_analysis` JSON. AI can never mutate an `APPROVED` requirement, auto-approve a `ChangeRequest`, or treat Slack messages as scope sign-off.

## 19. Outbox Pattern for Manual n8n Cloud Workflows (`app/services/automation_service.py`)
- **Decision:** Persist domain triggers in `automation_events` (outbox), dispatch to matching `automation_configs` with HMAC-SHA256 signatures and `X-Reqsora-Idempotency-Key`, log every attempt in `outbound_webhook_deliveries`, support exponential backoff retries & `DEAD_LETTER` state, and require explicit `POST /test` verification before marking an external webhook `VERIFIED`.
- **Why:** Actual workflows will be constructed externally in n8n Cloud; decoupling REQSORA domain transactions from external webhook availability ensures auditability, zero lost governance events, and clean retry controls.
