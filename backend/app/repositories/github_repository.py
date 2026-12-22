from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.models.github import (
    CICheckRun,
    GitHubBranch,
    GitHubInstallation,
    GitHubRepository,
    GitHubWebhookDelivery,
    ProjectRepositoryMapping,
    PullRequestReview,
)
from app.models.intelligence import DevelopmentEvent, PullRequest
from app.models.mixins import utcnow
from app.models.project import Project


class GitHubDataRepository:
    """Database access and idempotent upsert helpers for GitHub integration entities."""

    def __init__(self, db: Session) -> None:
        self.db = db

    # --- Installations ---
    def get_installation_by_org(self, organization_id: UUID) -> GitHubInstallation | None:
        return self.db.scalar(
            select(GitHubInstallation).where(
                GitHubInstallation.organization_id == organization_id
            )
        )

    def get_installation_by_github_id(self, installation_id: int) -> GitHubInstallation | None:
        return self.db.scalar(
            select(GitHubInstallation).where(
                GitHubInstallation.installation_id == installation_id
            )
        )

    def upsert_installation(
        self,
        *,
        organization_id: UUID,
        installation_id: int,
        account_login: str,
        account_type: str,
        account_avatar_url: str | None,
        target_type: str | None,
        repository_selection: str,
        permissions: dict[str, Any] | None,
        status: str,
        installed_by_user_id: UUID | None,
    ) -> GitHubInstallation:
        existing = self.get_installation_by_org(organization_id)
        now = utcnow()
        if existing is None:
            existing = GitHubInstallation(
                organization_id=organization_id,
                installation_id=installation_id,
                account_login=account_login,
                account_type=account_type,
                account_avatar_url=account_avatar_url,
                target_type=target_type,
                repository_selection=repository_selection,
                permissions=permissions,
                status=status,
                installed_by_user_id=installed_by_user_id,
                installed_at=now,
            )
            self.db.add(existing)
        else:
            existing.installation_id = installation_id
            existing.account_login = account_login
            existing.account_type = account_type
            existing.account_avatar_url = account_avatar_url
            existing.target_type = target_type
            existing.repository_selection = repository_selection
            existing.permissions = permissions
            existing.status = status
            if installed_by_user_id is not None:
                existing.installed_by_user_id = installed_by_user_id
            existing.last_error = None
        self.db.flush()
        return existing

    def delete_installation(self, installation: GitHubInstallation) -> None:
        self.db.delete(installation)
        self.db.flush()

    # --- Repositories ---
    def get_repository_by_id(
        self, organization_id: UUID, repo_id: UUID
    ) -> GitHubRepository | None:
        return self.db.scalar(
            select(GitHubRepository).where(
                GitHubRepository.id == repo_id,
                GitHubRepository.organization_id == organization_id,
            )
        )

    def get_repository_by_github_id(
        self, organization_id: UUID, github_repo_id: int
    ) -> GitHubRepository | None:
        return self.db.scalar(
            select(GitHubRepository).where(
                GitHubRepository.organization_id == organization_id,
                GitHubRepository.github_repo_id == github_repo_id,
            )
        )

    def upsert_repository(
        self,
        *,
        organization_id: UUID,
        github_installation_id: UUID,
        github_repo_id: int,
        owner_login: str,
        name: str,
        full_name: str,
        default_branch: str | None,
        is_private: bool,
        archived: bool,
        html_url: str | None,
        description: str | None,
        language: str | None,
        pushed_at: datetime | None,
        is_active: bool = True,
    ) -> GitHubRepository:
        repo = self.get_repository_by_github_id(organization_id, github_repo_id)
        if repo is None:
            repo = GitHubRepository(
                organization_id=organization_id,
                github_installation_id=github_installation_id,
                github_repo_id=github_repo_id,
                owner_login=owner_login,
                name=name,
                full_name=full_name,
                default_branch=default_branch,
                is_private=is_private,
                archived=archived,
                html_url=html_url,
                description=description,
                language=language,
                pushed_at=pushed_at,
                is_active=is_active,
            )
            self.db.add(repo)
        else:
            repo.github_installation_id = github_installation_id
            repo.owner_login = owner_login
            repo.name = name
            repo.full_name = full_name
            repo.default_branch = default_branch
            repo.is_private = is_private
            repo.archived = archived
            repo.html_url = html_url
            repo.description = description
            repo.language = language
            repo.pushed_at = pushed_at
            repo.is_active = is_active
        self.db.flush()
        return repo

    def deactivate_missing_repositories(
        self, github_installation_id: UUID, active_github_repo_ids: set[int]
    ) -> None:
        repos = self.db.scalars(
            select(GitHubRepository).where(
                GitHubRepository.github_installation_id == github_installation_id
            )
        ).all()
        for repo in repos:
            if repo.github_repo_id not in active_github_repo_ids:
                repo.is_active = False
        self.db.flush()

    def list_repositories(
        self,
        organization_id: UUID,
        *,
        search: str | None = None,
        active_only: bool = True,
    ) -> list[GitHubRepository]:
        stmt = select(GitHubRepository).where(
            GitHubRepository.organization_id == organization_id
        )
        if active_only:
            stmt = stmt.where(GitHubRepository.is_active.is_(True))
        if search and search.strip():
            pattern = f"%{search.strip()}%"
            stmt = stmt.where(GitHubRepository.full_name.ilike(pattern))
        stmt = stmt.order_by(GitHubRepository.full_name.asc())
        return list(self.db.scalars(stmt).all())

    def count_repositories(self, organization_id: UUID) -> int:
        return int(
            self.db.scalar(
                select(func.count(GitHubRepository.id)).where(
                    GitHubRepository.organization_id == organization_id,
                    GitHubRepository.is_active.is_(True),
                )
            )
            or 0
        )

    # --- Project Mappings ---
    def list_org_mappings_with_projects(
        self, organization_id: UUID
    ) -> list[tuple[ProjectRepositoryMapping, Project]]:
        stmt = (
            select(ProjectRepositoryMapping, Project)
            .join(Project, Project.id == ProjectRepositoryMapping.project_id)
            .where(ProjectRepositoryMapping.organization_id == organization_id)
        )
        return list(self.db.execute(stmt).all())

    def list_project_mappings(
        self, organization_id: UUID, project_id: UUID
    ) -> list[tuple[ProjectRepositoryMapping, GitHubRepository]]:
        stmt = (
            select(ProjectRepositoryMapping, GitHubRepository)
            .join(
                GitHubRepository,
                GitHubRepository.id == ProjectRepositoryMapping.github_repository_id,
            )
            .where(
                ProjectRepositoryMapping.organization_id == organization_id,
                ProjectRepositoryMapping.project_id == project_id,
            )
            .order_by(GitHubRepository.full_name.asc())
        )
        return list(self.db.execute(stmt).all())

    def list_mappings_for_github_repo(
        self, organization_id: UUID, github_repository_id: UUID
    ) -> list[ProjectRepositoryMapping]:
        return list(
            self.db.scalars(
                select(ProjectRepositoryMapping).where(
                    ProjectRepositoryMapping.organization_id == organization_id,
                    ProjectRepositoryMapping.github_repository_id == github_repository_id,
                    ProjectRepositoryMapping.sync_enabled.is_(True),
                )
            ).all()
        )

    def get_project_mapping(
        self, organization_id: UUID, project_id: UUID, mapping_id: UUID
    ) -> ProjectRepositoryMapping | None:
        return self.db.scalar(
            select(ProjectRepositoryMapping).where(
                ProjectRepositoryMapping.id == mapping_id,
                ProjectRepositoryMapping.organization_id == organization_id,
                ProjectRepositoryMapping.project_id == project_id,
            )
        )

    def get_mapping_by_project_repo(
        self, project_id: UUID, github_repository_id: UUID
    ) -> ProjectRepositoryMapping | None:
        return self.db.scalar(
            select(ProjectRepositoryMapping).where(
                ProjectRepositoryMapping.project_id == project_id,
                ProjectRepositoryMapping.github_repository_id == github_repository_id,
            )
        )

    def count_mapped_projects(self, organization_id: UUID) -> int:
        return int(
            self.db.scalar(
                select(func.count(func.distinct(ProjectRepositoryMapping.project_id))).where(
                    ProjectRepositoryMapping.organization_id == organization_id
                )
            )
            or 0
        )

    # --- Branches ---
    def upsert_branch(
        self,
        *,
        organization_id: UUID,
        project_id: UUID,
        github_repository_id: UUID,
        name: str,
        head_sha: str | None,
        is_default: bool,
        is_protected: bool,
        last_commit_at: datetime | None = None,
    ) -> GitHubBranch:
        branch = self.db.scalar(
            select(GitHubBranch).where(
                GitHubBranch.project_id == project_id,
                GitHubBranch.github_repository_id == github_repository_id,
                GitHubBranch.name == name,
            )
        )
        if branch is None:
            branch = GitHubBranch(
                organization_id=organization_id,
                project_id=project_id,
                github_repository_id=github_repository_id,
                name=name,
                head_sha=head_sha,
                is_default=is_default,
                is_protected=is_protected,
                last_commit_at=last_commit_at,
            )
            self.db.add(branch)
        else:
            branch.head_sha = head_sha
            branch.is_default = is_default
            branch.is_protected = is_protected
            if last_commit_at is not None:
                branch.last_commit_at = last_commit_at
        self.db.flush()
        return branch

    def delete_branch(
        self, project_id: UUID, github_repository_id: UUID, name: str
    ) -> None:
        branch = self.db.scalar(
            select(GitHubBranch).where(
                GitHubBranch.project_id == project_id,
                GitHubBranch.github_repository_id == github_repository_id,
                GitHubBranch.name == name,
            )
        )
        if branch is not None:
            self.db.delete(branch)
            self.db.flush()

    # --- Pull Requests ---
    def upsert_pull_request(
        self,
        *,
        organization_id: UUID,
        project_id: UUID,
        github_repository_id: UUID | None,
        external_pr_id: int | None,
        external_pr_number: int,
        repository_name: str,
        title: str,
        author_handle: str | None,
        status: str,
        draft: bool,
        base_branch: str | None,
        head_branch: str | None,
        opened_at: datetime | None,
        closed_at: datetime | None,
        merged_at: datetime | None,
        url: str | None,
        synced_at: datetime,
    ) -> PullRequest:
        pr = self.db.scalar(
            select(PullRequest).where(
                PullRequest.project_id == project_id,
                PullRequest.repository_name == repository_name,
                PullRequest.external_pr_number == external_pr_number,
            )
        )
        if pr is None:
            pr = PullRequest(
                organization_id=organization_id,
                project_id=project_id,
                github_repository_id=github_repository_id,
                external_pr_id=external_pr_id,
                external_pr_number=external_pr_number,
                repository_name=repository_name,
                title=title[:300],
                author_handle=author_handle,
                status=status,
                draft=draft,
                base_branch=base_branch,
                head_branch=head_branch,
                opened_at=opened_at,
                closed_at=closed_at,
                merged_at=merged_at,
                last_synced_at=synced_at,
                url=url,
            )
            self.db.add(pr)
        else:
            pr.github_repository_id = github_repository_id
            pr.external_pr_id = external_pr_id
            pr.title = title[:300]
            pr.author_handle = author_handle
            pr.status = status
            pr.draft = draft
            pr.base_branch = base_branch
            pr.head_branch = head_branch
            pr.opened_at = opened_at
            pr.closed_at = closed_at
            pr.merged_at = merged_at
            pr.last_synced_at = synced_at
            pr.url = url
        self.db.flush()
        return pr

    # --- Pull Request Reviews ---
    def upsert_pull_request_review(
        self,
        *,
        organization_id: UUID,
        project_id: UUID,
        pull_request_id: UUID,
        external_review_id: int,
        reviewer_handle: str | None,
        state: str,
        body: str | None,
        commit_sha: str | None,
        html_url: str | None,
        submitted_at: datetime | None,
    ) -> PullRequestReview:
        review = self.db.scalar(
            select(PullRequestReview).where(
                PullRequestReview.pull_request_id == pull_request_id,
                PullRequestReview.external_review_id == external_review_id,
            )
        )
        if review is None:
            review = PullRequestReview(
                organization_id=organization_id,
                project_id=project_id,
                pull_request_id=pull_request_id,
                external_review_id=external_review_id,
                reviewer_handle=reviewer_handle,
                state=state,
                body=body,
                commit_sha=commit_sha,
                html_url=html_url,
                submitted_at=submitted_at,
            )
            self.db.add(review)
        else:
            review.reviewer_handle = reviewer_handle
            review.state = state
            review.body = body
            review.commit_sha = commit_sha
            review.html_url = html_url
            review.submitted_at = submitted_at
        self.db.flush()
        return review

    # --- CI Check Runs ---
    def upsert_ci_check_run(
        self,
        *,
        organization_id: UUID,
        project_id: UUID,
        github_repository_id: UUID | None,
        pull_request_id: UUID | None,
        external_check_id: int,
        source_type: str,
        name: str,
        head_sha: str,
        head_branch: str | None,
        status: str,
        conclusion: str | None,
        details_url: str | None,
        started_at: datetime | None,
        completed_at: datetime | None,
    ) -> CICheckRun:
        check = self.db.scalar(
            select(CICheckRun).where(
                CICheckRun.project_id == project_id,
                CICheckRun.github_repository_id == github_repository_id,
                CICheckRun.source_type == source_type,
                CICheckRun.external_check_id == external_check_id,
            )
        )
        if check is None:
            check = CICheckRun(
                organization_id=organization_id,
                project_id=project_id,
                github_repository_id=github_repository_id,
                pull_request_id=pull_request_id,
                external_check_id=external_check_id,
                source_type=source_type,
                name=name[:255],
                head_sha=head_sha,
                head_branch=head_branch,
                status=status,
                conclusion=conclusion,
                details_url=details_url,
                started_at=started_at,
                completed_at=completed_at,
            )
            self.db.add(check)
        else:
            if pull_request_id is not None:
                check.pull_request_id = pull_request_id
            check.name = name[:255]
            check.head_sha = head_sha
            if head_branch is not None:
                check.head_branch = head_branch
            check.status = status
            check.conclusion = conclusion
            check.details_url = details_url
            check.started_at = started_at
            check.completed_at = completed_at
        self.db.flush()
        return check

    # --- Development Events ---
    def upsert_development_event(
        self,
        *,
        organization_id: UUID,
        project_id: UUID,
        github_repository_id: UUID | None,
        source_provider: str,
        event_type: str,
        external_id: str,
        author_identifier: str | None,
        branch_name: str | None,
        html_url: str | None,
        title: str,
        payload: dict[str, Any] | None,
        occurred_at: datetime,
    ) -> DevelopmentEvent:
        event = self.db.scalar(
            select(DevelopmentEvent).where(
                DevelopmentEvent.project_id == project_id,
                DevelopmentEvent.source_provider == source_provider,
                DevelopmentEvent.event_type == event_type,
                DevelopmentEvent.external_id == external_id,
            )
        )
        if event is None:
            event = DevelopmentEvent(
                organization_id=organization_id,
                project_id=project_id,
                github_repository_id=github_repository_id,
                source_provider=source_provider,
                event_type=event_type,
                external_id=external_id,
                author_identifier=author_identifier,
                branch_name=branch_name,
                html_url=html_url,
                title=title[:300],
                payload=payload,
                occurred_at=occurred_at,
            )
            self.db.add(event)
        else:
            event.github_repository_id = github_repository_id
            event.author_identifier = author_identifier
            if branch_name is not None:
                event.branch_name = branch_name
            if html_url is not None:
                event.html_url = html_url
            event.title = title[:300]
            event.payload = payload
            event.occurred_at = occurred_at
        self.db.flush()
        return event

    # --- Webhook Deliveries ---
    def get_webhook_delivery(self, delivery_id: str) -> GitHubWebhookDelivery | None:
        return self.db.scalar(
            select(GitHubWebhookDelivery).where(
                GitHubWebhookDelivery.delivery_id == delivery_id
            )
        )

    # --- Activity Queries ---
    def list_pull_requests(
        self, organization_id: UUID, project_id: UUID | None = None, limit: int = 30
    ) -> list[PullRequest]:
        stmt = select(PullRequest).where(PullRequest.organization_id == organization_id)
        if project_id is not None:
            stmt = stmt.where(PullRequest.project_id == project_id)
        stmt = stmt.order_by(desc(PullRequest.updated_at)).limit(limit)
        return list(self.db.scalars(stmt).all())

    def list_reviews_for_prs(self, pr_ids: list[UUID]) -> list[PullRequestReview]:
        if not pr_ids:
            return []
        stmt = (
            select(PullRequestReview)
            .where(PullRequestReview.pull_request_id.in_(pr_ids))
            .order_by(desc(PullRequestReview.submitted_at))
        )
        return list(self.db.scalars(stmt).all())

    def list_branches(self, organization_id: UUID, project_id: UUID) -> list[GitHubBranch]:
        stmt = (
            select(GitHubBranch)
            .where(
                GitHubBranch.organization_id == organization_id,
                GitHubBranch.project_id == project_id,
            )
            .order_by(desc(GitHubBranch.is_default), GitHubBranch.name.asc())
        )
        return list(self.db.scalars(stmt).all())

    def list_ci_check_runs(
        self, organization_id: UUID, project_id: UUID | None = None, limit: int = 50
    ) -> list[CICheckRun]:
        stmt = select(CICheckRun).where(CICheckRun.organization_id == organization_id)
        if project_id is not None:
            stmt = stmt.where(CICheckRun.project_id == project_id)
        stmt = stmt.order_by(desc(CICheckRun.updated_at)).limit(limit)
        return list(self.db.scalars(stmt).all())

    def list_development_events(
        self,
        organization_id: UUID,
        *,
        project_id: UUID | None = None,
        event_type: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[DevelopmentEvent], int]:
        stmt = select(DevelopmentEvent).where(
            DevelopmentEvent.organization_id == organization_id
        )
        count_stmt = select(func.count(DevelopmentEvent.id)).where(
            DevelopmentEvent.organization_id == organization_id
        )
        if project_id is not None:
            stmt = stmt.where(DevelopmentEvent.project_id == project_id)
            count_stmt = count_stmt.where(DevelopmentEvent.project_id == project_id)
        if event_type and event_type.strip():
            et = event_type.strip().upper()
            stmt = stmt.where(DevelopmentEvent.event_type == et)
            count_stmt = count_stmt.where(DevelopmentEvent.event_type == et)

        total = int(self.db.scalar(count_stmt) or 0)
        offset = (page - 1) * page_size
        items = list(
            self.db.scalars(
                stmt.order_by(desc(DevelopmentEvent.occurred_at)).offset(offset).limit(page_size)
            ).all()
        )
        return items, total

    def get_activity_counts(
        self, organization_id: UUID, project_id: UUID | None = None
    ) -> dict[str, Any]:
        pr_filter = [PullRequest.organization_id == organization_id]
        ev_filter = [
            DevelopmentEvent.organization_id == organization_id,
            DevelopmentEvent.event_type == "COMMIT",
        ]
        rev_filter = [PullRequestReview.organization_id == organization_id]
        chk_filter = [CICheckRun.organization_id == organization_id]
        br_filter = [GitHubBranch.organization_id == organization_id]
        map_filter = [ProjectRepositoryMapping.organization_id == organization_id]

        if project_id is not None:
            pr_filter.append(PullRequest.project_id == project_id)
            ev_filter.append(DevelopmentEvent.project_id == project_id)
            rev_filter.append(PullRequestReview.project_id == project_id)
            chk_filter.append(CICheckRun.project_id == project_id)
            br_filter.append(GitHubBranch.project_id == project_id)
            map_filter.append(ProjectRepositoryMapping.project_id == project_id)

        pr_count = int(self.db.scalar(select(func.count(PullRequest.id)).where(*pr_filter)) or 0)
        open_pr = int(
            self.db.scalar(
                select(func.count(PullRequest.id)).where(*pr_filter, PullRequest.status == "OPEN")
            )
            or 0
        )
        merged_pr = int(
            self.db.scalar(
                select(func.count(PullRequest.id)).where(*pr_filter, PullRequest.status == "MERGED")
            )
            or 0
        )
        commit_count = int(
            self.db.scalar(select(func.count(DevelopmentEvent.id)).where(*ev_filter)) or 0
        )
        review_count = int(
            self.db.scalar(select(func.count(PullRequestReview.id)).where(*rev_filter)) or 0
        )
        check_run_count = int(
            self.db.scalar(select(func.count(CICheckRun.id)).where(*chk_filter)) or 0
        )
        branch_count = int(
            self.db.scalar(select(func.count(GitHubBranch.id)).where(*br_filter)) or 0
        )
        last_synced_at = self.db.scalar(
            select(func.max(ProjectRepositoryMapping.last_synced_at)).where(*map_filter)
        )

        return {
            "pull_request_count": pr_count,
            "open_pr_count": open_pr,
            "merged_pr_count": merged_pr,
            "commit_count": commit_count,
            "review_count": review_count,
            "check_run_count": check_run_count,
            "branch_count": branch_count,
            "last_synced_at": last_synced_at,
        }
