# REQSORA Database Schema Documentation

**Engine:** PostgreSQL 15+ (default `reqsora_db`; compatible with existing `deliveryguard_db`, verified on PostgreSQL 18.4)  
**ORM / Migrations:** SQLAlchemy 2.0 (`Mapped` declarative) + Alembic  
**Current Revision:** `0003_full_platform` (`20261218_0003_full_platform.py`)  
**Total Tables:** 46

---

## Migration History

| Revision | Description | Scope |
| --- | --- | --- |
| `0001_initial_schema` | Phase 1 Core Foundation (15 tables) | Users, Orgs, Members, Projects, Requirements, Core Intelligence, Audit |
| `0002_github_integration` | GitHub App Integration (+7 tables, column extensions) | Installations, Repos, Mappings, Branches, Reviews, CI Checks, Webhooks |
| `0003_full_platform` | Full Platform (+24 tables, governance & evidence extensions) | Jira, Slack, Google Drive, Documents/Vectors, AI Runs/Suggestions, Risk History, Change Requests, Automations, Notifications, Reports |

---

## Table Catalog (46 Tables)

### Core SaaS & Audit (6)
- `users` — Global user accounts (Argon2id password hash, profile name, email unique).
- `organizations` — Tenant workspaces (`slug` unique).
- `organization_members` — Membership join table with `role` (`OWNER`, `ADMIN`, `PROJECT_MANAGER`, `MEMBER`, `VIEWER`).
- `projects` — Organization-scoped initiatives (`status`, `priority`, `start_date`, `target_date`).
- `project_requirements` — Coded requirements (`requirement_code`, `acceptance_criteria`, `current_status`, `approval_status`, `approved_by`, `approved_at`, `source_type`, `source_document_id`).
- `audit_logs` — Immutable event log (`organization_id`, `project_id`, `actor_type`, `actor_id`, `action`, `entity_type`, `entity_id`, `metadata` JSONB).

### GitHub Integration (9)
- `github_installations`, `github_repositories`, `project_repository_mappings`, `github_branches`, `pull_requests`, `pull_request_reviews`, `ci_check_runs`, `github_webhook_deliveries`, `development_events`.

### Jira Cloud Integration (4 + shared `project_tasks`)
- `jira_connections` — Fernet-encrypted `access_token_enc`, `refresh_token_enc`, `cloud_id`, `site_url`, `token_expires_at`.
- `jira_project_mappings` — Links REQSORA `project_id` to `jira_project_key`.
- `jira_issues` — Normalized issues (`issue_key`, `issue_type`, `status`, `status_category`, `priority`, `epic_key`, `sprint_name`, `labels`, `components`, `comments`, `issue_links`).
- `project_tasks` — Normalized cross-tracker task table fed by Jira sync.

### Slack Integration (3)
- `slack_workspaces` — Fernet-encrypted `bot_token_enc`, `team_id`, `bot_user_id`, scopes.
- `slack_channel_mappings` — Links project to `channel_id`, tracks `last_cursor_ts` for incremental polling.
- `slack_messages` — Thread/reply messages, `user_name`, `attachments`, `reactions`, `permalink`.

### Google Drive & Document Intelligence (6)
- `google_drive_connections` — Fernet-encrypted Google OAuth tokens & connected email.
- `drive_folder_mappings` — Links project to Google Drive `drive_folder_id`.
- `documents` — Master document record (`document_type`, `classification_confidence`, `source_type`, `processing_status`, `processing_error`, `current_version_number`, `checksum_sha256`).
- `document_versions` — Version history (`version_number`, `storage_path`, `checksum_sha256`, `page_count`, `word_count`, `extracted_text`).
- `document_processing_jobs` — Execution & retry log (`status`, `attempt_count`, `error_message`, `started_at`, `completed_at`).
- `document_chunks` — Chunked segments (`chunk_index`, `page_number`, `section_title`, `content`, `token_count`, `embedding_provider`, `embedding_model`, `embedding_dimensions`, `embedding_vector` JSONB).

### Shared Integration Auditing (2)
- `integration_sync_logs` — Unified sync history across `GITHUB`, `JIRA`, `SLACK`, `GOOGLE_DRIVE`.
- `inbound_webhook_events` — Delivery idempotency & audit log for `JIRA`, `SLACK`, `GOOGLE_DRIVE`, `N8N`.

### AI, Scope, Traceability & Risk Intelligence (9)
- `ai_analysis_runs` — Provider, model, input summary, structured JSON output, token usage, errors.
- `requirement_ai_suggestions` — Extracted/analyzed requirement proposals (`intent`, `acceptance_criteria`, `ambiguities`, `dependencies`, `deliverables`, `constraints`, `review_status`).
- `scope_versions`, `scope_changes` (drift findings + `review_status`, `confidence_score`, `evidence_refs`, `affected_requirement_ids`).
- `requirement_evidence` — Traceability bridge connecting `requirement_id` to `development_event_id`, `pull_request_id`, `jira_issue_id`, `slack_message_id`, `document_chunk_id`, `change_request_id`, `evidence_status`, `review_status`, `confidence_score`, `ai_explanation`.
- `risk_detections` — 9-factor scored risk findings (`risk_score`, `contributing_factors`, `evidence_refs`, `recommended_mitigation`, `is_blocker`, `status`).
- `risk_history` — Time-series snapshots of `overall_risk_score`, `risk_level`, and `factor_breakdown`.
- `corrective_actions`, `approvals`, `change_requests`, `generated_reports`.

### Automation Outbox & Notifications (5)
- `automation_configs` — Webhook URLs, trigger event types, Fernet-encrypted `shared_secret_enc`, test status (`VERIFIED`/`FAILED`), timeout/retry limits.
- `automation_events` — Transactional outbox (`event_type`, safe `payload`, `status`, `retry_count`, `next_retry_at`).
- `outbound_webhook_deliveries` — Per-attempt HTTP audit (`idempotency_key`, `http_status_code`, `response_snippet`, `attempt_number`, `error_message`).
- `notifications` — Per-user notifications with `dedup_key`, `is_read`, `email_status`.
- `notification_preferences` — `in_app_enabled`, `email_enabled`, `muted_event_types`.

---

## Vector Storage Note (`pgvector` Evaluation)
PostgreSQL 18.4 on the target Windows host did not include the `pgvector` C extension binary (`SELECT * FROM pg_available_extensions WHERE name='vector'` returned 0 rows). Accordingly, `document_chunks.embedding_vector` stores float arrays in portable `JSONB` (with `VECTOR_SEARCH_BACKEND=auto` selecting `cosine_python_hybrid`: `0.65 * cosine_similarity + 0.35 * lexical_overlap`). If deploying onto Linux/managed PostgreSQL with `pgvector` installed, add a `vector(N)` migration and enable HNSW indexing cleanly without altering application APIs.

---

## Safe Zero-Data-Loss Migration: `deliveryguard_db` → `reqsora_db`

REQSORA preserves all existing data, users, organizations, projects, requirements, integration credentials, and Alembic migration history (`0001_initial_schema` → `0003_full_platform`). Your existing local `backend/.env` can remain pointed at `deliveryguard_db` or be promoted to `reqsora_db` without resetting PostgreSQL:

1. Stop the FastAPI/Uvicorn backend process so no active connections hold `deliveryguard_db`.
2. Back up first (`pg_dump`):
   ```powershell
   pg_dump -U postgres -Fc deliveryguard_db -f reqsora_backup.dump
   ```
3. Rename the PostgreSQL database in-place (preserving all 46 tables and rows):
   ```sql
   SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = 'deliveryguard_db' AND pid <> pg_backend_pid();
   ALTER DATABASE deliveryguard_db RENAME TO reqsora_db;
   ```
4. Update `DATABASE_URL` in `backend/.env` to `.../reqsora_db`, verify `alembic current` prints `0003_full_platform (head)`, and restart Uvicorn.
