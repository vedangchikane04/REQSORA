import hashlib
import hmac
import json
from typing import Any
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models.github import GitHubInstallation, GitHubRepository, GitHubWebhookDelivery
from app.models.mixins import utcnow
from app.repositories.github_repository import GitHubDataRepository
from app.schemas.github import WebhookProcessResponse
from app.services.audit_service import AuditService
from app.services.github_normalizer import (
    normalize_commit_status_state,
    parse_github_dt,
    upsert_normalized_check_run,
    upsert_normalized_pr,
    upsert_normalized_pr_review,
)


class GitHubWebhookService:
    """Verifies GitHub webhook signatures, enforces idempotency, and normalizes events."""

    def __init__(self, db: Session, settings: Settings | None = None) -> None:
        self.db = db
        self.settings = settings or get_settings()
        self.repo_store = GitHubDataRepository(db)
        self.audit = AuditService(db)

    def verify_signature(self, raw_body: bytes, signature_header: str | None) -> bool:
        secret = (self.settings.GITHUB_WEBHOOK_SECRET or "").strip()
        if not secret:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="GITHUB_WEBHOOK_SECRET is not configured on the server.",
            )
        if not signature_header or not signature_header.startswith("sha256="):
            return False
        expected_sig = "sha256=" + hmac.new(
            secret.encode("utf-8"), raw_body, hashlib.sha256
        ).hexdigest()
        return hmac.compare_digest(expected_sig, signature_header.strip())

    def process_webhook(
        self,
        *,
        raw_body: bytes,
        event_name: str,
        delivery_id: str,
        signature_header: str | None,
    ) -> WebhookProcessResponse:
        if not self.verify_signature(raw_body, signature_header):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid GitHub webhook signature.",
            )

        if not delivery_id or not delivery_id.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Missing X-GitHub-Delivery header.",
            )

        # Duplicate delivery prevention
        if self.repo_store.get_webhook_delivery(delivery_id) is not None:
            return WebhookProcessResponse(
                status="duplicate",
                delivery_id=delivery_id,
                event_name=event_name,
                processed=False,
                message="Webhook delivery already processed; skipped duplicate.",
            )

        try:
            payload: dict[str, Any] = json.loads(raw_body.decode("utf-8"))
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid JSON webhook payload.",
            ) from exc

        action = payload.get("action")
        gh_installation_id = (payload.get("installation") or {}).get("id")
        installation: GitHubInstallation | None = None
        if gh_installation_id is not None:
            installation = self.repo_store.get_installation_by_github_id(int(gh_installation_id))

        repo_payload = payload.get("repository") or {}
        gh_repo_id = repo_payload.get("id")
        repo_row: GitHubRepository | None = None
        if installation is not None and gh_repo_id is not None:
            repo_row = self.repo_store.get_repository_by_github_id(
                installation.organization_id, int(gh_repo_id)
            )

        delivery = GitHubWebhookDelivery(
            delivery_id=delivery_id,
            event_name=event_name,
            action=str(action) if action is not None else None,
            installation_id=int(gh_installation_id) if gh_installation_id is not None else None,
            organization_id=installation.organization_id if installation else None,
            github_repository_id=repo_row.id if repo_row else None,
            signature_verified=True,
            status="RECEIVED",
            payload_hash=hashlib.sha256(raw_body).hexdigest(),
            received_at=utcnow(),
        )
        self.db.add(delivery)
        try:
            self.db.flush()
        except IntegrityError:
            self.db.rollback()
            return WebhookProcessResponse(
                status="duplicate",
                delivery_id=delivery_id,
                event_name=event_name,
                processed=False,
                message="Webhook delivery already processed; skipped duplicate.",
            )

        try:
            processed_msg = self._dispatch_event(
                event_name=event_name,
                action=str(action) if action is not None else None,
                payload=payload,
                installation=installation,
                repo_row=repo_row,
            )
            delivery.status = "PROCESSED"
            delivery.processed_at = utcnow()
            self.db.commit()
            return WebhookProcessResponse(
                status="processed",
                delivery_id=delivery_id,
                event_name=event_name,
                processed=True,
                message=processed_msg,
            )
        except Exception as exc:
            self.db.rollback()
            # Re-record failed delivery state safely
            failed_delivery = GitHubWebhookDelivery(
                delivery_id=delivery_id,
                event_name=event_name,
                action=str(action) if action is not None else None,
                installation_id=int(gh_installation_id) if gh_installation_id is not None else None,
                organization_id=installation.organization_id if installation else None,
                github_repository_id=repo_row.id if repo_row else None,
                signature_verified=True,
                status="FAILED",
                payload_hash=hashlib.sha256(raw_body).hexdigest(),
                error_message=str(exc)[:1000],
                received_at=utcnow(),
                processed_at=utcnow(),
            )
            self.db.add(failed_delivery)
            self.db.commit()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to process webhook payload.",
            ) from exc

    def _dispatch_event(
        self,
        *,
        event_name: str,
        action: str | None,
        payload: dict[str, Any],
        installation: GitHubInstallation | None,
        repo_row: GitHubRepository | None,
    ) -> str:
        if event_name == "ping":
            return "GitHub webhook ping verified."

        if event_name == "installation":
            return self._handle_installation_event(action, payload, installation)

        if installation is None:
            return "Installation not linked to any REQSORA organization; ignored."

        if event_name == "installation_repositories":
            return self._handle_installation_repositories_event(action, payload, installation)

        if repo_row is None:
            # Auto-register repository metadata if installation is active and repo payload exists
            repo_payload = payload.get("repository")
            if repo_payload and "id" in repo_payload:
                owner = repo_payload.get("owner") or {}
                repo_row = self.repo_store.upsert_repository(
                    organization_id=installation.organization_id,
                    github_installation_id=installation.id,
                    github_repo_id=int(repo_payload["id"]),
                    owner_login=str(
                        owner.get("login") or repo_payload.get("full_name", "").split("/")[0]
                    ),
                    name=str(repo_payload["name"]),
                    full_name=str(repo_payload["full_name"]),
                    default_branch=repo_payload.get("default_branch"),
                    is_private=bool(repo_payload.get("private", True)),
                    archived=bool(repo_payload.get("archived", False)),
                    html_url=repo_payload.get("html_url"),
                    description=repo_payload.get("description"),
                    language=repo_payload.get("language"),
                    pushed_at=parse_github_dt(repo_payload.get("pushed_at")),
                    is_active=True,
                )
            else:
                return "No matching repository in payload; ignored."

        mappings = self.repo_store.list_mappings_for_github_repo(
            installation.organization_id, repo_row.id
        )
        if not mappings:
            return f"Repository {repo_row.full_name} is not mapped to any project; event ignored."

        if event_name == "push":
            return self._handle_push_event(payload, installation.organization_id, repo_row, mappings)
        if event_name == "pull_request":
            return self._handle_pull_request_event(
                action, payload, installation.organization_id, repo_row, mappings
            )
        if event_name == "pull_request_review":
            return self._handle_pull_request_review_event(
                payload, installation.organization_id, repo_row, mappings
            )
        if event_name == "check_run":
            return self._handle_check_run_event(
                payload, installation.organization_id, repo_row, mappings
            )
        if event_name == "status":
            return self._handle_commit_status_event(
                payload, installation.organization_id, repo_row, mappings
            )
        if event_name in {"create", "delete"}:
            return self._handle_branch_ref_event(
                event_name, payload, installation.organization_id, repo_row, mappings
            )

        return f"Event '{event_name}' acknowledged."

    def _handle_installation_event(
        self,
        action: str | None,
        payload: dict[str, Any],
        installation: GitHubInstallation | None,
    ) -> str:
        if installation is None:
            return "Installation event ignored (not connected to a REQSORA organization)."

        inst_data = payload.get("installation") or {}
        if action == "deleted":
            installation.status = "DISCONNECTED"
        elif action == "suspend":
            installation.status = "SUSPENDED"
        elif action in {"unsuspend", "created", "new_permissions_accepted"}:
            installation.status = "ACTIVE"
            if inst_data.get("permissions"):
                installation.permissions = inst_data["permissions"]
            if inst_data.get("repository_selection"):
                installation.repository_selection = inst_data["repository_selection"]

        self.audit.record_event(
            action=f"github.installation_{action or 'updated'}",
            entity_type="github_installation",
            entity_id=installation.id,
            organization_id=installation.organization_id,
            actor_type="WEBHOOK",
            metadata={"installation_id": installation.installation_id, "status": installation.status},
        )
        return f"Updated installation status to {installation.status}."

    def _handle_installation_repositories_event(
        self,
        action: str | None,
        payload: dict[str, Any],
        installation: GitHubInstallation,
    ) -> str:
        added = payload.get("repositories_added") or []
        removed = payload.get("repositories_removed") or []
        for r in added:
            full_name = str(r.get("full_name") or "")
            owner_login = full_name.split("/")[0] if "/" in full_name else installation.account_login
            self.repo_store.upsert_repository(
                organization_id=installation.organization_id,
                github_installation_id=installation.id,
                github_repo_id=int(r["id"]),
                owner_login=owner_login,
                name=str(r["name"]),
                full_name=full_name,
                default_branch=None,
                is_private=bool(r.get("private", True)),
                archived=False,
                html_url=f"https://github.com/{full_name}" if full_name else None,
                description=None,
                language=None,
                pushed_at=None,
                is_active=True,
            )
        for r in removed:
            existing = self.repo_store.get_repository_by_github_id(
                installation.organization_id, int(r["id"])
            )
            if existing is not None:
                existing.is_active = False

        if payload.get("repository_selection"):
            installation.repository_selection = str(payload["repository_selection"])

        self.audit.record_event(
            action="github.installation_repositories_updated",
            entity_type="github_installation",
            entity_id=installation.id,
            organization_id=installation.organization_id,
            actor_type="WEBHOOK",
            metadata={"action": action, "added": len(added), "removed": len(removed)},
        )
        return f"Processed installation_repositories ({len(added)} added, {len(removed)} removed)."

    def _handle_push_event(
        self,
        payload: dict[str, Any],
        organization_id: UUID,
        repo_row: GitHubRepository,
        mappings: list[Any],
    ) -> str:
        ref = str(payload.get("ref") or "")
        branch_name = ref.removeprefix("refs/heads/") if ref.startswith("refs/heads/") else ref
        commits = payload.get("commits") or []
        after_sha = payload.get("after")
        now = utcnow()
        pusher = (payload.get("pusher") or {}).get("name")
        deleted = bool(payload.get("deleted", False))

        for mapping in mappings:
            if deleted and branch_name:
                self.repo_store.delete_branch(mapping.project_id, repo_row.id, branch_name)
            elif branch_name:
                self.repo_store.upsert_branch(
                    organization_id=organization_id,
                    project_id=mapping.project_id,
                    github_repository_id=repo_row.id,
                    name=branch_name,
                    head_sha=after_sha if after_sha and set(after_sha) != {"0"} else None,
                    is_default=(branch_name == repo_row.default_branch),
                    is_protected=False,
                    last_commit_at=now,
                )

            for commit in commits:
                sha = str(commit["id"])
                author_info = commit.get("author") or {}
                author_id = author_info.get("username") or author_info.get("email") or pusher
                message = str(commit.get("message") or sha).splitlines()[0].strip()
                occurred_at = parse_github_dt(commit.get("timestamp")) or now
                self.repo_store.upsert_development_event(
                    organization_id=organization_id,
                    project_id=mapping.project_id,
                    github_repository_id=repo_row.id,
                    source_provider="GITHUB",
                    event_type="COMMIT",
                    external_id=sha,
                    author_identifier=author_id,
                    branch_name=branch_name or None,
                    html_url=commit.get("url"),
                    title=f"{sha[:7]}: {message}"[:300],
                    payload={
                        "repository": repo_row.full_name,
                        "sha": sha,
                        "message": commit.get("message"),
                        "added": commit.get("added"),
                        "modified": commit.get("modified"),
                        "removed": commit.get("removed"),
                    },
                    occurred_at=occurred_at,
                )

            mapping.last_synced_at = now
            mapping.last_sync_status = "SUCCESS"
            mapping.last_sync_error = None

        repo_row.pushed_at = now
        repo_row.last_synced_at = now
        repo_row.last_sync_status = "SUCCESS"
        return f"Ingested push with {len(commits)} commits across {len(mappings)} project(s)."

    def _handle_pull_request_event(
        self,
        action: str | None,
        payload: dict[str, Any],
        organization_id: UUID,
        repo_row: GitHubRepository,
        mappings: list[Any],
    ) -> str:
        pr_data = payload.get("pull_request") or {}
        if not pr_data or "number" not in pr_data:
            return "Pull request payload missing PR data."

        now = utcnow()
        for mapping in mappings:
            pr_row = upsert_normalized_pr(
                self.repo_store,
                organization_id=organization_id,
                project_id=mapping.project_id,
                github_repository_id=repo_row.id,
                repository_full_name=repo_row.full_name,
                pr_data=pr_data,
                synced_at=now,
            )
            self.repo_store.upsert_development_event(
                organization_id=organization_id,
                project_id=mapping.project_id,
                github_repository_id=repo_row.id,
                source_provider="GITHUB",
                event_type="PULL_REQUEST",
                external_id=str(pr_data.get("id") or f"{repo_row.full_name}#{pr_row.external_pr_number}"),
                author_identifier=pr_row.author_handle,
                branch_name=pr_row.head_branch,
                html_url=pr_row.url,
                title=f"PR #{pr_row.external_pr_number} ({action or pr_row.status}): {pr_row.title}",
                payload={
                    "repository": repo_row.full_name,
                    "number": pr_row.external_pr_number,
                    "action": action,
                    "status": pr_row.status,
                    "base_branch": pr_row.base_branch,
                    "head_branch": pr_row.head_branch,
                },
                occurred_at=parse_github_dt(pr_data.get("updated_at")) or now,
            )
            mapping.last_synced_at = now
            mapping.last_sync_status = "SUCCESS"
        return f"Ingested pull_request #{pr_data['number']} ({action})."

    def _handle_pull_request_review_event(
        self,
        payload: dict[str, Any],
        organization_id: UUID,
        repo_row: GitHubRepository,
        mappings: list[Any],
    ) -> str:
        pr_data = payload.get("pull_request") or {}
        review_data = payload.get("review") or {}
        if not pr_data or not review_data:
            return "Pull request review payload incomplete."

        now = utcnow()
        for mapping in mappings:
            pr_row = upsert_normalized_pr(
                self.repo_store,
                organization_id=organization_id,
                project_id=mapping.project_id,
                github_repository_id=repo_row.id,
                repository_full_name=repo_row.full_name,
                pr_data=pr_data,
                synced_at=now,
            )
            upsert_normalized_pr_review(
                self.repo_store,
                organization_id=organization_id,
                project_id=mapping.project_id,
                github_repository_id=repo_row.id,
                pull_request=pr_row,
                review_data=review_data,
            )
            mapping.last_synced_at = now
            mapping.last_sync_status = "SUCCESS"
        return f"Ingested pull_request_review for PR #{pr_data.get('number')}."

    def _handle_check_run_event(
        self,
        payload: dict[str, Any],
        organization_id: UUID,
        repo_row: GitHubRepository,
        mappings: list[Any],
    ) -> str:
        check_data = payload.get("check_run") or {}
        if not check_data or "id" not in check_data:
            return "check_run payload incomplete."

        check_suite = check_data.get("check_suite") or {}
        head_branch = check_suite.get("head_branch")
        pr_refs = check_data.get("pull_requests") or []
        now = utcnow()

        for mapping in mappings:
            linked_pr_id: UUID | None = None
            if pr_refs:
                pr_num = pr_refs[0].get("number")
                if pr_num is not None:
                    prs = self.repo_store.list_pull_requests(
                        organization_id, project_id=mapping.project_id, limit=100
                    )
                    for p in prs:
                        if p.repository_name == repo_row.full_name and p.external_pr_number == int(pr_num):
                            linked_pr_id = p.id
                            break

            upsert_normalized_check_run(
                self.repo_store,
                organization_id=organization_id,
                project_id=mapping.project_id,
                github_repository_id=repo_row.id,
                pull_request_id=linked_pr_id,
                repository_full_name=repo_row.full_name,
                check_data=check_data,
                head_branch=head_branch,
            )
            mapping.last_synced_at = now
            mapping.last_sync_status = "SUCCESS"
        return f"Ingested check_run '{check_data.get('name')}'."

    def _handle_commit_status_event(
        self,
        payload: dict[str, Any],
        organization_id: UUID,
        repo_row: GitHubRepository,
        mappings: list[Any],
    ) -> str:
        status_id = payload.get("id")
        sha = payload.get("sha")
        if not status_id or not sha:
            return "Commit status payload missing id or sha."

        ci_status, conclusion = normalize_commit_status_state(payload.get("state"))
        context = str(payload.get("context") or "ci/status")
        now = utcnow()
        branches = payload.get("branches") or []
        branch_name = branches[0].get("name") if branches else None
        occurred_at = parse_github_dt(payload.get("updated_at")) or now

        for mapping in mappings:
            self.repo_store.upsert_ci_check_run(
                organization_id=organization_id,
                project_id=mapping.project_id,
                github_repository_id=repo_row.id,
                pull_request_id=None,
                external_check_id=int(status_id),
                source_type="COMMIT_STATUS",
                name=context,
                head_sha=str(sha),
                head_branch=branch_name,
                status=ci_status,
                conclusion=conclusion,
                details_url=payload.get("target_url"),
                started_at=occurred_at,
                completed_at=occurred_at if ci_status == "COMPLETED" else None,
            )
            self.repo_store.upsert_development_event(
                organization_id=organization_id,
                project_id=mapping.project_id,
                github_repository_id=repo_row.id,
                source_provider="GITHUB",
                event_type="CHECK_RUN",
                external_id=f"status:{status_id}",
                author_identifier="github-status",
                branch_name=branch_name,
                html_url=payload.get("target_url"),
                title=f"CI {context}: {conclusion or ci_status} ({str(sha)[:7]})",
                payload={
                    "repository": repo_row.full_name,
                    "context": context,
                    "state": payload.get("state"),
                    "description": payload.get("description"),
                    "sha": sha,
                },
                occurred_at=occurred_at,
            )
            mapping.last_synced_at = now
            mapping.last_sync_status = "SUCCESS"
        return f"Ingested commit status '{context}'."

    def _handle_branch_ref_event(
        self,
        event_name: str,
        payload: dict[str, Any],
        organization_id: UUID,
        repo_row: GitHubRepository,
        mappings: list[Any],
    ) -> str:
        if payload.get("ref_type") != "branch":
            return f"Ignored {event_name} for non-branch ref."
        branch_name = str(payload.get("ref") or "")
        if not branch_name:
            return "Branch name missing."
        for mapping in mappings:
            if event_name == "delete":
                self.repo_store.delete_branch(mapping.project_id, repo_row.id, branch_name)
            else:
                self.repo_store.upsert_branch(
                    organization_id=organization_id,
                    project_id=mapping.project_id,
                    github_repository_id=repo_row.id,
                    name=branch_name,
                    head_sha=None,
                    is_default=(branch_name == repo_row.default_branch),
                    is_protected=False,
                    last_commit_at=utcnow(),
                )
        return f"Processed branch {event_name} for '{branch_name}'."
