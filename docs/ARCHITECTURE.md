# DeliveryGuard Architecture Overview

## Multi-Tenant Data Model
Every domain entity inside DeliveryGuard is scoped to an `organization_id` (directly or through `projects.organization_id`):
- `users` ↔ `organization_members` ↔ `organizations`
- `projects` → `project_requirements`, `scope_versions`, `scope_changes`, `project_tasks`, `development_events`, `pull_requests`, `risk_detections`, `corrective_actions`
- `requirement_evidence` joins `project_requirements` with `development_events` / `pull_requests`
- `approvals` tracks human sign-off for `corrective_actions`
- `audit_logs` records all system and user actions at organization and optional project granularity

## Extension Points for Phase 2+
- `backend/app/services/` is structured by domain so future ingestion workers (`github_service.py`, `jira_service.py`, `slack_service.py`, `intelligence_service.py`, `automation_service.py`) can be added without modifying authentication, tenant isolation, or core CRUD APIs.
- `project_requirements` already includes `confidence_score`, `category`, `acceptance_criteria`, and status states (`EVIDENCE_FOUND`, `NEEDS_VERIFICATION`, `VERIFIED`, `UNCERTAIN`) ready for AI evidence correlation.
