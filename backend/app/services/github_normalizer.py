from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from app.models.github import CICheckRun, GitHubBranch, PullRequestReview
from app.models.intelligence import DevelopmentEvent, PullRequest
from app.models.mixins import utcnow
from app.repositories.github_repository import GitHubDataRepository


def parse_github_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


def normalize_pr_status(pr_data: dict[str, Any]) -> str:
    if pr_data.get("merged_at") or pr_data.get("merged"):
        return "MERGED"
    state = str(pr_data.get("state") or "open").upper()
    if state in {"OPEN", "CLOSED"}:
        return state
    return "OPEN"


def normalize_commit_status_state(state: str | None) -> tuple[str, str | None]:
    raw = (state or "pending").lower()
    if raw == "success":
        return "COMPLETED", "SUCCESS"
    if raw in {"failure", "error"}:
        return "COMPLETED", "FAILURE"
    return "IN_PROGRESS", None


def upsert_normalized_pr(
    repo_store: GitHubDataRepository,
    *,
    organization_id: UUID,
    project_id: UUID,
    github_repository_id: UUID | None,
    repository_full_name: str,
    pr_data: dict[str, Any],
    synced_at: datetime | None = None,
) -> PullRequest:
    user_info = pr_data.get("user") or {}
    base_info = pr_data.get("base") or {}
    head_info = pr_data.get("head") or {}
    return repo_store.upsert_pull_request(
        organization_id=organization_id,
        project_id=project_id,
        github_repository_id=github_repository_id,
        external_pr_id=pr_data.get("id"),
        external_pr_number=int(pr_data["number"]),
        repository_name=repository_full_name,
        title=str(pr_data.get("title") or f"PR #{pr_data['number']}"),
        author_handle=user_info.get("login"),
        status=normalize_pr_status(pr_data),
        draft=bool(pr_data.get("draft", False)),
        base_branch=base_info.get("ref"),
        head_branch=head_info.get("ref"),
        opened_at=parse_github_dt(pr_data.get("created_at")),
        closed_at=parse_github_dt(pr_data.get("closed_at")),
        merged_at=parse_github_dt(pr_data.get("merged_at")),
        url=pr_data.get("html_url"),
        synced_at=synced_at or utcnow(),
    )


def upsert_normalized_pr_review(
    repo_store: GitHubDataRepository,
    *,
    organization_id: UUID,
    project_id: UUID,
    github_repository_id: UUID | None,
    pull_request: PullRequest,
    review_data: dict[str, Any],
) -> tuple[PullRequestReview, DevelopmentEvent]:
    reviewer = (review_data.get("user") or {}).get("login")
    state = str(review_data.get("state") or "COMMENTED").upper()
    submitted_at = parse_github_dt(review_data.get("submitted_at")) or utcnow()
    review = repo_store.upsert_pull_request_review(
        organization_id=organization_id,
        project_id=project_id,
        pull_request_id=pull_request.id,
        external_review_id=int(review_data["id"]),
        reviewer_handle=reviewer,
        state=state,
        body=review_data.get("body"),
        commit_sha=review_data.get("commit_id"),
        html_url=review_data.get("html_url"),
        submitted_at=submitted_at,
    )
    event = repo_store.upsert_development_event(
        organization_id=organization_id,
        project_id=project_id,
        github_repository_id=github_repository_id,
        source_provider="GITHUB",
        event_type="PULL_REQUEST_REVIEW",
        external_id=str(review_data["id"]),
        author_identifier=reviewer,
        branch_name=pull_request.head_branch,
        html_url=review_data.get("html_url") or pull_request.url,
        title=f"PR #{pull_request.external_pr_number} review ({state})",
        payload={
            "pull_request_number": pull_request.external_pr_number,
            "repository": pull_request.repository_name,
            "state": state,
            "commit_id": review_data.get("commit_id"),
        },
        occurred_at=submitted_at,
    )
    return review, event


def upsert_normalized_check_run(
    repo_store: GitHubDataRepository,
    *,
    organization_id: UUID,
    project_id: UUID,
    github_repository_id: UUID | None,
    pull_request_id: UUID | None,
    repository_full_name: str,
    check_data: dict[str, Any],
    head_branch: str | None = None,
) -> tuple[CICheckRun, DevelopmentEvent]:
    status = str(check_data.get("status") or "QUEUED").upper()
    conclusion_raw = check_data.get("conclusion")
    conclusion = str(conclusion_raw).upper() if conclusion_raw else None
    head_sha = str(check_data.get("head_sha") or "")
    started_at = parse_github_dt(check_data.get("started_at"))
    completed_at = parse_github_dt(check_data.get("completed_at"))
    occurred_at = completed_at or started_at or utcnow()
    name = str(check_data.get("name") or "GitHub Check")
    check_id = int(check_data["id"])

    check_run = repo_store.upsert_ci_check_run(
        organization_id=organization_id,
        project_id=project_id,
        github_repository_id=github_repository_id,
        pull_request_id=pull_request_id,
        external_check_id=check_id,
        source_type="CHECK_RUN",
        name=name,
        head_sha=head_sha,
        head_branch=head_branch,
        status=status,
        conclusion=conclusion,
        details_url=check_data.get("details_url") or check_data.get("html_url"),
        started_at=started_at,
        completed_at=completed_at,
    )
    label = f"{name}: {conclusion or status}"
    event = repo_store.upsert_development_event(
        organization_id=organization_id,
        project_id=project_id,
        github_repository_id=github_repository_id,
        source_provider="GITHUB",
        event_type="CHECK_RUN",
        external_id=str(check_id),
        author_identifier=((check_data.get("app") or {}).get("slug")) or "github-actions",
        branch_name=head_branch,
        html_url=check_data.get("html_url") or check_data.get("details_url"),
        title=f"CI {label} ({head_sha[:7]})",
        payload={
            "repository": repository_full_name,
            "name": name,
            "status": status,
            "conclusion": conclusion,
            "head_sha": head_sha,
        },
        occurred_at=occurred_at,
    )
    return check_run, event


def upsert_api_commit_event(
    repo_store: GitHubDataRepository,
    *,
    organization_id: UUID,
    project_id: UUID,
    github_repository_id: UUID | None,
    repository_full_name: str,
    branch_name: str | None,
    commit_data: dict[str, Any],
) -> DevelopmentEvent:
    sha = str(commit_data["sha"])
    commit_obj = commit_data.get("commit") or {}
    author_obj = commit_obj.get("author") or {}
    committer_obj = commit_obj.get("committer") or {}
    gh_author = (commit_data.get("author") or {}).get("login")
    author_identifier = gh_author or author_obj.get("email") or author_obj.get("name")
    message = str(commit_obj.get("message") or sha).splitlines()[0].strip()
    occurred_at = (
        parse_github_dt(author_obj.get("date"))
        or parse_github_dt(committer_obj.get("date"))
        or utcnow()
    )
    return repo_store.upsert_development_event(
        organization_id=organization_id,
        project_id=project_id,
        github_repository_id=github_repository_id,
        source_provider="GITHUB",
        event_type="COMMIT",
        external_id=sha,
        author_identifier=author_identifier,
        branch_name=branch_name,
        html_url=commit_data.get("html_url"),
        title=f"{sha[:7]}: {message}"[:300],
        payload={
            "repository": repository_full_name,
            "sha": sha,
            "message": commit_obj.get("message"),
            "author_name": author_obj.get("name"),
            "author_email": author_obj.get("email"),
        },
        occurred_at=occurred_at,
    )


def upsert_branch_from_api(
    repo_store: GitHubDataRepository,
    *,
    organization_id: UUID,
    project_id: UUID,
    github_repository_id: UUID,
    default_branch: str | None,
    branch_data: dict[str, Any],
) -> GitHubBranch:
    name = str(branch_data["name"])
    commit_info = branch_data.get("commit") or {}
    return repo_store.upsert_branch(
        organization_id=organization_id,
        project_id=project_id,
        github_repository_id=github_repository_id,
        name=name,
        head_sha=commit_info.get("sha"),
        is_default=(name == default_branch),
        is_protected=bool(branch_data.get("protected", False)),
    )
