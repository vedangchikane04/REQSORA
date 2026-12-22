import math
import secrets
from datetime import timedelta, timezone
from typing import Any
from uuid import UUID

import jwt
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models.github import GitHubInstallation, GitHubRepository, ProjectRepositoryMapping
from app.models.mixins import utcnow
from app.repositories.github_repository import GitHubDataRepository
from app.repositories.project_repository import ProjectRepository
from app.schemas.common import PaginatedResponse
from app.schemas.github import (
    CICheckRunResponse,
    DevelopmentActivitySummary,
    DevelopmentEventResponse,
    GitHubBranchResponse,
    GitHubCallbackRequest,
    GitHubInstallationResponse,
    GitHubInstallUrlResponse,
    GitHubRepositoryResponse,
    GitHubStatusResponse,
    MappedProjectSummary,
    OrganizationDevelopmentActivityResponse,
    ProjectDevelopmentActivityResponse,
    ProjectGitHubOverviewResponse,
    ProjectGitHubSyncResponse,
    ProjectRepoMappingResponse,
    PullRequestResponse,
    PullRequestReviewResponse,
    RepoSyncResult,
)
from app.services.audit_service import AuditService
from app.services.github_client import GitHubAPIError, GitHubAppClient
from app.services.github_normalizer import (
    parse_github_dt,
    upsert_api_commit_event,
    upsert_branch_from_api,
    upsert_normalized_check_run,
    upsert_normalized_pr,
    upsert_normalized_pr_review,
)


class GitHubIntegrationService:
    """Orchestrates GitHub App installation, repository mapping, sync, and activity queries."""

    def __init__(
        self,
        db: Session,
        client: GitHubAppClient | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.db = db
        self.settings = settings or get_settings()
        self.client = client or GitHubAppClient(self.settings)
        self.repo_store = GitHubDataRepository(db)
        self.project_repo = ProjectRepository(db)
        self.audit = AuditService(db)

    # --- Install State Token Helpers ---
    def create_install_state_token(self, organization_id: UUID, user_id: UUID) -> str:
        now = utcnow()
        exp = now + timedelta(minutes=self.settings.GITHUB_INSTALL_STATE_EXPIRE_MINUTES)
        payload = {
            "type": "github_install_state",
            "org_id": str(organization_id),
            "user_id": str(user_id),
            "nonce": secrets.token_urlsafe(16),
            "iat": now,
            "exp": exp,
        }
        return jwt.encode(
            payload, self.settings.JWT_SECRET_KEY, algorithm=self.settings.JWT_ALGORITHM
        )

    def verify_install_state_token(self, state: str) -> tuple[UUID, UUID]:
        try:
            payload = jwt.decode(
                state,
                self.settings.JWT_SECRET_KEY,
                algorithms=[self.settings.JWT_ALGORITHM],
            )
            if payload.get("type") != "github_install_state":
                raise ValueError("Invalid state token type")
            return UUID(payload["org_id"]), UUID(payload["user_id"])
        except (jwt.PyJWTError, ValueError, KeyError) as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or expired GitHub installation state token.",
            ) from exc

    # --- Status & Installation Flow ---
    def get_status(self, organization_id: UUID) -> GitHubStatusResponse:
        installation = self.repo_store.get_installation_by_org(organization_id)
        repo_count = self.repo_store.count_repositories(organization_id)
        mapped_project_count = self.repo_store.count_mapped_projects(organization_id)
        return GitHubStatusResponse(
            app_configured=self.settings.is_github_app_configured,
            webhook_configured=self.settings.is_github_webhook_configured,
            app_slug=self.settings.GITHUB_APP_SLUG if self.settings.is_github_app_configured else None,
            connected=bool(installation and installation.status == "ACTIVE"),
            installation=(
                GitHubInstallationResponse.model_validate(installation) if installation else None
            ),
            repository_count=repo_count,
            mapped_project_count=mapped_project_count,
        )

    def generate_install_url(
        self, organization_id: UUID, user_id: UUID
    ) -> GitHubInstallUrlResponse:
        if not self.settings.is_github_app_configured or not self.settings.GITHUB_APP_SLUG:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=(
                    "GitHub App is not configured on the backend. Set GITHUB_APP_ID, "
                    "GITHUB_APP_SLUG, and GITHUB_APP_PRIVATE_KEY in backend/.env."
                ),
            )
        slug = self.settings.GITHUB_APP_SLUG.strip()
        state = self.create_install_state_token(organization_id, user_id)
        install_url = f"https://github.com/apps/{slug}/installations/new?state={state}"
        return GitHubInstallUrlResponse(
            install_url=install_url,
            state=state,
            expires_in_minutes=self.settings.GITHUB_INSTALL_STATE_EXPIRE_MINUTES,
            app_slug=slug,
        )

    def handle_install_callback(
        self,
        *,
        organization_id: UUID,
        user_id: UUID,
        payload: GitHubCallbackRequest,
    ) -> tuple[GitHubInstallationResponse, list[GitHubRepositoryResponse]]:
        state_org_id, state_user_id = self.verify_install_state_token(payload.state)
        if state_org_id != organization_id or state_user_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="GitHub installation state does not match the active user or organization.",
            )

        # Prevent claiming an installation actively linked to a different REQSORA organization
        existing_by_gh = self.repo_store.get_installation_by_github_id(payload.installation_id)
        if existing_by_gh is not None and existing_by_gh.organization_id != organization_id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This GitHub App installation is already connected to another REQSORA organization.",
            )

        # If OAuth code + client credentials are provided, verify the GitHub user actually holds this installation
        if payload.code and self.settings.GITHUB_CLIENT_ID and self.settings.GITHUB_CLIENT_SECRET:
            try:
                user_token = self.client.exchange_oauth_code(payload.code)
                user_installations = self.client.list_user_installations(user_token)
                allowed_ids = {int(item["id"]) for item in user_installations if "id" in item}
                if payload.installation_id not in allowed_ids:
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Authenticated GitHub user does not have access to this installation.",
                    )
            except GitHubAPIError as exc:
                raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

        try:
            gh_inst = self.client.get_installation(payload.installation_id)
        except GitHubAPIError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

        account = gh_inst.get("account") or {}
        inst_status = "SUSPENDED" if gh_inst.get("suspended_at") else "ACTIVE"
        installation = self.repo_store.upsert_installation(
            organization_id=organization_id,
            installation_id=int(gh_inst["id"]),
            account_login=str(account.get("login") or "unknown"),
            account_type=str(account.get("type") or "Organization"),
            account_avatar_url=account.get("avatar_url"),
            target_type=gh_inst.get("target_type"),
            repository_selection=str(gh_inst.get("repository_selection") or "selected"),
            permissions=gh_inst.get("permissions"),
            status=inst_status,
            installed_by_user_id=user_id,
        )

        # Fetch accessible repositories immediately
        self._refresh_repositories_for_installation(installation)

        self.audit.record_event(
            action="github.installation_connected",
            entity_type="github_installation",
            entity_id=installation.id,
            organization_id=organization_id,
            actor_type="USER",
            actor_id=user_id,
            metadata={
                "installation_id": installation.installation_id,
                "account_login": installation.account_login,
                "setup_action": payload.setup_action,
            },
        )
        self.db.commit()
        self.db.refresh(installation)
        repos = self.list_repositories(organization_id)
        return GitHubInstallationResponse.model_validate(installation), repos

    def disconnect_installation(self, organization_id: UUID, user_id: UUID) -> None:
        installation = self.repo_store.get_installation_by_org(organization_id)
        if installation is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No GitHub installation is connected for this organization.",
            )
        inst_id = installation.id
        gh_inst_id = installation.installation_id
        account_login = installation.account_login

        self.repo_store.delete_installation(installation)
        self.audit.record_event(
            action="github.installation_disconnected",
            entity_type="github_installation",
            entity_id=inst_id,
            organization_id=organization_id,
            actor_type="USER",
            actor_id=user_id,
            metadata={
                "installation_id": gh_inst_id,
                "account_login": account_login,
            },
        )
        self.db.commit()

    # --- Repository Discovery & Listing ---
    def _refresh_repositories_for_installation(
        self, installation: GitHubInstallation
    ) -> list[GitHubRepository]:
        now = utcnow()
        try:
            raw_repos = self.client.list_installation_repositories(installation.installation_id)
        except GitHubAPIError as exc:
            installation.last_sync_status = "FAILED"
            installation.last_error = exc.message
            self.db.flush()
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

        active_ids: set[int] = set()
        persisted: list[GitHubRepository] = []
        for r in raw_repos:
            gh_repo_id = int(r["id"])
            active_ids.add(gh_repo_id)
            owner = r.get("owner") or {}
            repo_row = self.repo_store.upsert_repository(
                organization_id=installation.organization_id,
                github_installation_id=installation.id,
                github_repo_id=gh_repo_id,
                owner_login=str(owner.get("login") or r.get("full_name", "").split("/")[0]),
                name=str(r["name"]),
                full_name=str(r["full_name"]),
                default_branch=r.get("default_branch"),
                is_private=bool(r.get("private", True)),
                archived=bool(r.get("archived", False)),
                html_url=r.get("html_url"),
                description=r.get("description"),
                language=r.get("language"),
                pushed_at=parse_github_dt(r.get("pushed_at")),
                is_active=True,
            )
            persisted.append(repo_row)

        self.repo_store.deactivate_missing_repositories(installation.id, active_ids)
        installation.last_synced_at = now
        installation.last_sync_status = "SUCCESS"
        installation.last_error = None
        self.db.flush()
        return persisted

    def refresh_repositories(
        self, organization_id: UUID, user_id: UUID
    ) -> list[GitHubRepositoryResponse]:
        installation = self.repo_store.get_installation_by_org(organization_id)
        if installation is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Connect a GitHub App installation before refreshing repositories.",
            )

        # Refresh installation metadata too
        try:
            gh_inst = self.client.get_installation(installation.installation_id)
            installation.status = "SUSPENDED" if gh_inst.get("suspended_at") else "ACTIVE"
            installation.repository_selection = str(
                gh_inst.get("repository_selection") or installation.repository_selection
            )
            installation.permissions = gh_inst.get("permissions") or installation.permissions
        except GitHubAPIError as exc:
            installation.last_sync_status = "FAILED"
            installation.last_error = exc.message
            self.db.commit()
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

        try:
            self._refresh_repositories_for_installation(installation)
        except HTTPException:
            self.db.commit()
            raise

        self.audit.record_event(
            action="github.repositories_refreshed",
            entity_type="github_installation",
            entity_id=installation.id,
            organization_id=organization_id,
            actor_type="USER",
            actor_id=user_id,
            metadata={"installation_id": installation.installation_id},
        )
        self.db.commit()
        return self.list_repositories(organization_id)

    def list_repositories(
        self,
        organization_id: UUID,
        *,
        search: str | None = None,
        mapped_filter: str | None = None,
    ) -> list[GitHubRepositoryResponse]:
        repos = self.repo_store.list_repositories(
            organization_id, search=search, active_only=True
        )
        mappings_rows = self.repo_store.list_org_mappings_with_projects(organization_id)
        mapped_by_repo: dict[UUID, list[MappedProjectSummary]] = {}
        for mapping, project in mappings_rows:
            mapped_by_repo.setdefault(mapping.github_repository_id, []).append(
                MappedProjectSummary(
                    mapping_id=mapping.id,
                    project_id=project.id,
                    project_name=project.name,
                    sync_enabled=mapping.sync_enabled,
                    last_synced_at=mapping.last_synced_at,
                    last_sync_status=mapping.last_sync_status,
                    last_sync_error=mapping.last_sync_error,
                )
            )

        results: list[GitHubRepositoryResponse] = []
        for repo in repos:
            mapped_projects = mapped_by_repo.get(repo.id, [])
            if mapped_filter == "mapped" and not mapped_projects:
                continue
            if mapped_filter == "unmapped" and mapped_projects:
                continue
            results.append(
                GitHubRepositoryResponse(
                    id=repo.id,
                    organization_id=repo.organization_id,
                    github_installation_id=repo.github_installation_id,
                    github_repo_id=repo.github_repo_id,
                    owner_login=repo.owner_login,
                    name=repo.name,
                    full_name=repo.full_name,
                    default_branch=repo.default_branch,
                    is_private=repo.is_private,
                    archived=repo.archived,
                    html_url=repo.html_url,
                    description=repo.description,
                    language=repo.language,
                    pushed_at=repo.pushed_at,
                    is_active=repo.is_active,
                    last_synced_at=repo.last_synced_at,
                    last_sync_status=repo.last_sync_status,
                    last_sync_error=repo.last_sync_error,
                    mapped_projects=mapped_projects,
                    created_at=repo.created_at,
                    updated_at=repo.updated_at,
                )
            )
        return results

    # --- Project Repository Mapping ---
    @staticmethod
    def _to_mapping_response(
        mapping: ProjectRepositoryMapping, repo: GitHubRepository
    ) -> ProjectRepoMappingResponse:
        return ProjectRepoMappingResponse(
            id=mapping.id,
            organization_id=mapping.organization_id,
            project_id=mapping.project_id,
            github_repository_id=mapping.github_repository_id,
            repository_full_name=repo.full_name,
            repository_html_url=repo.html_url,
            default_branch=repo.default_branch,
            is_private=repo.is_private,
            sync_enabled=mapping.sync_enabled,
            last_synced_at=mapping.last_synced_at,
            last_sync_status=mapping.last_sync_status,
            last_sync_error=mapping.last_sync_error,
            created_at=mapping.created_at,
            updated_at=mapping.updated_at,
        )

    def list_project_mappings(
        self, organization_id: UUID, project_id: UUID
    ) -> list[ProjectRepoMappingResponse]:
        rows = self.repo_store.list_project_mappings(organization_id, project_id)
        return [self._to_mapping_response(m, r) for m, r in rows]

    def map_repository_to_project(
        self,
        *,
        organization_id: UUID,
        project_id: UUID,
        user_id: UUID,
        github_repository_id: UUID,
        trigger_initial_sync: bool = True,
    ) -> tuple[ProjectRepoMappingResponse, RepoSyncResult | None]:
        repo = self.repo_store.get_repository_by_id(organization_id, github_repository_id)
        if repo is None or not repo.is_active:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="GitHub repository not found in this organization.",
            )

        existing = self.repo_store.get_mapping_by_project_repo(project_id, github_repository_id)
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This repository is already mapped to the selected project.",
            )

        mapping = ProjectRepositoryMapping(
            organization_id=organization_id,
            project_id=project_id,
            github_repository_id=github_repository_id,
            mapped_by_user_id=user_id,
            sync_enabled=True,
            last_sync_status="NEVER_SYNCED",
        )
        self.db.add(mapping)
        self.db.flush()

        self.audit.record_event(
            action="github.repository_mapped",
            entity_type="project_repository_mapping",
            entity_id=mapping.id,
            organization_id=organization_id,
            project_id=project_id,
            actor_type="USER",
            actor_id=user_id,
            metadata={"repository": repo.full_name, "github_repository_id": str(repo.id)},
        )

        sync_result: RepoSyncResult | None = None
        if trigger_initial_sync:
            installation = self.repo_store.get_installation_by_org(organization_id)
            if installation is not None and installation.status == "ACTIVE":
                sync_result = self._sync_single_mapping(installation, mapping, repo, user_id)

        self.db.commit()
        self.db.refresh(mapping)
        return self._to_mapping_response(mapping, repo), sync_result

    def unmap_repository_from_project(
        self,
        *,
        organization_id: UUID,
        project_id: UUID,
        user_id: UUID,
        mapping_id: UUID,
    ) -> None:
        mapping = self.repo_store.get_project_mapping(organization_id, project_id, mapping_id)
        if mapping is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Project repository mapping not found.",
            )
        repo = self.repo_store.get_repository_by_id(organization_id, mapping.github_repository_id)
        repo_name = repo.full_name if repo else str(mapping.github_repository_id)
        self.db.delete(mapping)
        self.audit.record_event(
            action="github.repository_unmapped",
            entity_type="project_repository_mapping",
            entity_id=mapping_id,
            organization_id=organization_id,
            project_id=project_id,
            actor_type="USER",
            actor_id=user_id,
            metadata={"repository": repo_name},
        )
        self.db.commit()

    # --- Repository Synchronization (via GitHub REST API, never cloning) ---
    def _sync_single_mapping(
        self,
        installation: GitHubInstallation,
        mapping: ProjectRepositoryMapping,
        repo: GitHubRepository,
        actor_user_id: UUID | None,
    ) -> RepoSyncResult:
        now = utcnow()
        mapping.last_sync_status = "SYNCING"
        self.db.flush()

        owner = repo.owner_login
        name = repo.name
        gh_inst_id = installation.installation_id

        branches_synced = 0
        commits_synced = 0
        prs_synced = 0
        reviews_synced = 0
        checks_synced = 0

        try:
            # 1. Refresh repository metadata
            repo_meta = self.client.get_repository(gh_inst_id, owner, name)
            repo.default_branch = repo_meta.get("default_branch") or repo.default_branch
            repo.is_private = bool(repo_meta.get("private", repo.is_private))
            repo.archived = bool(repo_meta.get("archived", repo.archived))
            repo.language = repo_meta.get("language")
            repo.description = repo_meta.get("description")
            repo.pushed_at = parse_github_dt(repo_meta.get("pushed_at")) or repo.pushed_at

            # 2. Branches
            branches = self.client.list_branches(gh_inst_id, owner, name, per_page=50)
            default_head_sha: str | None = None
            for b in branches:
                branch_row = upsert_branch_from_api(
                    self.repo_store,
                    organization_id=mapping.organization_id,
                    project_id=mapping.project_id,
                    github_repository_id=repo.id,
                    default_branch=repo.default_branch,
                    branch_data=b,
                )
                branches_synced += 1
                if branch_row.is_default:
                    default_head_sha = branch_row.head_sha

            # 3. Commits on default branch
            commits = self.client.list_commits(
                gh_inst_id, owner, name, sha=repo.default_branch, per_page=30
            )
            for c in commits:
                upsert_api_commit_event(
                    self.repo_store,
                    organization_id=mapping.organization_id,
                    project_id=mapping.project_id,
                    github_repository_id=repo.id,
                    repository_full_name=repo.full_name,
                    branch_name=repo.default_branch,
                    commit_data=c,
                )
                commits_synced += 1

            # 4. Pull Requests + Reviews + Check Runs
            prs = self.client.list_pull_requests(
                gh_inst_id, owner, name, state="all", per_page=30
            )
            for idx, pr_data in enumerate(prs):
                pr_row = upsert_normalized_pr(
                    self.repo_store,
                    organization_id=mapping.organization_id,
                    project_id=mapping.project_id,
                    github_repository_id=repo.id,
                    repository_full_name=repo.full_name,
                    pr_data=pr_data,
                    synced_at=now,
                )
                prs_synced += 1

                # Record normalized PR lifecycle event
                self.repo_store.upsert_development_event(
                    organization_id=mapping.organization_id,
                    project_id=mapping.project_id,
                    github_repository_id=repo.id,
                    source_provider="GITHUB",
                    event_type="PULL_REQUEST",
                    external_id=str(pr_data.get("id") or f"{repo.full_name}#{pr_row.external_pr_number}"),
                    author_identifier=pr_row.author_handle,
                    branch_name=pr_row.head_branch,
                    html_url=pr_row.url,
                    title=f"PR #{pr_row.external_pr_number}: {pr_row.title}",
                    payload={
                        "repository": repo.full_name,
                        "number": pr_row.external_pr_number,
                        "status": pr_row.status,
                        "base_branch": pr_row.base_branch,
                        "head_branch": pr_row.head_branch,
                    },
                    occurred_at=pr_row.merged_at
                    or pr_row.closed_at
                    or pr_row.opened_at
                    or now,
                )

                # Fetch reviews & checks for the 15 most recent PRs to stay within API limits
                if idx < 15:
                    reviews = self.client.list_pull_request_reviews(
                        gh_inst_id, owner, name, pr_row.external_pr_number
                    )
                    for rev in reviews:
                        upsert_normalized_pr_review(
                            self.repo_store,
                            organization_id=mapping.organization_id,
                            project_id=mapping.project_id,
                            github_repository_id=repo.id,
                            pull_request=pr_row,
                            review_data=rev,
                        )
                        reviews_synced += 1

                    head_sha = (pr_data.get("head") or {}).get("sha")
                    if head_sha:
                        checks = self.client.list_check_runs(gh_inst_id, owner, name, head_sha)
                        for chk in checks:
                            upsert_normalized_check_run(
                                self.repo_store,
                                organization_id=mapping.organization_id,
                                project_id=mapping.project_id,
                                github_repository_id=repo.id,
                                pull_request_id=pr_row.id,
                                repository_full_name=repo.full_name,
                                check_data=chk,
                                head_branch=pr_row.head_branch,
                            )
                            checks_synced += 1

            # 5. Default branch head check runs
            if default_head_sha:
                default_checks = self.client.list_check_runs(
                    gh_inst_id, owner, name, default_head_sha
                )
                for chk in default_checks:
                    upsert_normalized_check_run(
                        self.repo_store,
                        organization_id=mapping.organization_id,
                        project_id=mapping.project_id,
                        github_repository_id=repo.id,
                        pull_request_id=None,
                        repository_full_name=repo.full_name,
                        check_data=chk,
                        head_branch=repo.default_branch,
                    )
                    checks_synced += 1

            mapping.last_synced_at = now
            mapping.last_sync_status = "SUCCESS"
            mapping.last_sync_error = None
            repo.last_synced_at = now
            repo.last_sync_status = "SUCCESS"
            repo.last_sync_error = None
            installation.last_synced_at = now
            installation.last_sync_status = "SUCCESS"
            installation.last_error = None

            self.audit.record_event(
                action="github.repository_synced",
                entity_type="project_repository_mapping",
                entity_id=mapping.id,
                organization_id=mapping.organization_id,
                project_id=mapping.project_id,
                actor_type="USER" if actor_user_id else "SYSTEM",
                actor_id=actor_user_id,
                metadata={
                    "repository": repo.full_name,
                    "branches": branches_synced,
                    "commits": commits_synced,
                    "pull_requests": prs_synced,
                    "reviews": reviews_synced,
                    "check_runs": checks_synced,
                },
            )
            self.db.flush()
            return RepoSyncResult(
                github_repository_id=repo.id,
                full_name=repo.full_name,
                status="SUCCESS",
                branches_synced=branches_synced,
                commits_synced=commits_synced,
                pull_requests_synced=prs_synced,
                reviews_synced=reviews_synced,
                check_runs_synced=checks_synced,
                synced_at=now,
            )

        except GitHubAPIError as exc:
            mapping.last_synced_at = now
            mapping.last_sync_status = "FAILED"
            mapping.last_sync_error = exc.message
            repo.last_synced_at = now
            repo.last_sync_status = "FAILED"
            repo.last_sync_error = exc.message
            self.db.flush()
            try:
                from app.services.automation_service import AutomationService

                AutomationService(self.db).emit_event(
                    organization_id=mapping.organization_id,
                    project_id=mapping.project_id,
                    event_type="INTEGRATION_SYNC_FAILED",
                    entity_type="github_repository",
                    entity_id=repo.id,
                    safe_payload={
                        "provider": "GITHUB",
                        "repository": repo.full_name,
                        "error_message": (exc.message or "GitHub sync failed")[:500],
                    },
                    dispatch_now=False,
                    idempotency_key=f"sync_failed:GITHUB:{repo.id}:{now.strftime('%Y%m%d%H')}",
                )
            except Exception:
                pass
            return RepoSyncResult(
                github_repository_id=repo.id,
                full_name=repo.full_name,
                status="FAILED",
                branches_synced=branches_synced,
                commits_synced=commits_synced,
                pull_requests_synced=prs_synced,
                reviews_synced=reviews_synced,
                check_runs_synced=checks_synced,
                error=exc.message,
                synced_at=now,
            )

    def sync_project_repositories(
        self,
        *,
        organization_id: UUID,
        project_id: UUID,
        user_id: UUID,
        github_repository_id: UUID | None = None,
    ) -> ProjectGitHubSyncResponse:
        installation = self.repo_store.get_installation_by_org(organization_id)
        if installation is None or installation.status != "ACTIVE":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="An active GitHub App installation is required to synchronize repositories.",
            )

        mappings = self.repo_store.list_project_mappings(organization_id, project_id)
        if github_repository_id is not None:
            mappings = [(m, r) for m, r in mappings if r.id == github_repository_id]

        if not mappings:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No mapped GitHub repositories found for this project.",
            )

        results: list[RepoSyncResult] = []
        for mapping, repo in mappings:
            results.append(self._sync_single_mapping(installation, mapping, repo, user_id))

        self.db.commit()
        return ProjectGitHubSyncResponse(project_id=project_id, results=results)

    # --- Project & Org Development Evidence Queries ---
    def _build_pr_responses(
        self, organization_id: UUID, project_id: UUID | None = None
    ) -> list[PullRequestResponse]:
        prs = self.repo_store.list_pull_requests(organization_id, project_id=project_id, limit=30)
        pr_ids = [pr.id for pr in prs]
        reviews = self.repo_store.list_reviews_for_prs(pr_ids)
        reviews_by_pr: dict[UUID, list[PullRequestReviewResponse]] = {}
        for rev in reviews:
            reviews_by_pr.setdefault(rev.pull_request_id, []).append(
                PullRequestReviewResponse.model_validate(rev)
            )

        checks = self.repo_store.list_ci_check_runs(organization_id, project_id=project_id, limit=100)
        checks_by_pr: dict[UUID, list[str]] = {}
        for chk in checks:
            if chk.pull_request_id:
                label = chk.conclusion or chk.status
                checks_by_pr.setdefault(chk.pull_request_id, []).append(label)

        responses: list[PullRequestResponse] = []
        for pr in prs:
            pr_reviews = reviews_by_pr.get(pr.id, [])
            pr_checks = checks_by_pr.get(pr.id, [])
            ci_status: str | None = None
            if pr_checks:
                if any(c in {"FAILURE", "TIMED_OUT", "CANCELLED"} for c in pr_checks):
                    ci_status = "FAILURE"
                elif any(c in {"QUEUED", "IN_PROGRESS"} for c in pr_checks):
                    ci_status = "IN_PROGRESS"
                else:
                    ci_status = "SUCCESS"

            responses.append(
                PullRequestResponse(
                    id=pr.id,
                    organization_id=pr.organization_id,
                    project_id=pr.project_id,
                    github_repository_id=pr.github_repository_id,
                    external_pr_id=pr.external_pr_id,
                    external_pr_number=pr.external_pr_number,
                    repository_name=pr.repository_name,
                    title=pr.title,
                    author_handle=pr.author_handle,
                    status=pr.status,
                    draft=pr.draft,
                    base_branch=pr.base_branch,
                    head_branch=pr.head_branch,
                    opened_at=pr.opened_at,
                    closed_at=pr.closed_at,
                    merged_at=pr.merged_at,
                    last_synced_at=pr.last_synced_at,
                    url=pr.url,
                    review_count=len(pr_reviews),
                    latest_review_state=pr_reviews[0].state if pr_reviews else None,
                    ci_status=ci_status,
                    reviews=pr_reviews,
                    created_at=pr.created_at,
                    updated_at=pr.updated_at,
                )
            )
        return responses

    def get_project_github_overview(
        self, organization_id: UUID, project_id: UUID
    ) -> ProjectGitHubOverviewResponse:
        installation = self.repo_store.get_installation_by_org(organization_id)
        mappings = self.list_project_mappings(organization_id, project_id)
        counts = self.repo_store.get_activity_counts(organization_id, project_id=project_id)
        return ProjectGitHubOverviewResponse(
            connected=bool(installation and installation.status == "ACTIVE"),
            installation_status=installation.status if installation else None,
            mappings=mappings,
            summary=DevelopmentActivitySummary(**counts),
        )

    def get_project_development_activity(
        self,
        organization_id: UUID,
        project_id: UUID,
        *,
        event_type: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> ProjectDevelopmentActivityResponse:
        counts = self.repo_store.get_activity_counts(organization_id, project_id=project_id)
        prs = self._build_pr_responses(organization_id, project_id=project_id)
        branches = [
            GitHubBranchResponse.model_validate(b)
            for b in self.repo_store.list_branches(organization_id, project_id)
        ]
        checks = [
            CICheckRunResponse.model_validate(c)
            for c in self.repo_store.list_ci_check_runs(organization_id, project_id=project_id)
        ]
        ev_rows, total = self.repo_store.list_development_events(
            organization_id,
            project_id=project_id,
            event_type=event_type,
            page=page,
            page_size=page_size,
        )
        total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
        return ProjectDevelopmentActivityResponse(
            summary=DevelopmentActivitySummary(**counts),
            pull_requests=prs,
            branches=branches,
            check_runs=checks,
            events=PaginatedResponse(
                items=[DevelopmentEventResponse.model_validate(e) for e in ev_rows],
                total=total,
                page=page,
                page_size=page_size,
                total_pages=total_pages,
            ),
        )

    def get_organization_development_activity(
        self,
        organization_id: UUID,
        *,
        event_type: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> OrganizationDevelopmentActivityResponse:
        counts = self.repo_store.get_activity_counts(organization_id)
        prs = self._build_pr_responses(organization_id)
        checks = [
            CICheckRunResponse.model_validate(c)
            for c in self.repo_store.list_ci_check_runs(organization_id)
        ]
        ev_rows, total = self.repo_store.list_development_events(
            organization_id,
            event_type=event_type,
            page=page,
            page_size=page_size,
        )
        total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
        return OrganizationDevelopmentActivityResponse(
            summary=DevelopmentActivitySummary(**counts),
            pull_requests=prs,
            check_runs=checks,
            events=PaginatedResponse(
                items=[DevelopmentEventResponse.model_validate(e) for e in ev_rows],
                total=total,
                page=page,
                page_size=page_size,
                total_pages=total_pages,
            ),
        )
